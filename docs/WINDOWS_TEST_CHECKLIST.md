# Windows test checklist

This build was developed and tested on Linux. **Run this checklist on a real Windows 10 or 11 PC before using the app in the office.** Use a test PC or a test folder, not the live office data.

Record each result as PASS, FAIL, or NOTE, with the date and your name. Send FAIL results to the developer with a screenshot. Never send screenshots that show real patient names or numbers.

| # | Step | Expected result | Result |
|---|------|-----------------|--------|
| 1 | Install Python 3.12 from python.org, ticking "Add python.exe to PATH" | `py -3 --version` in Command Prompt shows 3.12.x | |
| 2 | Unzip the project to `Documents\ReviewTexts` (a path **with a space** is fine, e.g. `Review Texts`) | All files present, including `start-windows.bat` | |
| 3 | Double-click `start-windows.bat` | Black window shows "Review Texts is running"; browser opens to http://localhost:8000 within about 10 seconds | |
| 4 | First run: install finishes without errors | No red error text; window stays open | |
| 5 | A `.env` file now exists in the project folder, and it contains two long random keys (`APP_SECRET_KEY`, `ENCRYPTION_KEY`) | Keys present; `TELNYX_API_KEY` is blank | |
| 6 | Setup page appears (first run only) | "Create your login" page | |
| 7 | Create the admin login with a 12+ character password | Dashboard opens; top bar shows "DEMO: nothing is sent" and your username (admin) | |
| 8 | Log out, then go to http://localhost:8000/ | Redirects to the login page | |
| 9 | Log in with a wrong password 5 times | Sixth try shows "Too many tries" | |
| 10 | Log in as admin | Dashboard loads; Settings and Users links visible | |
| 11 | Users: add a staff user (role = staff) | "Added ... as staff" message | |
| 12 | Open a private/incognito window, log in as the staff user | Settings and Users links are **not** shown | |
| 13 | As staff, type `/settings` into the address bar | Redirected to home with "Only the admin can do that." | |
| 14 | As staff, open Queue, Import, History, Opt-outs, Help, My account | All open; no error pages | |
| 15 | As staff, change own password on My account (wrong current password first) | "current password is not right"; then correct current password works | |
| 16 | As admin, Users: turn the staff user off | Staff's open window stops working on next click; staff login refused | |
| 17 | As admin, try to turn off your own account | Message: "You cannot turn off your own admin access or account." | |
| 18 | Import `sample-data\fake_patients.csv` via Import > Upload and preview | Preview shows 5 valid rows, 1 missing phone, 2 no consent, 1 under 18, 1 duplicate, 1 bad date | |
| 19 | Confirm the import | Queue lists 5 texts with masked numbers (`***-***-0101` style) | |
| 20 | Settings: enter a review link (https://...) and save | "Settings saved." | |
| 21 | Queue: press "Check queue now" | History shows entries marked "Simulated (demo)"; nothing is sent | |
| 22 | Settings: "Send a test text" to a fake number | Message says DEMO, nothing sent | |
| 23 | Settings: confirm LIVE mode cannot be turned on without Telnyx keys | Message says keys are needed; still DEMO | |
| 24 | Click Pause All Texting, then Resume | Badge shows PAUSED, then disappears | |
| 25 | Opt-outs: add `555-555-0150`, then remove it as admin with the box ticked | Added, then removed; staff cannot see the Remove button | |
| 26 | Close the black window, or double-click `stop-windows.bat` | Window closes; browser page no longer loads | |
| 27 | Start again with `start-windows.bat` | Data from step 7 onward still there; no setup page | |
| 28 | Run `python -m pytest` from the project folder (after activating `.venv`, see below) | "55 passed" (or the current number) | |
| 29 | Run `python scripts\check_no_secrets.py` | "OK: no secrets..." | |
| 30 | Open the database file (`data\review_texting.db`) in a viewer, search for `555-555-01` | No plain phone numbers found (phones are encrypted) | |
| 31 | Confirm the `.env` file is listed in `.gitignore` and not in the zip | Yes | |
| 32 | Unplug the internet, start the app, run demo flow steps 19 to 21 | App works offline in demo mode | |
| 33 | Try a folder path with `&` or `%` removed, e.g. copy to `C:\Temp\Review Texts` and run | Starts normally | |
| 34 | Antivirus or Windows Defender prompt for the app | Note what appears; allow only if IT approves | |

## Automated Windows checks (GitHub Actions)

The **CI (Windows)** workflow runs on every push to `main` and every pull request:

- **Tests and demo flow:** installs requirements, runs the secret scan and `pytest`, starts `run_app.py`, and runs the fake-data demo check (`scripts/smoke_demo.py`).
- **start-windows.bat end to end:** runs the real start script, waits for the app, runs the same demo check, then stops it.

These cover steps 3 to 7 and 18 to 21 partly. They do not replace the manual steps: browser behaviour, Windows Defender prompts, firewall prompts, and the Windows-only `.bat` details still need a person on a real PC.

## Running tests by hand on Windows

```bat
cd "C:\path\to\Review Texts"
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python scripts\make_env.py
python -m pytest
```

## Known Windows risks to watch

- **Time zone:** the app uses the `tzdata` package. If Step 20 shows a time zone error, check that the Time zone field reads `America/New_York` exactly.
- **Line endings:** `.env` and `.bat` files may use Windows line endings. This is expected.
- **Port 8000 in use:** if another program uses it, set `APP_PORT=8010` in `.env` and open http://localhost:8010.
- **Firewall prompt:** Windows may ask about network access. Choose **Private networks only**. Do not allow public networks.
- **Command Prompt encoding:** if Chinese or accented characters show as boxes in the black window, that is cosmetic only.
- **OneDrive folders:** do not run the app from a OneDrive-synced folder, because the database file can be locked or copied while the app runs.

## Sign-off

- Tester name: ______________________  Date: ____________
- Windows version: ______________________
- Python version: ______________________
- Overall: PASS / FAIL (circle one)
