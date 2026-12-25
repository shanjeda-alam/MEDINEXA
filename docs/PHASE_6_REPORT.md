# Phase 6 implementation report: medical records, lab reports, prescriptions

> Kept for reference. The newest report is [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md).

**Date:** 25 December 2026. Earlier work: [Phase 1](PHASE_1_REPORT.md), [Phase 2](PHASE_2_REPORT.md), [Phase 3](PHASE_3_REPORT.md), [readiness audit](PRODUCTION_READINESS_REPORT.md), [Phase 4](PHASE_4_REPORT.md), [Phase 5](PHASE_5_REPORT.md).

## Status

| Area | Status |
|---|---|
| Medical records, sharing, lab explanations, prescriptions | **Implemented and tested** in a local production rehearsal |
| Open to the public | **No.** Three separate services, all closed. Each needs a server key and an admin's switch, after the reviews below |
| Legal review, clinician review | **Not done.** Needs you |
| Virus scanner | **Optional and not included.** Tested with a real ClamAV here. Without one, files are still checked and dangerous PDFs refused |
| Live Supabase, Groq, email | **Not tested.** The live Supabase project is still **UNVERIFIED** |
| Docker image build | **Not tested.** Docker Hub is not reachable from the test environment |
| Deployed, or run on your live database | **No** |

## Test results

Run on the files in the ZIP.

| Check | Passed | Failed |
|---|---|---|
| Backend tests (197 new for this phase) | 628 | 0 |
| Records, lab reports and prescriptions in a real browser: patient, doctor, admin | 49 | 0 |
| Blood donors | 38 | 0 |
| Appointments | 38 | 0 |
| Doctor registration to dashboard | 39 | 0 |
| Admin Panel | 23 | 0 |
| Patient App | 58 | 0 |
| First-launch state | 12 | 0 |
| Pages in 2 languages, desktop and mobile, services closed and open | 252 | 0 |
| Hostile input: 8,979 requests to every API route | No server errors | 0 |
| Production build, lint | Pass, 1 old warning | 0 |
| Translations, 1,414 texts | No gaps | 0 |
| npm audit | 0 vulnerabilities | 0 |
| pip-audit | 1 known finding, not reachable | |
| Real secrets in the ZIP | 0 found | 0 |

**Stress test on a real server process:** 20 patients and 2 doctors uploaded, shared, stopped, opened, deleted and left at the same time. No file reached the wrong person, no record was shared twice, and of five changes sent to one prescription at once exactly one won. No server errors. Of 60 PDFs sent in the same second, 10 were stored and 50 uploads got a "busy, try again" message. When repeated, all were stored within about 10 seconds.

**Also checked**
- **Migration:** from Phase 5 and from every earlier version. Old data is kept, and the file can run twice.
- **Backup and restore:** every row identical, files and prescriptions open again. The backup file shows no readable text from documents, lab readings or prescriptions. Chats, profiles and appointments are still readable in it, as before, so keep backups private. With a wrong key the server refuses to start.
- **Rollback:** the API of v1.0, Phase 2, the audited Phase 3, Phase 4 and Phase 5 runs on the new database. Deleting an account there does not leave readable data.
- **PDF prescriptions:** 120 random mixed Bangla and English ones were printed and read back.

All patients, doctors, medicines and reports in the tests were made up, in throwaway databases. None are in the release. Groq and the mail server were local stand-ins, so **the quality of real AI answers is not tested**.

**pip-audit:** Pillow 13.0.0, CVE-2026-137940. It has no fix, and this app does not use the affected function.

## What was built

**Medical records** (`/dashboard/records`)
- Upload a PDF, JPEG, PNG or WebP with its kind, date, title, hospital, doctor and a private note.
- View, download, edit the details, delete, search and filter. Download all files at once.
- See which doctors can open a document, until when, and how often they opened it.

**Sharing**
- The patient chooses the documents, one verified doctor, a reason, and 1, 7 or 30 days. Then agrees.
- Permission is checked at every page the doctor opens. It ends at once when the patient stops it, the time is over, or the doctor is suspended or no longer verified.
- Doctors see pages as pictures (`/doctor/shared-records`). They never get the file, its name or the private note.

**Lab reports** (`/dashboard/lab-reports`)
1. The patient agrees, and the report is read once.
2. The patient compares every value with the report and unticks wrong ones.
3. The app compares each value with the range **printed on that report**, and the AI explains in Bangla or English what each test looks at.

**Prescriptions** (`/dashboard/prescriptions`, `/doctor/prescriptions`)
- A verified doctor writes one for a patient whose visit has begun, up to 90 days after it, and signs with their password.
- An issued prescription can never be changed. A correction is a new one, and the old one stays, marked "Replaced: do not use". Cancelling needs a reason that the patient reads.
- Patients read and download a PDF in either language. They cannot edit anything.

**Admins** (`/admin/health`) open or close each service and see totals only.

**One name.** The whole project was searched. The website, page titles, AI introduction, API name and documents now say `Medinexa AI`.

## Limits of the AI

| Rule | How it is kept |
|---|---|
| Never write a prescription | No connection exists between the AI and prescriptions. Only a verified doctor's form creates one, and the form suggests no medicine or dose |
| Never invent a value or range | A value is kept only if it is printed next to its test. For photos, the patient confirms each value. No printed range means no comparison |
| No diagnosis, no medicine advice | The AI receives only test names and "below", "within" or "above", never the numbers. Sentences with a diagnosis, a medicine, a number, false comfort or a link are removed |
| Urgent results | Ordinary code, not the AI, marks them and tells the patient to contact a doctor today, or 999 if very ill |
| Say what is unknown | Every explanation states that it does not know age, symptoms or medicines, and that it is not a diagnosis |

The AI **chat** is also told never to prescribe, but there it is an instruction to the model, not a technical block.

### Urgent values: a clinician must review this list

| Test | Marked urgent |
|---|---|
| Potassium | 2.5 or less, 6.0 or more mmol/L |
| Sodium | 120 or less, 160 or more mmol/L |
| Glucose | 50 or less, 350 or more mg/dL (2.8 and 19.4 mmol/L) |
| Haemoglobin | 7 g/dL or less |
| Platelets | 30 or less, 1,000 or more ×10³/µL |

I chose these after comparing published hospital lists ([Avera](https://www.avera.org/app/files/public/cf2d4c33-2a35-412b-b0f8-6650ba3460a4/A_Comprehensive%20Avera%20Critical%20Values%20List_072823-final.pdf), [Nationwide Children's](https://www.nationwidechildrens.org/-/media/nch/specialties/laboratory-services/live-sitecore-lab-services-documents/critical-laboratory-values.pdf), [Toronto survey](https://lmp.utoronto.ca/db-resource/biochemistry-and-haematology-critical-values-policies-across-gta)). **The lists differ from each other**, and children and newborns need other limits. Every other test is never marked, and the page says so.

## Privacy and security

| Information | Who can see it |
|---|---|
| Files, titles, dates, hospital, doctor names | The patient, and a doctor while the patient shares that document |
| Private note, file name, original file | The patient only |
| Lab values and explanations | The patient only |
| Prescriptions | The patient and the doctor who wrote it |
| Any of the above in the Admin Panel | Nobody. Totals only |

- **No storage bucket.** Files and details are encrypted in the private database with `RECORDS_ENCRYPTION_KEY`. Each is tied to its owner, so a swapped row does not open. There is no link to a file.
- **Whoever runs the server holds that key** and could technically read the data. The Privacy page says so.
- **PDFs** are opened only in a separate, limited process without passwords or keys. PDFs with scripts, forms or attached files are refused. Pictures are rebuilt for viewing, without location data.
- **Limits:** 5 MB and 30 pages a file, 100 documents and 60 MB a patient, 250 MB for the whole site (`RECORDS_TOTAL_MB`).
- **Every** upload, download, deletion, share, opened page, reading, explanation and prescription is in the audit log, without titles, names or values.
- **Kept** until the patient deletes it. Old shares are forgotten after 90 days. Deleting the account deletes everything, including the prescriptions on the doctor's side. If a doctor leaves, the patient keeps the prescription.
- **Emails** only say that there is news. They never mention a medicine or a report.

### Findings in this phase, all fixed

| Severity | Finding | Fix |
|---|---|---|
| **Critical for safety** | The PDF library printed wrong letters for a medicine that followed a Bangla line | Cause fixed. Also, every prescription PDF is read back before it is sent, and is refused if a medicine, dose or status does not match |
| High | A lab value could be taken from the neighbouring test on the same page | A value must stand next to its own test |
| Medium | The Bangla label for "Strength" also said "dose" | The two words are now clearly different |
| Medium | "Red cell count" was removed as if it were a phone line | Fixed |
| Medium | The repair file failed once prescriptions existed | Fixed. It still removes only empty tables |
| Low | Bangla vowel signs disappeared from file names | Fixed |

## Database: `007_phase_6.sql`

Adds five tables (`medical_records`, `record_files`, `record_shares`, `lab_readings`, `prescriptions`) and a rule that refuses to rewrite a prescription. Changes and deletes no existing data. All five have access rules on and no browser access. `version_check.sql` must say `PHASE 6: nothing to run`, and `rls_check.sql` must show **26 rows, all `OK`**.

**New settings:** `RECORDS_ENCRYPTION_KEY`, `RECORDS_TOTAL_MB`, `CLAMAV_HOST`, `CLAMAV_PORT`. All may stay empty.
**New packages:** `pypdf`, `pypdfium2`, `fpdf2`, `uharfbuzz`. The Bangla font in the PDF is Hind Siliguri, with its licence.

## Known limits

- **Losing `RECORDS_ENCRYPTION_KEY` loses every document and prescription.** It cannot be changed later in this release.
- Documents live in the database, so the database and its backups grow. Check your Supabase plan's limit.
- A doctor can still photograph the screen. Stopping a share cannot take back what was seen.
- Removing names from a lab report before the AI reads it can miss some. Photos are sent whole. The patient is told both.
- Explanations cover what is printed as a table of tests. Unusual layouts may give nothing. The patient is then told to ask a doctor.
- **The PDF has no legal digital signature.** A pharmacy cannot check it online, and a downloaded copy does not show a later correction.
- The app does not check doses, allergies or interactions. The doctor confirms having done so.
- Only the doctor's password protects signing. There is no two-step login yet.
- Identity is not verified: a prescription carries the name that the doctor confirms.
- Run one API container, as before.
- When the blood donor service is open, the home page can show its old "demo" labels for under a tenth of a second while it loads. This comes from Phase 5. One browser check first failed on the ZIP because it looked in that instant. It passed twice after waiting one second.

## Needed from you

| Item | Why |
|---|---|
| **A lawyer** | Storing health documents, sending reports to an AI company abroad, consent wording, Privacy and Terms, how long prescriptions must be kept, and **whether an electronic prescription without a certified signature is valid in Bangladesh**. I could not confirm this. One [BIRDEM article](https://banglajol.info/index.php/BIRDEM/article/view/50971/36262) said that no telemedicine law or guideline existed when it was written, and that may have changed |
| **A clinician** | The urgent list, the explanation texts in both languages, and what a prescription must show ([BMDC code of ethics](https://www.bmdc.org.bd/docs/EthicsBookMakeupfinal.pdf)) |
| **A real Groq key** | To test real answers with made-up reports before opening |
| **A safe place for the new key** | Apart from the database backups |
| **ClamAV**, if wanted | A scanner needs a server with much more memory |
| A fluent reader for the new Bangla text | Not checked by a person |
| Everything in the readiness report | The public launch is still **NO-GO** until those steps are done |

## Rollback

To stop a service only, use **Admin Panel > Health Records > Close the service**. Patients keep access to what they have.

To go back to Phase 5:

1. Close the three services. Ask patients to download what they need, because Phase 5 has no page for it.
2. Keep the database as it is, and keep `RECORDS_ENCRYPTION_KEY` safe.
3. Put back the files of `medinexa-phase-5.zip`, keep `.env`, and run `docker compose up --build -d`.

Phase 5 cannot open the new tables, and nobody can share or prescribe there. Doctors cannot cancel a prescription, so do not stay on it longer than needed. New kinds of notifications appear without text. Deleting an account still removes everything. Coming back to Phase 6 with the same key shows all documents again. **Do not delete the new tables**: that destroys patients' documents.

## Names left on purpose

| Name | Why |
|---|---|
| `MedinexaAI/1.0` in requests to OpenStreetMap | A technical name for another service. Patients never see it |
| `medinexa_language`, cookie, folder and container names, domains, API addresses | Changing them would sign people out or break links |
| Old names in the earlier reports and `PROJECT_AUDIT.md` | They describe what was found then |

## Changed files

**New**

- `backend/app/fonts/HindSiliguri-bengali-Bold.ttf`
- `backend/app/fonts/HindSiliguri-bengali-Regular.ttf`
- `backend/app/fonts/HindSiliguri-latin-Bold.ttf`
- `backend/app/fonts/HindSiliguri-latin-Regular.ttf`
- `backend/app/fonts/OFL.txt`
- `backend/app/lab.py`
- `backend/app/pdf_safety.py`
- `backend/app/pdf_worker.py`
- `backend/app/prescription_pdf.py`
- `backend/app/prescriptions.py`
- `backend/app/record_store.py`
- `backend/app/records.py`
- `backend/database/migrations/007_phase_6.sql`
- `backend/tests/test_lab.py`
- `backend/tests/test_prescriptions.py`
- `backend/tests/test_records.py`
- `docs/PHASE_5_REPORT.md`
- `frontend/src/app/admin/health/page.js`
- `frontend/src/app/dashboard/lab-reports/page.js`
- `frontend/src/app/dashboard/prescriptions/page.js`
- `frontend/src/app/dashboard/records/page.js`
- `frontend/src/app/doctor/prescriptions/page.js`
- `frontend/src/app/doctor/shared-records/page.js`
- `frontend/src/components/records/LabPanel.js`
- `frontend/src/components/records/PrescriptionCard.js`
- `frontend/src/components/records/RecordCard.js`
- `frontend/src/components/records/RecordForm.js`
- `frontend/src/components/records/RecordsHome.js`
- `frontend/src/components/records/Sharing.js`
- `frontend/src/components/records/Viewer.js`
- `frontend/src/lib/records.js`

**Changed**

- `.env.example`
- `backend/.env.example`
- `backend/app/ai_service.py`
- `backend/app/booking.py`
- `backend/app/config.py`
- `backend/app/hospital_service.py`
- `backend/app/mailer.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/schemas.py`
- `backend/database/repair_phase_3_tables.sql`
- `backend/database/rls_check.sql`
- `backend/database/version_check.sql`
- `backend/preflight.py`
- `backend/requirements.txt`
- `backend/seed_demo_user.py`
- `backend/tests/conftest.py`
- `backend/tests/test_blood.py`
- `backend/tests/test_doctors.py`
- `backend/tests/test_production_audit.py`
- `backend/tests/test_translations.py`
- `docker-compose.yml`
- `docs/DEPLOYMENT_GUIDE.md`
- `docs/IMPLEMENTATION_MATRIX.md`
- `docs/IMPLEMENTATION_REPORT.md`
- `docs/PRODUCTION_READINESS_REPORT.md`
- `docs/SUPABASE_SETUP.md`
- `frontend/scripts/check-i18n.mjs`
- `frontend/src/app/admin/audit/page.js`
- `frontend/src/app/dashboard/chatbot/page.js`
- `frontend/src/app/dashboard/page.js`
- `frontend/src/app/layout.js`
- `frontend/src/app/login/page.js`
- `frontend/src/app/privacy/page.js`
- `frontend/src/app/register/page.js`
- `frontend/src/app/terms/page.js`
- `frontend/src/components/AuthCard.js`
- `frontend/src/components/CtaAndFooter.js`
- `frontend/src/components/HealthcareFeatureSection.js`
- `frontend/src/components/HeroSection.js`
- `frontend/src/components/LegalPage.js`
- `frontend/src/components/Navbar.js`
- `frontend/src/components/dashboard/AccountSettings.js`
- `frontend/src/components/dashboard/DashboardShell.js`
- `frontend/src/i18n/I18nProvider.js`
- `frontend/src/i18n/bn.json`
- `frontend/src/lib/doctor.js`

No feature was removed.

## Next

Phase 7 is not started.
