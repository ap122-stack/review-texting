"""Web tests: login protection, CSRF, cookie flags, and the full demo flow through the real routes."""
import re
from datetime import datetime

from fastapi.testclient import TestClient

from app import messaging, settings as S
from app.main import create_app

PASSWORD = "correct horse battery staple"
DASHBOARD_PAGES = ["/", "/import", "/queue", "/history", "/optouts", "/settings", "/help", "/users", "/account"]


def csrf_from(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, "page has no CSRF token"
    return match.group(1)


def test_dashboard_pages_require_login_and_send_new_users_to_setup():
    client = TestClient(create_app())
    for path in DASHBOARD_PAGES:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303, path
        assert response.headers["location"] == "/setup", path


def test_after_setup_dashboard_redirects_to_login_until_logged_in():
    client = TestClient(create_app())
    client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text), "username": "office",
                                "password": PASSWORD, "password2": PASSWORD}, follow_redirects=False)
    client.post("/logout", data={"csrf_token": csrf_from(client.get("/").text)}, follow_redirects=False)
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login"


def test_post_without_csrf_token_is_refused():
    client = TestClient(create_app())
    client.get("/setup")
    response = client.post("/setup", data={"username": "office", "password": PASSWORD, "password2": PASSWORD})
    assert response.status_code == 403


def test_session_cookie_is_httponly_and_samesite():
    client = TestClient(create_app())
    response = client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text),
                                           "username": "office", "password": PASSWORD, "password2": PASSWORD},
                           follow_redirects=False)
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_full_demo_flow(sample_csv):
    client = TestClient(create_app())
    client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text), "username": "office",
                                "password": PASSWORD, "password2": PASSWORD}, follow_redirects=False)

    home = client.get("/").text
    assert "DEMO: nothing is sent" in home

    upload = client.post("/import/upload", data={"csrf_token": csrf_from(client.get("/import").text)},
                         files={"file": ("export.csv", sample_csv, "text/csv")}, follow_redirects=False)
    assert upload.status_code == 303 and upload.headers["location"].startswith("/import/preview/")
    preview_url = upload.headers["location"]
    preview = client.get(preview_url).text
    assert "Valid rows (will be texted)" in preview
    assert "Confirm: queue 5 texts" in preview

    confirm = client.post(preview_url + "/confirm", data={"csrf_token": csrf_from(preview)}, follow_redirects=False)
    assert confirm.status_code == 303 and confirm.headers["location"] == "/queue"
    queue = client.get("/queue").text
    assert "***-***-0101" in queue
    assert "555-555-0101" not in queue  # full numbers never shown

    settings_page = client.get("/settings").text
    client.post("/settings", data={
        "csrf_token": csrf_from(settings_page), "practice_name": "Sample Clinic",
        "review_link": "https://g.page/r/fake-review", "send_delay_hours": "2", "reminder_enabled": "1",
        "reminder_days": "2", "send_start_hour": "9", "send_end_hour": "19", "cooldown_days": "90",
        "retention_days": "30", "timezone": "America/New_York",
        "message_template": S.DEFAULT_TEMPLATE, "reminder_template": S.DEFAULT_REMINDER,
    }, follow_redirects=False)

    # Run the queue at a time inside sending hours (the real clock may not be).
    assert messaging.process_due(now=datetime(2031, 1, 1, 10, 0)) == 5

    history = client.get("/history").text
    assert "Simulated (demo)" in history
    assert "Sent" in history


def test_pause_button_needs_csrf_and_toggles(sample_csv):
    client = TestClient(create_app())
    client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text), "username": "office",
                                "password": PASSWORD, "password2": PASSWORD}, follow_redirects=False)
    assert client.post("/pause", data={}).status_code == 403
    client.post("/pause", data={"csrf_token": csrf_from(client.get("/").text)}, follow_redirects=False)
    assert "PAUSED" in client.get("/").text


def test_telnyx_webhook_requires_token_and_handles_stop():
    client = TestClient(create_app())
    assert client.post("/webhooks/telnyx/wrong-token", json={}).status_code == 404
    stop = {"data": {"event_type": "message.received", "payload": {
        "from": {"phone_number": "+15555550177"}, "text": "STOP"}}}
    assert client.post("/webhooks/telnyx/test-webhook-token", json=stop).status_code == 200
    from app import db, security
    with db.tx() as conn:
        assert messaging.is_opted_out(conn, security.phone_hash("+15555550177"))


def test_login_is_refused_after_repeated_wrong_passwords():
    client = TestClient(create_app())
    client.post("/setup", data={"csrf_token": csrf_from(client.get("/setup").text), "username": "office",
                                "password": PASSWORD, "password2": PASSWORD}, follow_redirects=False)
    client.post("/logout", data={"csrf_token": csrf_from(client.get("/").text)}, follow_redirects=False)
    for _ in range(5):
        client.post("/login", data={"csrf_token": csrf_from(client.get("/login").text),
                                    "username": "office", "password": "wrong password here"},
                    follow_redirects=False)
    blocked = client.post("/login", data={"csrf_token": csrf_from(client.get("/login").text),
                                          "username": "office", "password": PASSWORD}, follow_redirects=True)
    assert "Too many tries" in blocked.text
