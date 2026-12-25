# Phase 5 implementation report: blood donors

> Kept for reference. The newest report is [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md).

**Date:** 25 December 2026. Earlier work: [Phase 1](PHASE_1_REPORT.md), [Phase 2](PHASE_2_REPORT.md), [Phase 3](PHASE_3_REPORT.md), [readiness audit](PRODUCTION_READINESS_REPORT.md), [Phase 4](PHASE_4_REPORT.md).

> **Corrected release.** After the first Phase 5 ZIP, the documents, the example sender name and the database checks were corrected. No feature was changed. See [Release correction](#release-correction).

## Status

| Area | Status |
|---|---|
| Donors, search, requests, moderation | **Implemented and tested** in a local production rehearsal |
| Open to the public | **No.** An admin must open it, after the reviews below |
| Legal review, medical review, a person who reads reports | **Not done.** Needs you |
| Phone verification by SMS | **Not built.** It needs a paid SMS provider. The page says that blood group, health and identity are not checked. It does not mention the phone number |
| Live Supabase, Groq, email and maps | **Not tested.** The live Supabase project is **UNVERIFIED** until the owner confirms it |
| Docker image build | **Not tested.** Docker Hub is not reachable from the test environment |
| Deployed, or run on your live database | **No** |

## Test results

| Check | Passed | Failed |
|---|---|---|
| Backend tests (88 new for blood donors, 1 for the version check) | 431 | 0 |
| Blood donors in a real browser: donor, requester, admin | 38 | 0 |
| Appointments | 38 | 0 |
| Doctor registration to dashboard | 39 | 0 |
| Admin Panel | 23 | 0 |
| Patient App | 58 | 0 |
| First-launch state | 12 | 0 |
| Pages in 2 languages, desktop and mobile, donor service closed and open | 180 | 0 |
| Hostile input: 7,004 requests | No server errors | 0 |
| Production build, lint | Pass, 1 old warning | 0 |
| Translations, 1,225 texts | No gaps | 0 |
| npm audit | 0 vulnerabilities | 0 |
| pip-audit | 1 known finding, not reachable | |

**Stress test on a real server process:** 40 people were donors and requesters at once, and accepted, declined, donated, left, closed requests and were stopped by an admin at random. Nine runs of about 1,500 actions: no phone number shown wrongly, no duplicate request, no donor asked more than three times a week, no server error.

**Also checked**
- **Migration:** old data is kept, and the file can run twice. The old demo requests are not copied, shown or matched.
- **Rollback:** the API of v1.0, Phase 2, the audited Phase 3 release and Phase 4 run on the new database.
- **Backup and restore** with donors, requests and answers in the data: every row identical, 21 tables `OK`.
- **Bangladesh time** decides what "today" is.

All donors and requests in the tests were test accounts in throwaway databases. None are in the release. Groq and the mail server were local stand-ins.

**pip-audit:** Pillow 13.0.0, CVE-2026-137940. It has no fix, and this app does not use the affected function.

## What was built

**The switch.** While the service is closed, the Blood Bank page stays the labelled demo it was. When an admin opens it, all sample records disappear from the page, the home page and the AI's answers. If there are no real donors, it says so.

**Donors** (`/dashboard/blood-bank`, "I am a donor")
- Join with two separate agreements: the details are true, and the listing is allowed.
- Pause, edit, or leave. Leaving deletes the donor details at once, even while the service is closed.
- Read each request before answering: accept, decline, or never be asked for that person again.
- Stop sharing the number, record a donation, and report a person.

**People who need blood**
- Make a request for themselves, family, or someone who asked them. Up to 10 matching donors in the district are asked, nearest area first.
- Search by blood group, division, district, area and availability, and ask more donors.
- Follow each answer, then close or cancel.

**Admins** (`/admin/blood`)
- Open or close the service. Handle reports, remove a request, stop or allow a donor, suspend an account.

**Notifications** in the app and by email, in both languages.

## Rules

| Rule | Value |
|---|---|
| Who can join, search or ask | Accounts with a confirmed email |
| Donor age | 18 to 60, checked again every day |
| After a donation | Not asked for 120 days |
| Donor must confirm they are still available | Every 180 days, or they are hidden. Deleted after 365 days |
| Questions to one donor | 3 a week |
| Requests | 2 open, 3 a day, 1 per blood group and phone number |
| Donors per request | 30 |
| Searches | 20 a minute, 150 a day |
| Date needed | Today to 30 days ahead |

**Where the age and the wait come from.** Bangladesh sources give 18 to 60 years and about four months between donations ([Daily Star](https://thedailystar.net/node/605524), [KYAMC hospital](https://old.kyamc.edu.bd/departments/blood-transfusion-medicine)). They do not fully agree: one [article citing the national guideline](https://banglajol.info/index.php/BIRDEM/article/view/31295/21065) gives 18 to 50 years, and KYAMC gives six months for women. **A blood transfusion doctor must confirm these values before you open the service.** They are at the top of `backend/app/blood.py`.

The page never says that a donor is medically fit. It matches the same blood group only, and gives no advice about which groups can be mixed.

## Privacy

| Information | Who sees it |
|---|---|
| Donor's chosen name, blood group, district, area, availability | Signed-in people with a confirmed email, only while the donor is available |
| Donor's full name and phone | One requester, after the donor accepts, while the request is open |
| Date of birth | Nobody. Only used to check the age |
| Requester's contact name and phone | One donor, after accepting, while the request is open |
| Exact address or live location | Never collected. A house or flat address is refused |

- Phone numbers typed into names or notes are refused, in English and Bangla digits.
- Admins see no phone numbers, full names or birth dates. Looking up a requester's account is logged.
- Emails and the audit log contain no name, blood group, place or number.
- Contact details are erased 30 days after a request ends, the list of donors asked after 90 days, handled reports after a year.
- Deleting an account removes everything above and ends its requests at once.

### Security findings in this phase, all fixed

| Finding | Fix |
|---|---|
| A donor stopped by an admin could leave, join again and be listed | The stop is kept on the account |
| Requests sent at the same instant could ask one donor more than 3 times a week | They now wait for each other |
| Rare lock clashes gave one person in about 1,500 a "busy" message | Fixed order of locks. None in nine repeated runs |

## Database: `006_phase_5.sql`

Adds four tables (`donor_profiles`, `donor_requests`, `donor_contacts`, `user_reports`) and two empty columns on `users`. Changes and deletes no data. The service stays closed. `rls_check.sql` must show **21 rows, all `OK`**. Which files to run depends on the starting version: see Step 4 of the [deployment guide](DEPLOYMENT_GUIDE.md).

**No new settings and no new dependencies.**

## Known limits

- **Nothing proves that a donor or a request is genuine.** Email is confirmed, but the phone number, identity and blood group are not. The page says so for blood group, health and identity, but not for the phone number.
- Once a number was shown, we cannot take it back from someone who wrote it down.
- A suspended person can make a new account with another email and phone number.
- Donors are told in the app and by email only. In an urgent case that can be too slow, so every page sends people to 999 and hospital blood banks first.
- Blood components (platelets, plasma) are not handled separately.
- The address check catches common words such as "house" or "flat", not every address.
- Run one API container, as before.

## Needed from you

| Item | Why |
|---|---|
| **A lawyer** | Consent wording, the Privacy and Terms sections, and whether a matching service needs a licence or notice under the [Safe Blood Transfusion Act 2002](https://bdlaws.minlaw.gov.bd/act-889.html). I could not confirm this |
| **A blood transfusion doctor** | Age limits, waiting time and the safety text |
| **A person who reads reports every day** | The app collects complaints but does not judge them |
| **Working email** | Donors hear about requests this way |
| **An SMS provider**, if you want checked phone numbers | Costs money for each message |
| A fluent reader for the new Bangla text | Not checked by a person |
| Everything in the readiness report | The public launch is still **NO-GO** until those steps are done |

## Rollback

To stop the service only, press **Close the service** in Admin Panel > Blood Donation. No rollback is needed.

To go back to Phase 4:

1. Close the service. In **Blood requests**, remove the open ones, so that no phone number stays shared.
2. Keep the database as it is.
3. Put back the files of `medinexa-phase-4.zip`, keep `.env`, and run `docker compose up --build -d`.

Phase 4 shows the demo page again and cannot reach the donor tables. Its daily cleaning does not cover them, so do not stay on it longer than needed. Donors cannot delete only their donor details there, but deleting the account still removes everything. Notifications about blood appear there without text.

## Release correction

| Problem in the first Phase 5 ZIP | Correction |
|---|---|
| The guide told you to use the Supabase project starting `aiqv`, without proof | Marked **UNVERIFIED**. New Step 0 shows the owner how to find the project with the real users, using read-only checks. Nothing on a live project comes before it |
| New sign-ups were switched off in Step 5, before the first admin in Step 11 | Google goes off first. The first admin registers, confirms and is promoted. Only then are sign-ups switched off, and only in Supabase Authentication |
| One list of files for every database | A fresh database and each existing version have their own list |
| A failed check said "run the files again" | Stop, back up, find the cause, then run only the file for that table. The app's own messages and the check files say the same |
| The readiness report still spoke of four files and 17 tables | Six files and 21 tables. Phases 4 and 5 are listed as implemented, not live-tested |
| `Doctor SphareAi` in the README files and the example email sender | `Medinexa AI`. The email address is unchanged, and your own `.env` was not touched |

**New file:** `backend/database/version_check.sql` only reads. It says which version a database has and which files are missing. It gave the right answer at every step from an empty database to Phase 5, and for the original app's own schema.

**Tested, and worth knowing:** running all six files again does **not** remove an access policy that someone added by hand, and does not protect tables that are not from this app. That is why the guide now asks for the cause first.

**Changed in this correction:** `README.md`, `.env.example`, `backend/.env.example`, `backend/README.md`, `backend/app/main.py` (two start-up messages), `backend/database/rls_check.sql` and `repair_phase_3_tables.sql` (comments), `backend/tests/test_production_audit.py`, and the documents.

**Not changed, for you to decide:** the public website pages, the AI's introduction and the API's name still say `Doctor SphareAi`.

## Changed files in Phase 5

**New**

- `backend/app/blood.py`
- `backend/database/migrations/006_phase_5.sql`
- `backend/tests/test_blood.py`
- `frontend/src/app/admin/blood/page.js`
- `frontend/src/components/admin/AccountDetail.js`
- `frontend/src/components/blood/DemoBloodBank.js`
- `frontend/src/components/blood/DonorHome.js`
- `frontend/src/components/blood/FindDonors.js`
- `frontend/src/components/blood/MyRequests.js`
- `frontend/src/components/blood/shared.js`
- `frontend/src/lib/blood.js`

**Changed**

- `backend/app/admin.py`
- `backend/app/ai_service.py`
- `backend/app/booking.py`
- `backend/app/data_service.py`
- `backend/app/mailer.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/schemas.py`
- `backend/database/repair_phase_3_tables.sql`
- `backend/tests/conftest.py`
- `backend/tests/test_admin.py`
- `backend/tests/test_appointments.py`
- `backend/tests/test_production_audit.py`
- `backend/tests/test_translations.py`
- `frontend/scripts/check-i18n.mjs`
- `frontend/src/app/admin/accounts/page.js`
- `frontend/src/app/admin/appointments/page.js`
- `frontend/src/app/admin/audit/page.js`
- `frontend/src/app/admin/page.js`
- `frontend/src/app/dashboard/blood-bank/page.js`
- `frontend/src/app/dashboard/page.js`
- `frontend/src/app/layout.js`
- `frontend/src/app/privacy/page.js`
- `frontend/src/app/terms/page.js`
- `frontend/src/components/BloodDonorSection.js`
- `frontend/src/components/CtaAndFooter.js`
- `frontend/src/components/HealthcareFeatureSection.js`
- `frontend/src/components/HeroSection.js`
- `frontend/src/components/ServicesSection.js`
- `frontend/src/components/dashboard/AccountSettings.js`
- `frontend/src/components/dashboard/DashboardShell.js`
- `frontend/src/i18n/bn.json`
- `frontend/src/lib/doctor.js`

The old demo page moved to `frontend/src/components/blood/DemoBloodBank.js`. Nothing was removed.

## Next: Phase 6

Medical records, prescriptions and lab reports. Not started.
