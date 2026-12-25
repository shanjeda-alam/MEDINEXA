# Implementation report: Hackathon MVP (Phase 7)

**Date:** 26 December 2026. Earlier work: [Phase 1](PHASE_1_REPORT.md), [2](PHASE_2_REPORT.md), [3](PHASE_3_REPORT.md), [4](PHASE_4_REPORT.md), [5](PHASE_5_REPORT.md), [6](PHASE_6_REPORT.md).

| Read next | For |
|---|---|
| [LOCAL_RUN_GUIDE.md](LOCAL_RUN_GUIDE.md) | Installing and running it on your PC |
| [HACKATHON_DEMO_GUIDE.md](HACKATHON_DEMO_GUIDE.md) | Preparing and giving the demo |
| [TEST_REPORT.md](TEST_REPORT.md) | What was run, with results |
| [IMPLEMENTATION_MATRIX.md](IMPLEMENTATION_MATRIX.md) | Status of every module |
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Setting it up |

Nothing was deployed, and no live database was read or changed.

## Problems found in finished modules, all fixed

| Severity | Problem | Now |
|---|---|---|
| High | The Location page crashed when a person refused the location, when a search failed, or when saving failed | Clear message, and the page goes on working |
| High | Photos larger than 5 MB, which many phones make, were refused | Made smaller in the browser before sending |
| High | A Bangla image result skipped the check that removes doses and false certainty | Both languages are checked |
| Medium | A whole image analysis failed when the AI left out one optional list | Tolerated |
| Medium | A map could crash the page when it closed during a zoom | Fixed |
| Medium | The nearby hospitals list could crash while it had no data | Fixed |
| Low | Technical texts such as "Groq…" appeared in errors, and some search errors and dates were not in Bangla | Plain words in both languages |
| Low | An old map address used by no page had no limit of its own | Removed, with its setting |

Found in the new code while testing: two admins pressing refund in the same moment sent it twice. It is now sent once. If an answer is lost, it can be sent again only after two minutes, and a refused repeat never shows the payment as an ordinary paid one again.

## What was completed

**Emergency SOS** (`/emergency`, `/dashboard/emergency`): a 999 button first, the location only after a press, map links, first steps for seven situations, and up to 3 own contacts. A text message opens in the phone's own app. **Medinexa sends nothing and alerts nobody**, and the page says so. An SOS button is on every page.

**Medical image analysis** (`/dashboard/image-analysis`, the old address still works): consent, file checks, results in Bangla or English marked as AI and not a diagnosis. A picture that is not medical is refused. No result is ever made up when the AI fails.

**Notifications:** each can be read alone or all together, opens its page, and older ones can be loaded. New: a reminder about a day before a confirmed visit, once per agreed time.

**Help Center** (`/help`, `/dashboard/help`): searchable answers, which say when a service is closed.

## Payment

Only for appointments, and always optional. The doctor sets a fee, the patient sees it before booking, and can pay after the doctor accepts.

| `PAYMENT_MODE` | What happens |
|---|---|
| `off` (default) | No online payment |
| `demo` | Simulated and marked **DEMO** everywhere. No gateway, no money |
| `sandbox` | SSLCOMMERZ's test system, marked **TEST** |
| `live` | Real money. Refuses to start without HTTPS and production settings |

**A real payment is "paid" only in this way:** the gateway's message has the right signature, our server asks SSLCOMMERZ itself, and the reference, the amount and the currency all match. The browser is never believed. The database also refuses a real "paid" without the gateway's number.

| Situation | Result |
|---|---|
| Forged or repeated message | Ignored |
| Wrong amount, paid twice, or marked risky by the gateway | Held for an admin |
| Closed browser after paying | Found by our own check |
| Paid visit cancelled | "Refund needed". An admin sends it with their password |
| Account deleted | The payment record stays, without a link to the person |

Card and wallet details never touch this app. SSLCOMMERZ does not learn the doctor or the reason. It demands an address, so a fixed one (`Bangladesh, Dhaka, 1000`) is sent, not the patient's.

I chose SSLCOMMERZ over bKash because one account covers cards, bKash and other wallets, and its [documentation](https://developer.sslcommerz.com/doc/v4/) and test accounts are public. **It has never been tested with SSLCOMMERZ itself.** The test address needs internet access and an account.

## Ambulance search

Search by location or by division, district and area. Each service shows its name, phone, area, distance, map, **when a person checked it and how**.

- Only an admin can add, edit, check or remove a service. A check lasts 180 days, and any edit removes it.
- **The list is empty.** I found no source that I could verify, and invented none.
- Three DEMO examples can be switched on for the presentation. They stand apart, have no number, and the database refuses them one.
- It never says that an ambulance is free, on its way or nearby now.

## Database: `008_phase_7.sql`

Adds three tables (`payments`, `ambulance_providers`, `emergency_contacts`) and three empty columns. Changes and deletes no existing data, and can run twice. Access rules are on, with no browser access. `rls_check.sql` must show **29 rows, all `OK`**.

**New settings:** `PAYMENT_MODE`, `SSLCOMMERZ_STORE_ID`, `SSLCOMMERZ_STORE_PASSWORD`, `PUBLIC_API_URL`. **Removed:** `GOOGLE_MAPS_API_KEY`, which nothing used. No new package runs on the server.

## Accounts and approvals still required

| Item | For |
|---|---|
| **Which Supabase project holds the real users** | Any live step. It is still **UNVERIFIED** |
| **A working AI key.** For Xingchi also its permission for this app. Safer: Groq or OpenAI, with a spending limit | AI chat, photos, lab explanations |
| SMTP account and DNS records | Emails, and the first admin |
| SSLCOMMERZ sandbox, then an approved merchant account | Payment |
| Checked ambulance providers | Ambulance search |
| Server, domain, HTTPS | Going live |
| Lawyer | Privacy, Terms, payments and refunds, health documents, prescriptions |
| Clinician | First aid steps, AI and emergency texts, urgent lab values |
| Fluent reader | All new Bangla text |

## Known limits

- **SOS does not contact anyone by itself.** No SMS service is included.
- First aid steps are based on the [NHS](https://www.nhs.uk/conditions/first-aid), the [British Red Cross](https://redcross.org.uk/first-aid/learn-first-aid/stroke) and the [WHO](https://www.who.int/teams/control-of-neglected-tropical-diseases/snakebite-envenoming/treatment). **No clinician has reviewed them.**
- 16263, the government health line, was [out of service for about a month in 2026](https://bdnews24.com/health/imgu0p6zxc). The page says that it does not always answer. Phone it before the demo.
- Refunds are for the whole amount only. If the gateway refuses a repeated refund, an admin must look in its own panel.
- A payment does not hold or guarantee a time, and an unpaid visit is not cancelled.
- Reminders need the server to run at that time. One API container only.
- The map and the hospital search need OpenStreetMap, which was not reachable in the tests.
- Limits of earlier phases still apply. See their reports and the readiness report.

## Going back to Phase 6

Close payment and finish open refunds. Put back the files of `medinexa-phase-6.zip`, keep `.env` and the database, and run `docker compose up --build -d`. This was tested on the new database. Phase 6 has no page for payments, ambulances or contacts. The data stays for when you return.

## Added after the MVP: another AI provider and a simple local start

**AI provider.** Chat, photos, lab explanations and translations now go through one place (`backend/app/ai_provider.py`). `AI_PROVIDER=groq` works as before. `openai_compatible` takes any address, key and model from the environment.

| Rule | How |
|---|---|
| The key stays in the backend | Never in the website, an answer or a log. Logs hold only the HTTP status and the provider's short error code |
| No guessed model name | `check_ai.py` lists the names that your key may use |
| Honest failure | The true error in `check_ai.py` and the log, plain words for patients. An answer that stops halfway is not shown |
| Limits | 60 to 75 seconds, one repeat only for a fault on their side, and the daily limits as before |
| True consent | The server tells the website who receives the data, and the texts name that company |
| Emergencies | 999 advice needs no AI |

**Google Gemini** has its own adapter for Google's Interactions API (`backend/app/gemini_provider.py`): `AI_PROVIDER=google_gemini`. It covers the chat, photos, lab explanations and translations. A wrong key, a missing model or a used-up limit gives an honest error, and no other model is used silently. **It was tested with a local server in Google's documented format, not with Google.**

**`api.xingchiapi.com` can be configured, but it is not confirmed.** Read [LOCAL_RUN_GUIDE.md](LOCAL_RUN_GUIDE.md) first: other people report that it refuses programs like this one, and nobody says who runs it. Medinexa does not disguise itself to get in.

**Local start.** `setup_local.py` makes the settings files, and `docker-compose.demo.yml` adds an empty database.

**Fixed on the way:** the build no longer needs Google's font server, and `rls_check.sql` works on an ordinary PostgreSQL.

## Changed files

**New**

- `backend/app/ai_provider.py`
- `backend/app/gemini_provider.py`
- `backend/tests/test_gemini_provider.py`
- `backend/check_ai.py`
- `backend/tests/test_ai_provider.py`
- `docker-compose.demo.yml`
- `docs/LOCAL_RUN_GUIDE.md`
- `frontend/src/components/AiProvider.js`
- `frontend/src/fonts/` (11 font files and their licences)
- `setup_local.py`
- `backend/app/emergency.py`
- `backend/app/payments.py`
- `backend/database/migrations/008_phase_7.sql`
- `backend/tests/test_emergency.py`
- `backend/tests/test_payments.py`
- `docs/HACKATHON_DEMO_GUIDE.md`
- `docs/PHASE_6_REPORT.md`
- `docs/TEST_REPORT.md`
- `frontend/src/app/admin/ambulances/page.js`
- `frontend/src/app/admin/payments/page.js`
- `frontend/src/app/ambulance/page.js`
- `frontend/src/app/dashboard/ambulance/page.js`
- `frontend/src/app/dashboard/emergency/page.js`
- `frontend/src/app/dashboard/help/page.js`
- `frontend/src/app/dashboard/image-analysis/page.js`
- `frontend/src/app/dashboard/payments/page.js`
- `frontend/src/app/emergency/page.js`
- `frontend/src/app/help/page.js`
- `frontend/src/components/HelpCenter.js`
- `frontend/src/components/PublicPage.js`
- `frontend/src/components/doctor/FeeCard.js`
- `frontend/src/components/emergency/AmbulanceSearch.js`
- `frontend/src/components/emergency/EmergencyHome.js`
- `frontend/src/components/payments/PayForVisit.js`
- `frontend/src/components/payments/ui.js`
- `frontend/src/lib/ambulance.js`
- `frontend/src/lib/location.js`
- `frontend/src/lib/payments.js`
- `frontend/src/lib/photo.js`

**Changed**

- `backend/Dockerfile`
- `frontend/src/app/layout.js`
- `frontend/src/components/dashboard/PhotoConsent.js`
- `frontend/src/components/records/LabPanel.js`
- `.env.example`
- `README.md`
- `backend/.env.example`
- `backend/app/ai_service.py`
- `backend/app/appointments.py`
- `backend/app/booking.py`
- `backend/app/config.py`
- `backend/app/doctor.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/safety.py`
- `backend/app/schemas.py`
- `backend/database/repair_phase_3_tables.sql`
- `backend/database/rls_check.sql`
- `backend/database/version_check.sql`
- `backend/preflight.py`
- `backend/tests/conftest.py`
- `backend/tests/test_appointments.py`
- `backend/tests/test_chat_safety.py`
- `backend/tests/test_doctors.py`
- `backend/tests/test_production_audit.py`
- `backend/tests/test_translations.py`
- `docker-compose.yml`
- `docs/DEPLOYMENT_GUIDE.md`
- `docs/IMPLEMENTATION_MATRIX.md`
- `docs/IMPLEMENTATION_REPORT.md`
- `docs/PRODUCTION_READINESS_REPORT.md`
- `docs/SUPABASE_SETUP.md`
- `frontend/.env.example`
- `frontend/eslint.config.mjs`
- `frontend/next.config.mjs`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/scripts/check-i18n.mjs`
- `frontend/src/app/admin/audit/page.js`
- `frontend/src/app/dashboard/chatbot/page.js`
- `frontend/src/app/dashboard/location/page.js`
- `frontend/src/app/dashboard/page.js`
- `frontend/src/app/doctor/appointments/page.js`
- `frontend/src/app/doctor/schedule/page.js`
- `frontend/src/app/globals.css`
- `frontend/src/app/privacy/page.js`
- `frontend/src/app/terms/page.js`
- `frontend/src/components/CtaAndFooter.js`
- `frontend/src/components/Navbar.js`
- `frontend/src/components/NotificationList.js`
- `frontend/src/components/appointments/FindDoctor.js`
- `frontend/src/components/appointments/MyVisits.js`
- `frontend/src/components/dashboard/DashboardShell.js`
- `frontend/src/components/dashboard/HospitalMap.js`
- `frontend/src/components/dashboard/NearbyHospitalsSection.js`
- `frontend/src/components/doctor/BookingCard.js`
- `frontend/src/i18n/bn.json`
- `frontend/src/lib/doctor.js`

**Removed or moved**

- `frontend/src/app/api/hospitals/route.js`
- `frontend/src/app/dashboard/industrial-defect/page.js`

The photo page moved to `image-analysis`. No feature was removed.
