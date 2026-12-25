# Status matrix, Hackathon MVP

26 December 2026.

- **COMPLETE:** built and tested on local test copies. **Not live-tested:** nothing here has run on your real server, database, email, AI or payment account.
- **BLOCKED:** cannot work without something from outside.
- **DEFERRED:** outside the hackathon scope. No code, and the website does not advertise it.

| # | Module | Status | What exists now | Still needed from you |
|---|---|---|---|---|
| 1 | Admin Panel | COMPLETE | Accounts, doctor verification, appointments, payments, ambulances, blood donation, health record totals, listings, audit log | Choose the first admin |
| 2 | Doctor Dashboard | COMPLETE | Profile, schedule, fee, requests, payment state, notifications, security | |
| 3 | Doctor registration and verification | COMPLETE | Encrypted documents, manual review | A person who checks BMDC numbers, legal review |
| 4 | Appointments | COMPLETE | Booking, accept, decline, change, cancel, reminder a day before | Real verified doctors, legal review |
| 5 | Blood donors | COMPLETE | Consent, search, controlled contact sharing, reports | Legal and transfusion doctor's review, a daily reader of reports |
| 6 | Medical records | COMPLETE | Encrypted, shared only by the patient, for a limited time | Legal review, a safe place for the key |
| 7 | Digital prescriptions | COMPLETE | By verified doctors only, PDF in both languages. No certified signature | Legal and clinician review |
| 8 | Lab report explanation | COMPLETE | Compared only with the printed range | Clinician review, AI key |
| 9 | AI chat with memory | COMPLETE | Per patient, erasable, emergency rules outside the AI | Live test with a real AI key |
| 10 | Medical image analysis | **COMPLETE** (was PARTIAL) | Consent, checks, large phone photos made smaller, results in both languages, honest errors | Live test with a real AI key |
| 11 | Emergency SOS | **COMPLETE** (was PARTIAL) | With and without an account: 999, location, own contacts, first steps | Clinician review of the first aid text |
| 12 | Notifications | **COMPLETE** (was PARTIAL) | In the app and by email, read and unread, reminders, no duplicates. No SMS or push | SMTP account |
| 13 | Support and Help Center | **COMPLETE** (was PARTIAL) | Searchable answers in both languages, contact email. No ticket system, on purpose | A read contact email |
| 14 | Bangla and English | COMPLETE | Every page, message and email | A fluent reader's approval |
| 15 | Email verification, password reset | COMPLETE | Tested with a local mail server | SMTP account |
| 16 | Account deletion, data export | COMPLETE | Includes the new data | |
| 17 | Analytics and audit logs | COMPLETE | | |
| 18 | **Payment** | **BLOCKED** for real money | The SSLCOMMERZ code is written and tested with a local stand-in. DEMO mode works for the presentation | Sandbox store, then an approved merchant account |
| 19 | **Ambulance search** | **BLOCKED** for real use | The search and its admin pages work. **The list is empty**, because no provider could be verified | Checked providers (Step 17 of the deployment guide) |
| 20 | **Video consultation** | **BLOCKED** | Nothing, and no placeholder page | See below |
| 21 | Medicine reminders | DEFERRED | | |
| 22 | Verified reviews | DEFERRED | | |
| 23 | Pharmacy directory | DEFERRED | | |
| 24 | Health monitoring dashboard | DEFERRED | | |
| 25 | Diagnostic center and lab booking | DEFERRED | | |
| 26 | Family profiles | DEFERRED | | |
| 27 | Insurance and claims | DEFERRED | | |

**17 complete, 0 partial, 3 blocked, 7 deferred.**

**Hackathon demo: ready**, after one full rehearsal on your PC. **Public launch: NO-GO.** See [PRODUCTION_READINESS_REPORT.md](PRODUCTION_READINESS_REPORT.md).

## What video consultation needs before anyone builds it

| Needed | Why |
|---|---|
| A video provider account and its price, or your own video server | Calls cannot run on the current server. Most providers charge by the minute |
| A provider agreement for health data, and the country where calls pass | Patient privacy |
| A lawyer's answer on online consultation in Bangladesh | Rules for doctors, consent and records |
| A decision about recording | Safest is none |
| Verified doctors who want it | |
