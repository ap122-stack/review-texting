# HANDOFF

## Goal
A small local app that sends one neutral Google review request text to patients at a medical practice, with STOP opt-outs honored forever. Demo mode by default. Telnyx stays off until the practice adds its own keys.

## Current state
- Windows CI is green on `main` (PR #2 merged).
- Anirudh ran the app on Windows with `start-windows.bat` and it started.
- Manual Windows checklist (`docs/WINDOWS_TEST_CHECKLIST.md`) is in progress on Anirudh's PC.
- Repo is public, not private. Code only. No patient data, real numbers, keys, `.env`, databases, CSVs, or logs ever.
- Staff need a per-patient on/off toggle. One review text after the visit, one reminder later. No review gating, no incentives.
- Text stays simple: practice name, thank you, honest Google review link, STOP. No health details. Plain SMS is not fully private.
- Google review link lives in app Settings on the practice system. Do not hard-code it in GitHub.
- Provider not final: Telnyx BAA for plain SMS still needs written confirmation. AWS End User Messaging is the documented BAA fallback. Twilio BAA needs Security/Enterprise. Paid Google Voice is manual only.
- Athena start = daily completed-visit CSV export, not Athena API.

## Done
- App, tests, demo flow, and Windows CI: merged to `main` (PR #2, commit 8d3eba6).
- CI job "Tests and demo flow (Windows, run_app.py)": green on the PR #2 head (9f2186e).
- CI job "start-windows.bat end to end (Windows)": green on the PR #2 head (9f2186e).
- Collaboration folder (`collab/`): this file and README.md.
- Localhost demo test (2026-12-18): Anirudh sent test texts; history showed Type=Test, Status=Sent, Mode=Simulated (demo), phone masked. No real SMS sent.

## Not done
- Manual Windows checklist steps: toggle off, STOP/opt-out, and pause-all with fake data still to report.
- Real staff test text: not started. Needs Anirudh's explicit approval and his real number, which must never go in the repo.
- Before real patients: BAA, campaign registration, consent source, STOP check, and Anirudh approval.
- Before pilot install: provider ownership permission in writing, baseline review numbers, and hosting choice (free office PC vs provider remote server; management, backups, encryption, access still unconfirmed).
- Athena workflow idea (daily patient list, Send button per patient, packaged as an .exe): not started. Open question for Anirudh.

## Tests / checks
- Automated tests: passing in CI on Windows (run 50344874846, commit 9f2186e, 2026-12-18).
- Demo flow against the running app: all checks passed in CI (same run).
- Anirudh's Windows start: worked (2026-12-18). Localhost simulated test text: worked (2026-12-18).
- NOT tested: full manual checklist; live Telnyx/AWS sending (on purpose, stays in demo mode); the Athena workflow (not built).

## Risks
- Real patient data could enter the repo or a test file by mistake. Public repo makes this worse. Mitigation: `scripts/check_no_secrets.py` in CI, fake data only.
- Texting a real patient before consent or STOP handling is verified. Mitigation: demo mode by default; live sends need practice keys and Anirudh's approval.
- Python version drift: start script expects Python 3.12. Python 3.15 is installed on Anirudh's PC and is not used by the app.

## Next step
Owner: Anirudh. Test toggle off, STOP/opt-out, and pause-all with fake data on localhost, and report pass/fail. Owner after that: Muse checks the report and writes the next task. Real staff text stays off until Telnyx/AWS setup and Anirudh approval.

## Rules
- No passwords, API keys, private data, or real customer/patient/student data in GitHub or shared docs.
- Fake or sample data only unless Anirudh explicitly approves real data in a safe system.
- One branch and one PR per chunk for code. Tests green before merge.
- Do not publish, send, spend, delete, or merge without Anirudh's approval.
- Whoever finishes a session updates this file before stopping.
- If unsure, write the question here instead of guessing.
