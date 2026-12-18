"""Staff login: admin/staff roles, admin-only pages, account on/off, last-admin protection, password storage."""
import re

from fastapi.testclient import TestClient

from app import db
from app.main import create_app

ADMIN_PW = "admin password long enough"
STAFF_PW = "staff password long enough"
ADMIN_ONLY_GET = ["/settings", "/users"]


def csrf_from(html: str) -> str:
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def setup_admin() -> TestClient:
    client = TestClient(create_app())
    client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text), "username": "admin",
                                "password": ADMIN_PW, "password2": ADMIN_PW}, follow_redirects=False)
    return client


def login(username: str, password: str) -> TestClient:
    client = TestClient(create_app())
    token = csrf_from(client.get("/login").text)
    client.post("/login", data={"csrf_token": token, "username": username, "password": password},
                follow_redirects=False)
    return client


def add_staff(admin: TestClient, username="front desk", password=STAFF_PW, role="staff"):
    admin.post("/users/add", data={"csrf_token": csrf_from(admin.get("/users").text), "username": username,
                                   "password": password, "role": role}, follow_redirects=False)


def test_first_setup_creates_admin_and_passwords_are_hashed():
    admin = setup_admin()
    assert "Users" in admin.get("/").text  # admin sees the Users link
    with db.tx() as conn:
        row = conn.execute("SELECT role, active, password_hash FROM users WHERE username = 'admin'").fetchone()
    assert row["role"] == "admin" and row["active"] == 1
    assert ADMIN_PW not in row["password_hash"] and row["password_hash"].startswith("scrypt$")


def test_staff_cannot_open_admin_pages_or_change_settings():
    admin = setup_admin()
    add_staff(admin)
    staff = login("front desk", STAFF_PW)
    home = staff.get("/").text
    assert "Users" not in home.split("<main>")[0]  # no Users link in the nav
    for path in ADMIN_ONLY_GET:
        response = staff.get(path, follow_redirects=False)
        assert response.status_code == 303 and response.headers["location"] == "/", path
    before = staff.get("/").status_code
    response = staff.post("/settings", data={"csrf_token": csrf_from(home), "practice_name": "Hacked"},
                          follow_redirects=False)
    assert response.status_code == 303
    assert "Hacked" not in admin.get("/settings").text
    assert staff.post("/settings/live", data={"csrf_token": csrf_from(home), "live": "on"},
                      follow_redirects=False).status_code == 303
    assert before == 200


def test_staff_can_use_daily_work_pages():
    admin = setup_admin()
    add_staff(admin)
    staff = login("front desk", STAFF_PW)
    for path in ["/", "/import", "/queue", "/history", "/optouts", "/help", "/account"]:
        assert staff.get(path, follow_redirects=False).status_code == 200, path


def test_staff_cannot_remove_optout():
    admin = setup_admin()
    admin.post("/optouts/add", data={"csrf_token": csrf_from(admin.get("/optouts").text), "phone": "555-555-0150"})
    add_staff(admin)
    staff = login("front desk", STAFF_PW)
    with db.tx() as conn:
        optout_id = conn.execute("SELECT id FROM optouts").fetchone()["id"]
    staff.post(f"/optouts/{optout_id}/remove",
               data={"csrf_token": csrf_from(staff.get("/optouts").text), "confirm": "yes"})
    with db.tx() as conn:
        assert conn.execute("SELECT COUNT(*) FROM optouts").fetchone()[0] == 1


def test_turned_off_account_is_locked_out_immediately():
    admin = setup_admin()
    add_staff(admin)
    staff = login("front desk", STAFF_PW)
    assert staff.get("/").status_code == 200
    with db.tx() as conn:
        staff_id = conn.execute("SELECT id FROM users WHERE username = 'front desk'").fetchone()["id"]
    admin.post(f"/users/{staff_id}/update", data={"csrf_token": csrf_from(admin.get("/users").text),
                                                   "role": "staff", "active": "0"})
    assert staff.get("/", follow_redirects=False).status_code == 303  # existing session stops working
    assert login("front desk", STAFF_PW).get("/", follow_redirects=False).headers["location"] == "/login"


def test_admin_cannot_turn_off_self_or_last_admin():
    admin = setup_admin()
    with db.tx() as conn:
        admin_id = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()["id"]
    response = admin.post(f"/users/{admin_id}/update", data={"csrf_token": csrf_from(admin.get("/users").text),
                                                              "role": "admin", "active": "0"})
    with db.tx() as conn:
        assert conn.execute("SELECT active FROM users WHERE id = ?", (admin_id,)).fetchone()["active"] == 1
    assert "cannot turn off your own" in response.text


def test_admin_can_promote_staff_and_password_reset_works():
    admin = setup_admin()
    add_staff(admin)
    with db.tx() as conn:
        staff_id = conn.execute("SELECT id FROM users WHERE username = 'front desk'").fetchone()["id"]
    admin.post(f"/users/{staff_id}/update", data={"csrf_token": csrf_from(admin.get("/users").text),
                                                   "role": "admin", "active": "1"})
    assert "Users" in login("front desk", STAFF_PW).get("/").text
    admin.post(f"/users/{staff_id}/reset-password", data={"csrf_token": csrf_from(admin.get("/users").text),
                                                           "password": "a brand new password"})
    assert login("front desk", "a brand new password").get("/", follow_redirects=False).status_code == 200
    assert login("front desk", STAFF_PW).get("/", follow_redirects=False).status_code == 303


def test_change_own_password_requires_current_password():
    admin = setup_admin()
    token = csrf_from(admin.get("/account").text)
    bad = admin.post("/account/password", data={"csrf_token": token, "current": "wrong one here",
                                                "password": "another long password", "password2": "another long password"})
    assert "current password is not right" in bad.text
    assert login("admin", ADMIN_PW).get("/", follow_redirects=False).status_code == 200
    admin.post("/account/password", data={"csrf_token": csrf_from(admin.get("/account").text),
                                          "current": ADMIN_PW, "password": "another long password",
                                          "password2": "another long password"})
    assert login("admin", "another long password").get("/", follow_redirects=False).status_code == 200


def test_every_dashboard_page_requires_login():
    client = TestClient(create_app())
    client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text), "username": "admin",
                                "password": ADMIN_PW, "password2": ADMIN_PW}, follow_redirects=False)
    client.post("/logout", data={"csrf_token": csrf_from(client.get("/").text)}, follow_redirects=False)
    for path in ["/", "/import", "/queue", "/history", "/optouts", "/settings", "/help", "/users", "/account"]:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303 and response.headers["location"] == "/login", path
