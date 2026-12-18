# Install on the office Windows PC

You do not need to know how to code. Follow the steps in order. Ask your IT helper if a step fails.

## Before you start

- A Windows PC that stays on during office hours.
- Internet connection.
- Python 3.12 (free). Download from https://www.python.org/downloads/ and run the installer.
  **Tick "Add python.exe to PATH" on the first screen.**

## Step 1: Put the files on the PC

1. Unzip the file you were given (right-click, then **Extract All**).
2. Move the folder somewhere permanent, such as `Documents\ReviewTexts`.
   Do **not** keep it on a USB stick.

## Step 2: Start the app

1. Open the folder and double-click **`start-windows.bat`**.
2. A black window opens. The first run takes several minutes while it installs parts. Leave it open.
3. Your web browser opens to **http://localhost:8000**.

## Step 3: Create your login

1. The first page asks you to create a username and password.
2. Use a password of at least 12 characters. Write it down and keep it in a safe place.

## Step 3b: Add staff logins

1. Open **Users** (admin only). Add each staff member with a temporary password of 12+ characters.
2. Give the temporary password to the person in person. They change it under their username at the top of the page.
3. Staff can import, manage the queue, view history, and add opt-outs. Only the admin sees Settings and Users.

## Step 4: Set up the practice

Open **Settings** and fill in:

- Practice name
- Google review link (from your Google Business Profile, starts with `https://`)
- Sending hours (default 9 AM to 7 PM)
- Press **Save settings**.

## Step 5: Try the demo

1. Open **Import**.
2. Choose `sample-data\fake_patients.csv` from the folder.
3. Press **Upload and preview**, then **Confirm**.
4. Open **Queue**. You will see texts waiting. Nothing is sent. This is DEMO mode.

## Step 6: Stop the app

- Close the black window, or double-click **`stop-windows.bat`**.

## Next time

Double-click `start-windows.bat` again. Your data and settings are kept.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| "Python is not installed" | Install Python 3.12 and tick "Add python.exe to PATH". Run again. |
| Browser shows an error page | Wait 30 seconds and refresh. If still broken, close the black window and start again. |
| "Could not install the parts" | Check the internet. Run `start-windows.bat` again. |
| Forgot the password | Stop the app. Ask your IT helper. Do not delete the `data` folder unless you accept losing all records. |

## Important

- Do not email or copy the `.env` file or the `data` folder. They contain private keys and patient data.
- Do not start LIVE mode until [docs/TELNYX_SETUP.md](docs/TELNYX_SETUP.md) is finished.
