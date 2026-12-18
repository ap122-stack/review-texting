# Athena export (for staff)

Each day, export the **completed visits** from Athena as a CSV file and upload it in the app.

## Warning

- **Never** email the CSV to a personal account.
- **Never** upload it to GitHub, Claude, Muse, Google Drive, or any other website or AI tool.
- Delete the CSV from Downloads and Desktop after the import is done.

## How to export

Your Athena administrator sets up the report once. Ask them to create a report of **completed visits for yesterday** with the columns below, saved as CSV. Use the same report each day.

## Columns

| Column name (any of these works) | Needed? | What it is |
| --- | --- | --- |
| `mobile_phone` (also `mobile`, `cell_phone`, `phone`) | **Required** | Patient's mobile number |
| `visit_date` (also `date_of_service`, `service_date`) | **Required** | Date of the visit, like `2026-12-10` or `12/10/2026` |
| `texting_consent` (also `text_consent`, `sms_consent`) | **Required** | `yes` or `no` (see below) |
| `first_name` | Optional | Used only to say hello |
| `visit_time` (also `appointment_time`) | Optional | Time of visit, like `09:30` or `9:30 AM` |
| `date_of_birth` (also `dob`) | Optional | Used to skip patients under 18 |
| `age` | Optional | Used to skip patients under 18 |
| `patient_id` | Optional | Not stored. Can be included or left out. |
| `last_name`, `provider_name`, `location_name` | Optional | Ignored. Not stored. |

Any other columns in the export are ignored. **Do not add visit reasons or diagnoses**, but if they are in the report, the app ignores them.

## What "texting consent" means

- `yes` means the patient agreed to receive texts from the practice.
- `no`, blank, or anything else means **no text is sent**.
- If you are not sure whether a patient consented, the answer is `no`.

## Minors

Patients under 18 are skipped by default when the date of birth or age is in the file.

## After uploading

- The preview shows counts. Check that the numbers look reasonable.
- Press **Confirm** only when you are ready.
- Each patient is texted at most once per 90 days (the cooldown).
- Opt-outs (STOP) are skipped, always.

## Example file

See `sample-data/fake_patients.csv` for the layout. All names and phone numbers in it are fake.
