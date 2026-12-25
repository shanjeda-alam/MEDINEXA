# Phase 4 implementation report: appointments

**Date:** 25 December 2026. Earlier work: [Phase 1](PHASE_1_REPORT.md), [Phase 2](PHASE_2_REPORT.md), [Phase 3](PHASE_3_REPORT.md), [readiness audit](PRODUCTION_READINESS_REPORT.md).

## Status

| Area | Status |
|---|---|
| Appointment booking | **Implemented and tested** in a local production rehearsal |
| Open to patients | **No.** An admin must open booking, and each doctor must agree to be shown |
| Live Supabase, Groq, email and maps | **Not tested.** Needs your accounts |
| Docker image build | **Not tested.** Docker Hub is not reachable from the test environment |
| Deployed, or run on your live database | **No** |

## Test results

| Check | Passed | Failed |
|---|---|---|
| Backend tests (60 new) | 342 | 0 |
| Appointments in a real browser: patient, doctor, admin | 38 | 0 |
| Doctor registration to dashboard | 39 | 0 |
| Admin Panel | 23 | 0 |
| Patient App | 58 | 0 |
| First-launch state | 12 | 0 |
| Pages in 2 languages, desktop and mobile | 140 | 0 |
| Hostile input: 5,331 requests | No server errors | 0 |
| Production build, lint | Pass, 1 old warning | 0 |
| Translations, 1,038 texts | No gaps | 0 |
| npm audit | 0 vulnerabilities | 0 |
| pip-audit | 1 known finding, not reachable | |

**Race test on a real server process:** 60 people made 360 booking, moving and cancelling requests for 9 times, all at once. No two visits overlapped, nobody got two visits with one doctor, and nothing hung.

**Also checked**
- **Bangladesh time:** a phone set to New York time shows and books the right Dhaka time. Slots around midnight are correct.
- **Migration:** Phase 3 data is kept, and the file can run twice.
- **Rollback:** v1.0, Phase 2 and the audited Phase 3 release run on the new database.
- **Backup and restore** with a visit in the data.
- **Load:** 150 page loads at once, 30 AI chats and 20 photo uploads behave as after the audit.

All doctors, patients and visits in the tests were test accounts in throwaway databases. None are in the release. Groq and the mail server were local stand-ins.

**pip-audit:** Pillow 13.0.0, CVE-2026-137940. It has no fix, and this app does not use the affected function.

## What was built

**Patients** (`/dashboard/appointments`)
- Find verified doctors by name, hospital or specialty, and see their profile, weekly hours and free times.
- Send a request, then change the time, cancel, or look back at old visits.
- Erase what they shared after a visit.

**Doctors** (`/doctor/appointments`, `/doctor/schedule`)
- Choose whether to be shown to patients at all.
- Accept, or decline with a reason. Cancel a confirmed visit with a reason. Mark a visit as completed.
- Time off is refused while visits exist on those days, so nobody is forgotten.

**Admins** (`/admin/appointments`)
- Open or close booking for the whole site, stop one doctor's bookings, or cancel one visit with a reason.
- See each visit's number, doctor, time and status.

**Notifications** in the app and by email, in both languages: new request, changed time, accepted, declined, cancelled, and a changed address.

## Rules

| Rule | Value |
|---|---|
| Booking window | 2 hours to 30 days ahead |
| Patient changes or cancels a confirmed visit | Until 2 hours before |
| Open visits | 5 per patient, 1 per doctor |
| Changes of time | 3 per visit, and the doctor must accept each |
| Requests | 10 an hour and 20 a day per patient |
| Who can book | Accounts with a confirmed email |

Changing the time gives up the old time at once. The page says so before the patient confirms.

## Security

- **Double booking is stopped twice.** The code locks the doctor's calendar during each booking, and the database itself refuses overlapping visits.
- **Doctors see only** the name, optional phone number and note written for that visit, and lose them when it is declined, cancelled or not answered.
- **Admins never see** a patient's name, note or phone number. For a complaint they can look up the account number, and each lookup is recorded.
- **Nobody can answer something they have not seen.** If the patient changes the time while the doctor is accepting, the doctor is asked to look again.
- Suspended, unverified or hidden doctors cannot be found or booked. Suspending an account, or ending a verification, cancels coming visits at once.
- Emails contain no name, time, reason or health detail. The audit log has visit numbers only.
- Notes and phone numbers are erased after 90 days.

### Findings in this phase, all fixed

| Finding | Fix |
|---|---|
| The Phase 3 tables blocked two visits only if they started at the same minute, so overlaps were possible | A database rule for any overlap |
| Deleting a doctor's account would have deleted the patients' visit history | Patients keep the record |
| The Phase 3 foundation would have shown doctors the patient's account name, and notes of declined visits | Only what was shared, only while the visit stands |
| A doctor whose verification ended could have changed the name in patients' old records | A saved copy is shown |
| The repair script would have failed with the new table links | New order, tested |

## Database: `005_phase_4.sql`

Adds columns to `appointments`, `doctor_profiles` and `notifications`, and two overlap rules. Deletes no data and adds no table. Booking stays closed and no doctor becomes visible.

**No new settings and no new dependencies.**

## Known limits

- No payments, video visits or reminders. Reminders are Phase 8.
- Verified doctors who take bookings are separate from the old imported listings on the Doctor Search page.
- A request that is not answered holds its time until it starts, or until the patient cancels.
- A doctor cannot block one patient. An admin can suspend an account.
- Visits themselves stay on record until the patient deletes the account. Only notes and phone numbers are erased automatically.
- The hours and address are what the doctor enters. The app cannot check them.
- Admins and doctors still sign in with a password only.
- Run one API container, as before.

## Needed from you

| Item | Why |
|---|---|
| Everything in the readiness report | The public launch is still **NO-GO** until those steps are done |
| Real doctors who agree to be shown and keep their hours correct | Booking has nothing to offer without them |
| Legal review of the new Privacy and Terms sections | A lawyer has not read them |
| A fluent reader for the new Bangla text | Not checked by a person |
| Working email | Patients need a confirmed address, and doctors must hear about requests |

## Rollback

1. In the Admin Panel, close booking. Cancel or finish the coming visits.
2. Keep the database as it is.
3. Put back the files of the audited Phase 3 release (`medinexa-phase-3-audited.zip`), keep `.env`, and run `docker compose up --build -d`.

The older version cannot show or change patients' visits. It would also show doctors the patient's account name instead of the shared one, so do step 1 first.

To stop booking only, press **Close booking**. No rollback is needed.

## Changed files

**New**

- `backend/app/appointments.py`
- `backend/app/booking.py`
- `backend/database/migrations/005_phase_4.sql`
- `backend/tests/test_appointments.py`
- `frontend/src/app/admin/appointments/page.js`
- `frontend/src/app/dashboard/appointments/page.js`
- `frontend/src/app/dashboard/notifications/page.js`
- `frontend/src/components/NotificationList.js`
- `frontend/src/components/ReasonForm.js`
- `frontend/src/components/Tabs.js`
- `frontend/src/components/appointments/FindDoctor.js`
- `frontend/src/components/appointments/MyVisits.js`
- `frontend/src/components/appointments/SlotPicker.js`
- `frontend/src/components/doctor/BookingCard.js`
- `frontend/src/lib/appointments.js`

**Changed**

- `backend/app/admin.py`
- `backend/app/admin_doctors.py`
- `backend/app/doctor.py`
- `backend/app/mailer.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/schemas.py`
- `backend/database/repair_phase_3_tables.sql`
- `backend/tests/test_admin.py`
- `backend/tests/test_doctors.py`
- `backend/tests/test_production_audit.py`
- `backend/tests/test_translations.py`
- `frontend/src/app/admin/audit/page.js`
- `frontend/src/app/admin/doctors/page.js`
- `frontend/src/app/admin/page.js`
- `frontend/src/app/dashboard/page.js`
- `frontend/src/app/doctor/appointments/page.js`
- `frontend/src/app/doctor/notifications/page.js`
- `frontend/src/app/doctor/page.js`
- `frontend/src/app/doctor/schedule/page.js`
- `frontend/src/app/privacy/page.js`
- `frontend/src/app/terms/page.js`
- `frontend/src/components/admin/ui.js`
- `frontend/src/components/dashboard/DashboardShell.js`
- `frontend/src/i18n/bn.json`
- `frontend/src/lib/doctor.js`

No file was deleted. Documents in `docs/` were also updated.

## Next: Phase 5

Real blood donors, with consent. Not started.
