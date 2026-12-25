# Medinexa AI: Project Audit

**Stage:** Gate 1, audit only. No application code was changed.
**Date:** 25 December 2026
**Source:** `medinexa.zip`, folder `medinexa-ai.tech/`

## How to read this

Each finding says how it was established:

- **Tested**: reproduced by running the project.
- **Read**: seen in the code, not executed.
- **Not checkable here**: needs your accounts, keys or network.

Tests ran on a separate copy with every `.env` file removed, against a throwaway PostgreSQL 16 database. Your live Supabase, Groq and Google accounts were never contacted. Checksums of all 120 source files matched before and after.

---

## 1. Summary

The patient app is real and mostly works: registration, email login, profile, doctor and hospital directory, blood requests and chat history all run end to end, and one patient cannot read another's records.

It is **not ready to host**. Four problems should be fixed first:

| ID | Problem | Evidence |
|---|---|---|
| C1 | Live-looking credentials are in `.env.example`, a file meant to be shared | Read |
| C2 | The database schema leaves every table, including password hashes and chats, without row-level security | Tested on a local database |
| C3 | Someone can pre-register a victim's email and later share their Google account's data | Tested |
| C4 | The chatbot fails in emergencies and misroutes health questions | Tested |

Admin panel, doctor accounts, roles, appointments, real donors, medical records, prescriptions and notifications **do not exist** in any form.

---

## 2. Verified stack

| Layer | Actual | Compared with your prompt |
|---|---|---|
| Frontend | Next.js 16.5.3, React 19.3.1, Tailwind 4.3.3, DaisyUI 5.8.3, JavaScript (no TypeScript) | Matches |
| Backend | FastAPI, SQLAlchemy 2, Python 3.13 image, 4,102 lines | Matches |
| Database | PostgreSQL / Supabase **only** | **Differs from README.** See H7 |
| Auth | bcrypt + JWT in an HttpOnly cookie; Google through Supabase | Google sign-in is broken (H1) |
| AI chat | Groq, `openai/gpt-oss-20b` | Matches. No streaming, no conversation memory |
| AI image | Groq, `qwen/qwen3.8-27b`, answers in Bangla | Matches |
| Maps | Leaflet, OpenStreetMap, Overpass, Nominatim | **Google Places code exists but no page calls it** (H3) |
| ML demo | U-Net for KolektorSDD2 industrial defects | No trained checkpoint, no UI, never used for medical images |

**Git:** only `frontend/` is a repository, on `main`, with a single "Initial commit from Create Next App". Nearly all your work is uncommitted there, and `backend/` has no history at all. **Make a backup or first commit before any edits.** Remove the secrets in C1 before committing.

## 3. Repository map

```text
medinexa-ai.tech/
├── docker-compose.yml        backend :8000 and frontend :3000
├── backend/
│   ├── app/
│   │   ├── main.py             all routes, startup migrations, upload validation
│   │   ├── security.py         passwords, JWT, Supabase tokens, origin check
│   │   ├── ai_service.py       chat, keyword routing, emergency detection, vision
│   │   ├── data_service.py     loads and searches the JSON files
│   │   ├── hospital_service.py nearby search and geocoding
│   │   ├── hospital_importer.py JSON to database import
│   │   ├── models.py, schemas.py, config.py, database.py
│   ├── Data/                   doctors (1).json, hospitals.json, bloodBank.json
│   ├── database/schema.sql
│   ├── tests/                  4 tests
│   └── seed_demo_user.py
├── frontend/src/
│   ├── app/                    pages, plus api/hospitals/route.js
│   ├── components/             landing sections and dashboard/
│   └── lib/                    api.js, supabase.js
├── ml/industrial_defect/       U-Net training and inference
└── docs/SUPABASE_SETUP.md
```

---

## 4. Feature inventory

| Feature | Status | Notes |
|---|---|---|
| Landing page | Working | Claims "verified healthcare specialists"; nothing verifies them |
| Register, email login, logout | Working | Exceptions: M1, M2, M3 |
| Google sign-in | **Broken** | H1 |
| Password reset, email verification | Not found | |
| Patient dashboard, profile | Working | Accepts a birth date in 2090 |
| AI chatbot | **Partial** | C4, H4, M4. Live Groq replies not tested |
| Chat image and image-analysis page | Partial | Upload checks tested and good; the live model was not tested |
| Doctor directory | Working, limited | 38 doctors, 5 specialties, Dhaka only |
| Hospital directory | Working, limited | 11 government hospitals, no phone numbers |
| Nearby hospitals and map | Partial | Fallback list tested; live OpenStreetMap not reachable from the test environment |
| Location page doctor list | **Partial** | M5, M6, M7 |
| Google Maps discovery | **Not connected** | H3 |
| Blood donor search | **Demo only** | All 512 records are synthetic, and correctly labelled |
| Blood requests | Partial | Saved as "Pending"; nobody can ever act on them |
| Industrial-defect demo | Not runnable | No checkpoint; fails inside Docker (H7) |
| Roles, admin, doctor accounts | Not found | No role column on `users` |
| Appointments, records, prescriptions, reminders, notifications, reviews, support, audit log, analytics, video | Not found | |
| Bangla / English switch | Not found | Pages mix both languages; `<html lang="en">` is fixed |

---

## 5. End-to-end flows

| Feature | Page | API | Data source |
|---|---|---|---|
| Register / login | `/register`, `/login` | `POST /api/auth/register`, `/login` | `users`, `patient_profiles` |
| Google sign-in | `/auth/callback` | `POST /api/auth/supabase-session` | Supabase Auth, then `users` |
| Session | `DashboardShell.js` | `GET /api/auth/me` | cookie `medinexa_session` |
| Profile | `/dashboard/profile` | `PUT /api/auth/profile` | `patient_profiles` |
| Chat | `/dashboard/chatbot` | `POST /api/chat`, `GET /api/chat/history` | keyword router, else Groq; `chat_history` |
| Chat image | same | `POST /api/chat/image` | Groq vision; the text result is saved, the image is not |
| Image analysis | `/dashboard/industrial-defect` | `POST /api/image-analysis` | Groq vision; nothing saved |
| Directory | `/dashboard/doctors` | `GET /api/dhaka-directory`, `/api/hospitals/{id}` | JSON files |
| Nearby care | `/dashboard/location` | `POST /api/hospitals/nearby`, `GET /geocode` | 10-minute cache, Overpass (3 mirrors), database, JSON |
| Blood bank | `/dashboard/blood-bank` | `GET /api/blood-bank`, `/api/blood-requests` | JSON; `blood_requests` |

The medical image page lives at the URL `/dashboard/industrial-defect`. This is only a leftover name: that page calls the Groq medical-image route and never the industrial model.

---

## 6. Critical findings

### C1. Credentials exposed in a shareable file
`.env.example` line 37 holds a Google Maps key **identical** to the one in your real `.env`. Example files are normally committed and shared. The zip also contains real `.env` files with a Groq key, a database password and JWT secrets. `backend/.env` also has the Maps key pasted on a line with no variable name.

**During this audit, the command that listed variable names also displayed the Maps key in the session's tool output.** It is not repeated in any of these documents.

**Do now, in each provider's dashboard:**
1. Google Maps key: delete and recreate, with API restrictions.
2. Supabase database password: reset.
3. Groq key: revoke and recreate.
4. `JWT_SECRET`: generate a new one. Everyone will be signed out once.

The Supabase *publishable* key is designed to be public and needs no rotation, **provided C2 is fixed**.

### C2. No row-level security on patient data
`backend/database/schema.sql` creates `users`, `patient_profiles`, `chat_history` and `blood_requests` without enabling row-level security (RLS). `docs/SUPABASE_SETUP.md` section 3 treats it as optional. Your browser code ships the Supabase URL and public key.

On a local copy, a role with Supabase's traditional default grants read all password hashes and all chat messages. With RLS on, the same role read **zero rows**, while the table owner (how your backend normally connects) still worked.

Whether your live project is exposed depends on when it was created. Supabase [stopped exposing new tables automatically](https://supabase.com/changelog/45329) for new projects from 30 May 2026, but [existing tables keep their old grants](https://supabase.com/docs/guides/database/hardening-data-api). **Not checkable here.** Open Supabase, then Security Advisor, and look for "RLS disabled".

### C3. Account pre-hijacking
Registration does not verify email, and Google sign-in attaches to any account with the same email (`security.py` lines 135-150).

Tested sequence:
1. An attacker registers `victim@example.com` with their own password.
2. The victim later signs in with Google and lands in **that same account**, under the name the attacker chose.
3. The attacker's password still works, and they saw the blood request the victim created.

### C4. Chatbot safety

**a) No emergency advice when the AI is unavailable.** "Severe chest pain and can't breathe" returned only an API-key configuration error. The guidance text exists but is added only after a successful Groq reply (`ai_service.py` lines 325-365). A timeout or rate limit takes the same path.

**b) Emergencies not recognised.** None of these triggered the emergency flag:

| Message | Flagged? |
|---|---|
| "I want to kill myself", "I want to commit suicide", "আমি আত্মহত্যা করতে চাই" | No |
| "I took too many sleeping pills" | No |
| "can’t breathe" typed with a phone's curly apostrophe | No |
| "face is drooping and his speech is slurred" | No |
| "বুকে ব্যাথা" (common spelling), "amar buke betha korche" | No |

These still reach the AI, which may respond well, but nothing guarantees it.

**c) Health questions answered with directory listings** (`_try_deterministic_route`, lines 167-277):

| Question | Answer given |
|---|---|
| "My blood pressure is 180/120, what should I do?" | List of demo blood donors |
| "I have blood in my stool", "coughing blood" | List of demo blood donors |
| "I have had a fever for 5 days" | List of doctors |
| "Can I take this medicine with food?" | List of doctors |
| "Is swimming safe during pregnancy?" | List of doctors |

---

## 7. High-priority findings

| ID | Finding | Location | Evidence |
|---|---|---|---|
| H1 | **Google sign-in shows an error instead of the dashboard.** The one-time code is exchanged twice: automatically by the library and again by the page. Failed 3 of 3 times against a simulated auth server; setting `detectSessionInUrl: false` in a test copy made it pass 3 of 3 | `lib/supabase.js:26`, `auth/callback/page.js:37` | Tested |
| H2 | **No rate limiting anywhere.** 25 wrong passwords in 6 seconds, no lockout. AI routes can run up cost | all routes | Tested |
| H3 | **Google Places route is unused and unprotected.** No page calls `/api/hospitals`, but anyone, logged out, can. Each call can bill your key | `app/api/hospitals/route.js` | Tested |
| H4 | **Chat history shows the oldest 100 messages.** After 60 exchanges, the newest 10 were missing. "Recent activity" on the dashboard is wrong too | `main.py:373-379` | Tested |
| H5 | **Health photos and symptoms go to Groq without a consent step.** The original file is forwarded, so embedded GPS location goes too | `ai_service.py:517-558` | Read |
| H6 | **"Last verified" dates are not real verification.** Doctors carry one fixed date in code; the importer stamps the import time; map results without a date get today's | `data_service.py:483`, `hospital_importer.py`, `hospital_service.py:365` | Tested |
| H7 | **Docker and README do not match the code.** MySQL is documented, but the backend refuses to start without a PostgreSQL URL. Compose passes no Supabase settings, so Google sign-in is off in Docker. `ml/` is not in the image, so its status route errors | `config.py:46-56`, `docker-compose.yml`, both Dockerfiles | Tested, except a full image build |
| H8 | **Starts with a publicly known JWT secret** if `JWT_SECRET` is missing outside Compose, letting anyone forge a login | `config.py:28` | Tested |

## 8. Medium findings

| ID | Finding | Evidence |
|---|---|---|
| M1 | Password over 72 bytes gives a 500 error; the form allows 128 characters. Bangla characters use 3 bytes each, so about 25 is enough | Tested |
| M2 | Logging out does not cancel the token; a copied cookie still works until it expires (up to 7 days) | Tested |
| M3 | No password reset, account deletion, data export or chat deletion | Read |
| M4 | The chatbot has no memory: each message is sent alone, so "what about for children?" has no context | Read |
| M5 | Location page always shows phone and schedule as "not found", though the data has phones for 33 of 38 doctors and hours for all 38 (`location/page.js:83-90`) | Tested |
| M6 | The specialty link from image results always gives an empty list: it sends "Medicine" but the page needs an exact match (`location/page.js:355`) | Tested |
| M7 | Doctors are linked to nearby hospitals by loose word matching: "Dhaka Eye Care Hospital" showed a Kurmitola General Hospital doctor (`location/page.js:39`) | Tested |
| M8 | Doctor IDs are list positions, so editing the JSON can change who ID 5 is. **Must be fixed before appointments** | Read |
| M9 | Directory pages read JSON while the import fills database tables: two sources of truth | Tested |
| M10 | Unlimited duplicate blood requests; future birth dates accepted | Tested |
| M11 | The app says "saved to MySQL" in 3 places. It is PostgreSQL, and patients should not see this | Tested |
| M12 | No security headers; `/docs` is public; the health check returns raw database errors | Tested, last part Read |
| M13 | No versioned migrations: tables are altered at app startup (`main.py:73-110`) | Read |
| M14 | Image-note text has no length limit | Read |
| M15 | Dialogs do not close with Escape | Tested |
| M16 | No application logging or error monitoring | Read |
| M17 | Branding differs: "Doctor SphareAi" on public pages, "MedinexaAI" in the dashboard | Tested |
| M18 | On a phone (390 px), the four doctor filters on the location page run past the right edge of their card and are cut off | Tested |

### Data source risk
Doctor details, including phone numbers, come from `doctorsindhaka.com`. I found no record of permission to reuse them. Names and credentials were parsed correctly: all 11 doctors listed on more than one page had matching qualifications. The importer safely skips 194 further entries that have no name.

### What is already good
- Patients cannot see each other's chats or blood requests.
- Upload checks reject fake, empty, oversized and SVG files.
- Passwords use bcrypt; the session cookie is HttpOnly.
- Requests from other websites are blocked.
- No SQL injection path found; chat and map text is escaped.
- Donors are clearly labelled as demo, with contact details hidden.
- The AI prompts forbid diagnosis claims, and the image prompt forbids medicine doses.

---

## 9. Database inventory

| Table | Key columns | Written by | Read by |
|---|---|---|---|
| `users` | id, email (unique), password_hash | auth | auth |
| `patient_profiles` | user_id (unique), blood_group, location, date_of_birth | profile | profile |
| `chat_history` | patient_id, sender, message | chat | chat |
| `blood_requests` | patient_id, blood_group, units, status | blood bank | blood bank |
| `hospitals` | external_key (unique), coordinates | importer, nearby search | nearby fallback |
| `doctors` | external_key (unique) | importer | **nothing** |
| `doctor_hospitals` | doctor_id, hospital_id (unique pair) | importer | **nothing** |

**`schema.sql` compared with the ORM, both built for real:**
- `schema.sql` restricts blood group and status values; ORM-created tables do not. Which rules you have depends on how your database was created.
- Status allows only Pending, Accepted, Completed. The donor workflow in your prompt needs a migration.
- Composite indexes for chat and blood requests exist only in `schema.sql`.
- Several defaults exist only in `schema.sql`.

## 10. API inventory

All routes need login except those marked *public*.

| Group | Routes |
|---|---|
| Health | `GET /api/health` *public* |
| Auth | `POST /api/auth/register`, `/login`, `/supabase-session`, `/logout` *public*; `GET /api/auth/me`; `PUT /api/auth/profile` |
| Chat | `POST /api/chat`, `/api/chat/image`; `GET /api/chat/history`, `/capabilities` |
| Directory | `GET /api/dhaka-directory`, `/api/doctors`, `/api/doctors/search`*, `/api/doctors/{id}`*, `/api/hospitals`*, `/api/hospitals/{id}`, `/api/hospitals/{id}/doctors`* |
| Location | `POST /api/hospitals/nearby`; `GET /api/hospitals/geocode` |
| Blood | `GET /api/blood-bank`; `GET`, `POST /api/blood-requests` |
| Image | `GET /api/image-analysis/status`; `POST /api/image-analysis` |
| Industrial | `GET /api/industrial-defect/status`*; `POST /api/industrial-defect/predict`* |
| Next.js | `GET`, `POST /api/hospitals` *public*, * |

\* No page uses this route.

---

## 11. External services and cost

| Service | Used for | Cost position |
|---|---|---|
| Groq `gpt-oss-20b` | Chat | Free tier with limits, then usage-based |
| Groq `qwen3.8-27b` | Images | Listed as a **preview** model that [may be withdrawn at short notice](https://unified.to/blog/how_to_get_a_groq_api_key_and_connect_it_to_your_product). Its predecessor [shut down on 14 September 2026](https://console.groq.com/docs/deprecations). Plan a fallback |
| Supabase | Database, Google sign-in | Check your plan's backup policy |
| Google Places | Not in use | Asking for phone numbers puts a search in the [Enterprise tier](https://developers.google.com/maps/documentation/places/web-service/data-fields), with [1,000 free events a month](https://developers.google.com/maps/billing/pricing). Needs a billing account |
| OpenStreetMap, Overpass, Nominatim | Maps | Free shared services with usage limits; not meant for heavy traffic |

## 12. Legal and clinical review needed

I am not a lawyer; confirm this with local counsel. Bangladesh's [Personal Data Protection Act, 2026 (Act 63 of 2026)](https://bdlaws.minlaw.gov.bd/act-1692.html) covers personal data, and [published summaries](https://mihcm.com/blog/bangladesh-personal-data-protection-hr-payroll) say health data and real-time location count as sensitive. That is relevant to H5, because photos and symptoms are sent to a foreign provider. A qualified clinician should also review the prompts and emergency wording.

---

## 13. Test and build baseline

| Check | Result |
|---|---|
| Frontend install | Pass |
| Frontend lint | Pass, 1 warning (`<img>` in `doctors/page.js:542`) |
| Frontend build | Pass, 13 routes. The test machine could not reach Google Fonts, so the same fonts were supplied locally in the copy |
| Type check | Not applicable, JavaScript project |
| Frontend tests | None exist |
| Backend tests | **3 pass, 1 fails.** The failing test is out of date: it expects the first message to be the user's, but a system message now comes first |
| Backend tests without `DATABASE_URL` | Cannot start |
| `schema.sql` on empty PostgreSQL 16 | Pass |
| Doctor and hospital import | Pass: 38 doctors, 11 hospitals, 38 links |
| Known vulnerabilities (npm, pip) | None reported. Python versions are not pinned, so your installed versions may differ |
| UI baseline | 10 pages at 3 sizes captured. No page scrolls sideways; one layout bug on mobile (M18) |

### Not tested
Live Groq answers, live Supabase and real Google sign-in, live map search, Google Places, GPS permission on a phone, a complete Docker image build, load, and full accessibility.
