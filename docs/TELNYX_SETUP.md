# Telnyx setup (for the practice)

Telnyx is the company that actually sends the texts. Follow these steps in order.
Do not start with live patient numbers. Test first.

## 1. Create the account in the practice's name

- Use a business email that the practice owns, not an employee's personal email.
- Write down the login and keep it with the practice's other business accounts.

## 2. Sign the BAA before real patient numbers are used

- Ask Telnyx for a **Business Associate Agreement (BAA)** and confirm in writing that it covers SMS.
- Do **not** send any real patient number until the BAA is signed and filed.
- Your compliance advisor should review it.

## 3. Buy a local phone number

- In Telnyx, buy a US local number (the practice's area code is best).
- Write the number down, in the format `+1XXXXXXXXXX`.

## 4. Register the texting campaign (A2P 10DLC)

US carriers require businesses that send application texts to register:

- Register the **brand** (the practice's legal name, address, tax ID as asked).
- Register a **campaign** with a description like: "Post-visit review requests. Patients who consented receive one text with a link to leave a Google review, and one optional reminder. Recipients can reply STOP to opt out."
- Wait for approval. This can take days to a few weeks. **Do not go live before approval.**
- Registration has one-time fees. Amounts change, so check Telnyx's current price list.

## 5. Create an API key

- In the Telnyx portal, create an API key for this app.
- Give it only the permissions it needs (messaging).

## 6. Put the key in `.env` on the office PC only

Open the file `.env` in the app folder with Notepad, and fill in:

```
TELNYX_API_KEY=paste-your-key-here
TELNYX_FROM_NUMBER=+1XXXXXXXXXX
```

- Save the file. Never email it, paste it into a chat, or put it in GitHub.
- The app shows only the last four characters of the key in Settings.

## 7. Test with staff first

1. Start the app. Open **Settings**.
2. Turn on LIVE mode and tick the box. (The app refuses if the key or number is missing.)
3. Enter a staff member's phone in **Send a test text**. Confirm it arrives.
4. Reply STOP from that phone. Confirm it appears in **Opt-outs**.
5. Remove that staff member from **Opt-outs** with the box ticked, so they can keep testing.

## 8. Expected cost

- About **$11 to $19 per month** at about 1,000 texts, plus carrier and registration fees.
- **A BAA is not included.** Telnyx's price sheet lists it at $2,500 per month. Confirm with Telnyx Sales.
- Prices can change. Confirm in the Telnyx portal before you commit.

## Problems

| Problem | Likely cause |
| --- | --- |
| "Telnyx refused the text" | Number or key wrong, or campaign not approved yet |
| Texts never arrive | Campaign not approved, or the number is not registered |
| Patients reply STOP but still get texts | Make sure the STOP reply is recorded (webhook or manual entry in Opt-outs) |
