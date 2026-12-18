## What this changes

<!-- One or two sentences. Plain words. -->

## Why

<!-- The problem this solves, or the request it answers. -->

## How it was tested

- [ ] `python -m pytest` passes locally or in CI
- [ ] CI "Tests and demo flow (Windows, run_app.py)" is green
- [ ] CI "start-windows.bat end to end" is green (if the start script or setup changed)
- [ ] Checked on a real Windows PC using `docs/WINDOWS_TEST_CHECKLIST.md` (say which steps)

## Privacy and safety checklist

- [ ] No real patient data, phone numbers, names, or CSV exports in code, tests, screenshots, logs, or this PR
- [ ] Only fake numbers in `555-555-01xx` form are used
- [ ] No `.env`, database, log, or backup files are included
- [ ] `python scripts/check_no_secrets.py` passes
- [ ] Telnyx stays in demo/mock mode for anything in this PR (no live sends)
- [ ] Changes to roles, login, opt-outs, or texting rules were reviewed against `SECURITY_AND_PHI.md`

## Notes for the reviewer

<!-- Anything risky, anything left undone, anything to check on Windows. -->
