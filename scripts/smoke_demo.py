"""End-to-end demo check against a RUNNING app. Uses only the fake sample CSV and fake numbers.

Usage:  python scripts/smoke_demo.py http://127.0.0.1:8000
Exit code 0 = every step passed. Nothing real is sent: the app must be in DEMO mode.
"""
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "smoke test password 12+"
REVIEW_LINK = "https://g.page/r/fake-review-link"


def token(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    if not match:
        raise SystemExit("FAIL: a page had no security token")
    return match.group(1)


def check(condition: bool, message: str) -> None:
    print(("PASS: " if condition else "FAIL: ") + message)
    if not condition:
        raise SystemExit(1)


def main(base: str) -> None:
    c = httpx.Client(base_url=base, follow_redirects=False, timeout=30)
    r = c.post("/setup", data={"csrf_token": token(c.get("/setup").text), "username": "smoke-admin",
                               "password": PASSWORD, "password2": PASSWORD})
    check(r.status_code == 303 and r.headers["location"] == "/", "first-run admin setup")
    check("DEMO: nothing is sent" in c.get("/").text, "home page shows DEMO mode")

    csv_bytes = (ROOT / "sample-data" / "fake_patients.csv").read_bytes()
    up = c.post("/import/upload", data={"csrf_token": token(c.get("/import").text)},
                files={"file": ("fake.csv", csv_bytes, "text/csv")})
    check(up.status_code == 303 and "/import/preview/" in up.headers["location"], "CSV upload shows a preview")
    preview_url = up.headers["location"]
    preview = c.get(preview_url).text
    check(re.search(r'Valid rows \(will be texted\)</td>\s*<td class="num">5<', preview) is not None,
          "preview counts 5 valid fake rows")
    confirm = c.post(preview_url + "/confirm", data={"csrf_token": token(preview)})
    check(confirm.status_code == 303 and confirm.headers["location"] == "/queue", "confirm queues the texts")
    queue = c.get("/queue").text
    check("***-***-0101" in queue and "555-555-0101" not in queue, "queue masks phone numbers")

    settings_html = c.get("/settings").text
    saved = c.post("/settings", data={
        "csrf_token": token(settings_html), "practice_name": "Sample Clinic", "review_link": REVIEW_LINK,
        "send_delay_hours": "2", "reminder_enabled": "1", "reminder_days": "2",
        "send_start_hour": "0", "send_end_hour": "23", "cooldown_days": "90", "retention_days": "30",
        "timezone": "America/New_York",
        "message_template": "Hi {first_name}, thanks for visiting {practice_name}. Please leave a review here: "
                            "{review_link} Reply STOP to opt out.",
        "reminder_template": "Hi {first_name}, reminder from {practice_name}: {review_link} Reply STOP to opt out.",
    })
    check(saved.status_code == 303, "settings saved")

    run = c.post("/queue/run", data={"csrf_token": token(c.get("/queue").text)})
    check(run.status_code == 303, "check-queue-now runs")
    history = c.get("/history").text
    check(history.count("Simulated (demo)") >= 5, "history shows the 5 texts as simulated (demo)")
    check("LIVE: real texts" not in c.get("/").text and "Live</td>" not in history,
          "no live sends happened")

    optout = c.post("/optouts/add", data={"csrf_token": token(c.get("/optouts").text), "phone": "555-555-0177"})
    check(optout.status_code == 303, "manual opt-out add works")
    check("1 on the list" in c.get("/optouts").text, "opt-out list shows the added number")
    print("ALL DEMO CHECKS PASSED")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000")
