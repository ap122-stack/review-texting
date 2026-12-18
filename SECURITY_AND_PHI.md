# Security and PHI

## The rule

- **GitHub = code only.** Never commit patient data, CSVs, databases, logs, backups, exports, or `.env`.
- **Patient data stays on the office PC.**
- **Do not send CSVs to** personal email, Google Drive, GitHub, Claude, Muse, or any AI tool.

## What the app stores

| Data | Stored? | How |
| --- | --- | --- |
| Patient phone | Yes, for texting | Encrypted at rest (Fernet, key in `.env`) |
| First name | Yes, only to say hello | Encrypted at rest. Missing name becomes "there" |
| Last name | No | Ignored on import |
| Visit reason, diagnosis, provider, location | No | Ignored on import |
| Visit date and time | Yes, for scheduling | Deleted after the retention period |
| Opt-out (STOP) | Yes, forever | Keyed hash of the phone number plus last 4 digits |
| Cooldown record | Hash and date only | Kept for the cooldown window, then deleted |
| Audit log | Actions only | No patient details |

Retention defaults to **30 days** for messages and visit rows. Opt-outs are never deleted automatically.

## Staff logins and roles

| Action | Admin | Staff |
| --- | --- | --- |
| Import, queue, cancel, history, retry, pause | Yes | Yes |
| Add an opt-out | Yes | Yes |
| Remove an opt-out (needs written consent) | Yes | No |
| Settings, live mode, Telnyx status | Yes | No |
| Users (add, reset password, change role, turn off) | Yes | No |
| Change own password | Yes | Yes |

- At least one active admin always remains. An admin cannot turn off their own account.
- A turned-off account is locked out on its next request, even if already logged in.
- Passwords are stored as scrypt hashes, never in plain text.

## Controls built in

- Login with a hashed password (scrypt). First-run setup creates the admin.
- Session cookies are HttpOnly and SameSite=Lax. Set `HTTPS_ONLY=1` if you ever serve over HTTPS.
- CSRF token on every form.
- Phone numbers are masked in the dashboard (`***-***-1234`).
- Live mode is off by default. Turning it on needs the Telnyx keys and a confirmation tick.
- Demo mode never calls Telnyx (tested).
- STOP replies are honored permanently. START does not undo an opt-out. Only staff can remove one, with a confirmation tick.
- Default bind is `127.0.0.1` (this PC only).
- `scripts/check_no_secrets.py` scans for secrets, real-looking patient CSVs, and private files.

## Office PC checklist

- [ ] Office is locked when empty
- [ ] BitLocker (or other full-disk encryption) is on
- [ ] Strong Windows password, not shared
- [ ] Windows updates on
- [ ] Only staff who need the app have the login
- [ ] Backups are encrypted (BitLocker To Go or an encrypted backup tool)
- [ ] Old CSV exports are deleted from Downloads and Desktop after import
- [ ] Antivirus is on
- [ ] `.env` is not shared, emailed, or copied to USB sticks

## Network

- Default: only this PC can open the app (`APP_HOST=127.0.0.1`).
- Office-network access: set `APP_HOST=0.0.0.0` and only on a locked office network. Anyone on that network can then reach the login page.
- Never port-forward the app to the internet.
- Telnyx webhooks need a public URL. If you do not set up a public URL, leave `WEBHOOK_TOKEN` blank. The app still works, and STOP can be added by hand in Opt-outs.

## HIPAA and BAA checklist

- [ ] The practice (not an employee) owns the Telnyx account
- [ ] Telnyx Business Associate Agreement (BAA) signed and on file **before** any real patient number is used
- [ ] Privacy officer or compliance lead has reviewed this tool
- [ ] Staff trained on [docs/DAILY_STAFF_GUIDE.md](docs/DAILY_STAFF_GUIDE.md)
- [ ] Patient texting consent is collected and recorded in Athena according to your policy
- [ ] Your practice's Google review policy is followed. Every patient gets the same request.
- [ ] Risk analysis updated to include this tool
- [ ] Provider has approved use in writing

This is a tool, not legal advice. Your compliance advisor should confirm the setup.

## If something goes wrong

1. Stop texting: click **Pause All Texting** on the home page.
2. Write down what happened (time, what was wrong). Do not copy patient data into emails.
3. Tell the privacy lead and IT helper.
4. If a wrong patient was texted or data was exposed, follow your practice's breach procedure.
