# Review Texts

A simple tool that texts patients a link to leave your Google review after a visit.

- Runs on one Windows PC in your office. No cloud server.
- Each day you export completed visits from Athena (CSV) and upload them.
- Patients with texting consent get **one** text with your Google review link, and **one** optional reminder.
- Everyone gets the same neutral message. Nobody is filtered in or out.
- Starts in **DEMO mode**: nothing is sent until you add Telnyx and turn on LIVE mode.

## Monthly cost (estimate)

- Telnyx texting: about **$11 to $19 per month** at about 1,000 texts, plus one-time registration fees. **This does not include a BAA**, which Telnyx's price sheet lists at $2,500 per month.
- AWS is a second option: see [docs/AWS_SETUP.md](docs/AWS_SETUP.md). AWS states no fee for its BAA.
- Prices change. Confirm current prices in your Telnyx account before you commit.
- This software: free.

## Try the demo (5 minutes, no Telnyx needed)

1. Double-click `start-windows.bat`. The first run takes a few minutes.
2. Create your login when the page asks.
3. Open **Settings**, paste your Google review link, and press **Save settings**.
4. Open **Import**, upload `sample-data/fake_patients.csv`, press **Upload and preview**, then **Confirm**.
5. Open **Queue** to see the texts waiting. In demo mode nothing is sent, and **History** shows them as "Simulated".

Full steps for a non-technical user: [INSTALL_WINDOWS.md](INSTALL_WINDOWS.md).

## Go live (only after the steps below are done)

1. Finish [docs/TELNYX_SETUP.md](docs/TELNYX_SETUP.md), including the BAA and campaign approval.
2. Put the Telnyx key and number in `.env` on the office PC only.
3. In **Settings**, send a test text to a staff phone. Confirm it arrives.
4. In **Settings**, turn on LIVE mode and tick the confirmation box.

## Staff logins

The first login created is the **admin**. Add staff under **Users**. Staff cannot change settings, turn on live mode, or remove opt-outs. See [SECURITY_AND_PHI.md](SECURITY_AND_PHI.md).

Before using the app in the office, complete [docs/WINDOWS_TEST_CHECKLIST.md](docs/WINDOWS_TEST_CHECKLIST.md). The app was developed and tested on Linux, not yet on Windows.

## Daily use

See [docs/DAILY_STAFF_GUIDE.md](docs/DAILY_STAFF_GUIDE.md) (one page to print).

## PHI rules (short version)

- Patient data stays on the office PC. **Never** put a CSV, database, or log in GitHub, email, or an AI tool.
- Code only goes to GitHub. See [SECURITY_AND_PHI.md](SECURITY_AND_PHI.md).
- Messages contain no health information. Do not type any into the message box.

## Security checklist for the office PC

- The office is locked when no one is there.
- Windows disk encryption (BitLocker) is on.
- Strong Windows password. Updates on.
- Only staff who need it have the login.
- Backups are encrypted. Old exports are deleted.

## Files

| File | What it is |
| --- | --- |
| `start-windows.bat` / `stop-windows.bat` | Start and stop the app |
| `INSTALL_WINDOWS.md` | Setup steps for a non-technical user |
| `SECURITY_AND_PHI.md` | Patient privacy and HIPAA checklist |
| `docs/TELNYX_SETUP.md` | Texting account setup |
| `docs/ATHENA_EXPORT.md` | What to export from Athena |
| `docs/DAILY_STAFF_GUIDE.md` | One-page daily guide |
| `docs/WINDOWS_TEST_CHECKLIST.md` | Step-by-step Windows test before office use |
| `app/` | Application code |
| `tests/` | Automated tests (`python -m pytest`) |
| `scripts/check_no_secrets.py` | Checks for secrets and real patient files before sharing code |

## For developers

```bash
python -m venv .venv
.venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/make_env.py
python -m pytest
python scripts/check_no_secrets.py
python run_app.py
```

Only the Telnyx sender talks to the internet (`app/sms.py`). The mock sender used in demo mode never does.
