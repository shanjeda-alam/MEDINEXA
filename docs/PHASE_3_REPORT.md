# Phase 3 implementation report

**Date:** 25 December 2026. Covers doctor registration, verification by an admin, and the Doctor Dashboard. Earlier phases: [Phase 1](PHASE_1_REPORT.md), [Phase 2](PHASE_2_REPORT.md).

> **Later changes:** the [production readiness audit](PRODUCTION_READINESS_REPORT.md) found and fixed 14 more problems after this report. Use its test numbers and its release ZIP.

## Status

| Area | Status |
|---|---|
| Phase 3 code | **Implemented and tested** in a local production rehearsal |
| Appointments | **Not operational.** Database tables and a "not open yet" page only. This is Phase 4 |
| Live Supabase, Groq, email and maps | **Not tested.** Needs your accounts |
| Docker image build | **Not tested.** Docker Hub is not reachable from the test environment |
| Deployed | **No** |

## Test results

| Check | Passed | Failed |
|---|---|---|
| Backend tests (66 new) | 246 | 0 |
| Doctor registration, verification and dashboard in a real browser | 39 | 0 |
| Admin Panel in a browser, same checks as Phase 2 | 23 | 0 |
| Patient App in a browser, same checks as Phase 1 | 58 | 0 |
| Language crawl: 29 views, 2 languages, desktop and mobile | 116 | 0 |
| Translation check, 926 texts | No gaps | 0 |
| Row-level security | 17 tables | 0 |
| Production build, lint | Pass, 1 old warning | 0 |
| npm audit | 0 vulnerabilities | |
| pip-audit | 1 known finding, see below | |

Also checked:
- **Migration:** old, Phase 1 and Phase 2 data is kept, and running the files twice is safe.
- **Rollback:** Phase 2 code works on the Phase 3 database. Sign-up, sign-in and account deletion were tested.
- **Shared phone:** after a doctor signs out, neither the Back button nor the next person shows the doctor's details.
- **Removed or changed key:** the site keeps working, and an admin who opens a document gets a clear message. This test found a crash, now fixed.
- **Server logs** held no phone number, email or qualification from the test accounts.

**pip-audit:** Pillow 13.0.0 has CVE-2026-137940 and no fixed version yet. It needs a TIFF image and Pillow's ImageMath. The app accepts only JPEG, PNG and WebP and never uses ImageMath, so it is not reachable, including through the new document upload.

Groq and the mail server were local stand-ins. The doctors in the tests were test accounts in a throwaway database. None are in the release.

## What was built

**A. Registration** (`/doctor-register`)
1. The doctor makes an ordinary email and password account.
2. They enter name, mobile number, BMDC type and number, specialization, qualifications, experience, and hospital or clinic.
3. They upload photos of the BMDC certificate, degree, and national ID or passport.
4. They confirm, agree and send.

The browser and the server both check every field. A BMDC number can be waiting or approved only once. **The account stays a patient account** until an admin approves it.

**B. Verification** (Admin Panel > Doctor Verification)
- The admin sees the details and documents, opens the official BMDC search, and must tick three checks before approving.
- Rejecting needs a reason, which the doctor sees. They can correct and send again.
- An admin can end a doctor's verification at any time. It takes effect at once.
- Admins cannot decide on their own account.
- If the doctor changes anything while the admin is reading, the approval is refused.
- Every decision and **every document opened** goes into the audit log, without names or reasons.

**C. Doctor Dashboard** (`/doctor`)

| Page | What it does |
|---|---|
| Doctor Home | Verification status and shortcuts |
| Doctor Profile | Contact details change at once. Verified details change only after an admin approves |
| Schedule | Weekly hours and time off, in Bangladesh time |
| Appointments | Says that booking is not open yet. Shows no sample data |
| Notifications | Application decisions and account changes |
| Account Security | Change password, sign out everywhere |

**Patients cannot see doctor profiles or hours yet**, and doctors cannot see any patient's data.

## Security

- Every doctor request checks the database for both the doctor role and an approved application. Suspending or ending verification works on the next request.
- No form or request can set a role or a status.
- Documents are rebuilt as clean images, encrypted, and stored in the database. There is no public link. Only admins can open them.
- ID photos are deleted 30 days after the decision. All photos of rejected or ended applications go after 30 days, and unsent drafts after 90 days.
- Emails to doctors only say that there is an update, not what it is.
- Applications, uploads and changes are rate limited.

## Database: `004_phase_3.sql`

Adds `doctor_profiles`, `doctor_documents`, `doctor_availability`, `doctor_time_off`, `notifications` and `appointments`. Changes and removes nothing that exists. Makes nobody a doctor.

**One new setting:** `DOCUMENT_ENCRYPTION_KEY`. While it is empty, doctor registration stays closed and everything else works.

## Known limits

- **BMDC checks are manual.** An admin compares the application with the official website. The app never claims an automatic check.
- Photos only, not PDF files.
- For MBBS and BDS doctors only. Medical assistants cannot apply.
- The encryption key cannot be changed without losing access to documents already stored.
- Admins and doctors sign in with a password only. Two-step login is still recommended.
- The rate limits and daily clean-up assume one API container, as in the compose file.
- The old imported doctor listings are separate and still unverified.

## Needed from you

| Item | Why |
|---|---|
| A trusted person who checks BMDC numbers and ID photos | Nobody can be approved without this |
| Legal review of collecting national ID photos | The Privacy page describes it, but a lawyer has not read it |
| SMTP account | A doctor's email must be confirmed before approval |
| A fluent reader for the Bangla text | It was not checked by a person |
| Live Supabase, server and domain | See the deployment guide |

## Rollback

1. Keep the database as it is. Phase 2 code runs on it.
2. Put back the files from `medinexa-phase-2.zip`, keep `.env`, and run `docker compose up --build -d`.
3. **Keep `DOCUMENT_ENCRYPTION_KEY`.** You need it when you return to Phase 3.

While Phase 2 code runs, the doctor pages are gone, doctors use the patient pages, and old documents are not deleted automatically.

To close doctor registration only, empty `DOCUMENT_ENCRYPTION_KEY` and restart the API. Put the same key back later.

## Changed files

**New (18)**

- `backend/app/admin_doctors.py`
- `backend/app/doctor.py`
- `backend/app/document_store.py`
- `backend/database/migrations/004_phase_3.sql`
- `backend/tests/test_doctors.py`
- `frontend/src/app/admin/doctors/page.js`
- `frontend/src/app/doctor-register/page.js`
- `frontend/src/app/doctor/appointments/page.js`
- `frontend/src/app/doctor/layout.js`
- `frontend/src/app/doctor/notifications/page.js`
- `frontend/src/app/doctor/page.js`
- `frontend/src/app/doctor/profile/page.js`
- `frontend/src/app/doctor/schedule/page.js`
- `frontend/src/app/doctor/security/page.js`
- `frontend/src/components/doctor/ChangeList.js`
- `frontend/src/components/doctor/NotOpenYet.js`
- `frontend/src/components/doctor/fields.js`
- `frontend/src/lib/doctor.js`

**Changed (26)**

- `.env.example`
- `backend/.env.example`
- `backend/app/admin.py`
- `backend/app/config.py`
- `backend/app/mailer.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/schemas.py`
- `backend/preflight.py`
- `backend/tests/conftest.py`
- `backend/tests/test_admin.py`
- `backend/tests/test_auth_security.py`
- `backend/tests/test_translations.py`
- `docker-compose.yml`
- `frontend/scripts/check-i18n.mjs`
- `frontend/src/app/admin/audit/page.js`
- `frontend/src/app/admin/layout.js`
- `frontend/src/app/admin/page.js`
- `frontend/src/app/login/page.js`
- `frontend/src/app/privacy/page.js`
- `frontend/src/app/register/page.js`
- `frontend/src/components/AuthCard.js`
- `frontend/src/components/admin/ui.js`
- `frontend/src/components/dashboard/DashboardShell.js`
- `frontend/src/i18n/bn.json`
- `frontend/src/lib/api.js`

No file was deleted, and no dependency was added. Documents in `docs/` and the README files were also updated.

## Next: Phase 4

Appointments: patients choose a verified doctor and a free time, and doctors accept or decline. It should open only when real doctors have set their hours.
