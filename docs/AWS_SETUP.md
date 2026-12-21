# AWS texting setup (for the practice)

A cheaper option than Telnyx if you need a signed BAA. Do these in order. Ask your compliance advisor to review.

1. Create an AWS account in the practice's name, with a practice-owned email. Turn on multi-factor sign-in.
2. In **AWS Artifact**, accept the Business Associate Addendum (BAA). AWS states no fee for it. **No real patient number before this is done.**
3. Open **AWS End User Messaging SMS**. Pick a US region (for example `us-east-1`).
4. Register a 10DLC brand and campaign, then get a 10DLC number. Approval can take days to weeks.
5. Request production access (new accounts are in a test "sandbox") and set a monthly spending limit.
6. Create an IAM user for this app that can do only `sms-voice:SendTextMessage`. Create its access key.
7. On the office PC only, put these in `.env`. Never paste them into chat, email or GitHub.

```
SMS_PROVIDER=aws
AWS_REGION=us-east-1
AWS_SMS_FROM=+1XXXXXXXXXX
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
```

8. Restart the app, turn on LIVE in **Settings**, and send a test text to a staff phone.

**STOP replies:** this app does not read them from AWS. Staff must add each one under **Opt-outs**.

**Cost:** a number and campaign fee each month, plus a price per text. Check the current per-text price at https://aws.amazon.com/end-user-messaging/pricing/ before you commit.
