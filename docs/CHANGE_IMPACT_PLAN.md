# Medinexa AI: Change Impact Plan

**Stage:** Phase 1A approved on 25 December 2026, with conditions. **Implementation has not started:** it waits for the owner's backup and credential rotation (1A.6).
IDs such as C2 and H1 refer to `PROJECT_AUDIT.md`.

**Rules for every change**
- Existing patient pages keep their layout, colours, wording and URLs unless listed under "Needs your decision".
- Existing API routes and response fields stay. New fields are added, never renamed.
- Database changes only add. Nothing is dropped or reset.
- Each phase can be undone on its own.

---

# Phase 1A: urgent fixes (recommended first approval)

Small corrections to existing code. No new pages, paid services or frameworks.

## 1A.1 Before any code: your actions

| Step | Where |
|---|---|
| Back up the whole project folder | Your computer |
| Rotate the Maps key, Groq key, database password and `JWT_SECRET` (C1) | Provider dashboards, then your `.env` files |
| Check Security Advisor for "RLS disabled" (C2) | Supabase dashboard |

## 1A.2 Code changes

| Fix | File and line | Change |
|---|---|---|
| C1 | `.env.example:37-39`, `backend/.env.example` | Replace real values with empty placeholders |
| C2 | `backend/database/schema.sql`; **new** `backend/database/migrations/001_enable_rls.sql` | Enable RLS on all 7 tables with no public policies |
| C3 | `backend/app/security.py:135-150` | Replace email matching with verified linking. See 1A.7 |
| C4a | `backend/app/main.py:324-341`, `ai_service.py:323-391` | Check for emergencies first. If the AI fails, still return emergency guidance with `emergency_notice: true` |
| C4b | `backend/app/ai_service.py:15-36, 133-135` | Add missing English, Bangla and Banglish phrases; normalise apostrophes and spelling; separate wording for self-harm |
| C4c | `backend/app/ai_service.py:167-277` | Show donors or doctors only when the user is asking to *find* one |
| H1 | `frontend/src/lib/supabase.js:26` | `detectSessionInUrl: true` becomes `false` |
| H2 | **new** `backend/app/rate_limit.py`; login, register, chat and image routes in `main.py` | Limits per account and per address |
| H3 | `frontend/src/app/api/hospitals/route.js` | Require a valid session before calling Google |
| H4 | `backend/app/main.py:373-379` | Fetch the newest 100, return them in the same order as now |
| H7 | `docker-compose.yml`, `frontend/Dockerfile`, both READMEs, `docs/SUPABASE_SETUP.md` | Pass Supabase settings; remove MySQL instructions |
| H7 | `backend/app/main.py:785-810` | Industrial routes return a clear "unavailable" instead of an error |
| H8 | `backend/app/config.py:28` | Refuse to start without `JWT_SECRET` |
| M1 | `backend/app/schemas.py:8-20` | Clear message for passwords over 72 bytes |
| M6 | `frontend/src/app/dashboard/location/page.js:355` | Match specialty by category, not exact text |
| M10 | `backend/app/schemas.py:44-59` | Reject future birth dates |
| M12 | `backend/app/main.py:146-155`, `next.config.mjs` | Hide database errors; add security headers |
| Tests | `backend/tests/` | Repair the outdated test; add one for each fix above |

## 1A.3 Impact

| Area | Impact |
|---|---|
| Database | RLS turned on. Tested locally: the backend keeps working **if** it connects as the table owner, which is normal for Supabase's `postgres` user. The project's `DATABASE_URL` uses the `postgres` role on a direct connection, so this should hold. Confirm live with `rls_check.sql` |
| API | No contract changes. Repeated requests can now receive status 429 |
| UI | No layout changes. Google sign-in works, chat history shows recent messages, the emergency banner appears when it should |
| Cost | None. Lowers the risk of surprise AI and Maps bills |
| Privacy | Large improvement |

## 1A.4 Risks and undo

| Risk | Handling |
|---|---|
| RLS blocks the backend if it uses another database role | Check the role first. Undo: `ALTER TABLE <name> DISABLE ROW LEVEL SECURITY;` |
| Emergency phrases over-trigger, for example "stroke my cat" | Accept some false alarms; the normal answer still follows |
| Limits affect users sharing one connection | Limit by account first, by address only for login |
| Limits are kept in memory and reset on restart | Fine for one server; revisit in Phase 9 |

**Tests:** every "Tested" item in the audit is re-run and must flip to a pass, plus a screenshot comparison of all 10 pages at 3 sizes.

## 1A.5 Decisions recorded

| # | Topic | Decision |
|---|---|---|
| 1 | Google account linking (C3) | Never merge on matching email alone. Require verified ownership and a secure recovery process. Design in 1A.7. **This replaces the earlier recommendation** |
| 2 | "Saved to MySQL" (M11) | Change to "Saved." |
| 3 | Doctor phone and schedule (M5) | Do not expose until permission and accuracy are confirmed. The location page stays as it is. **Open question A** |
| 4 | Location filters on phones (M18) | Fix on mobile only; desktop unchanged |

**Open question A: details that are already visible.** Phone numbers and schedules are shown today on the doctor directory (`doctors/page.js:588-592`, details window `:770-774`, hospital window `:910`), the doctor list under image results (`DoctorRecommendationsSection.js:247-255`), in chatbot answers (`ai_service.py:248-249`), and in the API. Hiding them follows decision 3 but changes existing patient pages. The two instructions conflict, so the owner must choose.

**Open question B: email delivery.** See 1A.7.

## 1A.6 Conditions before implementation

- [ ] Owner confirms the full project backup
- [ ] Owner confirms rotation of the Maps key, Groq key, database password and `JWT_SECRET`
- [ ] Owner runs `rls_check.sql` (read-only) and shares the result
- [ ] Open questions A and B answered

Also agreed: no destructive database operation, Phase 1A only, and comparison of 10 pages at 3 sizes against the baseline screenshots.

## 1A.7 Google account linking design

An account is identified by its Supabase user ID, not its email.

| Situation | Result |
|---|---|
| Google identity already linked | Sign in |
| Email not used by any account | Create a new account, linked from the start |
| Email already used, not linked | **No sign-in and no data shown.** A "Link your account" step appears |

**Two ways to link**
1. **Password:** the user has just completed Google sign-in and also enters the existing account's password.
2. **Recovery, if they do not know it:** a one-time code is sent to the email. Entering it proves ownership, links the account, cancels the old password and ends all old sessions. An attacker who registered first loses access.

Safeguards: codes must be recent, attempts are limited, and Google must report the email as verified. The same rule covers the Bearer-token path (`security.py:165-177`), which also matches on email today.

| Impact | Detail |
|---|---|
| Database, additive only | `users.supabase_user_id` (empty allowed, unique) and `users.token_version` (default 0). `token_version` moves here from Phase 1B, because recovery must end old sessions. This also fixes M2 |
| UI | A new state inside the existing `/auth/callback` page. The 10 baseline pages do not change |
| Existing Google users | Must link once, because no Supabase ID was stored before |
| Service | Recovery needs email. Supabase's built-in sender only delivers to project team members, so real patients need an SMTP provider ([Supabase docs](https://supabase.com/docs/guides/auth/auth-smtp)) |
| Without email | Password linking still works. Recovery shows "temporarily unavailable" and never falls back to merging |
| Undo | Restore the old code. The two extra columns can stay unused |

---

# Phase 1B: foundation

Needed before any admin or doctor feature.

| Item | Files | Database |
|---|---|---|
| Migrations with Alembic | **new** `backend/alembic/`; move startup changes out of `main.py:73-110` | Baseline of current tables |
| Roles, enforced by the backend | **new** `backend/app/permissions.py`; `models.py`, `security.py` | `users.role` (default `patient`), `users.is_active` |
| Audit log | **new** `backend/app/audit.py` | `admin_audit_logs`, append-only |
| One source of truth (M8, M9) | `data_service.py` reads the database; JSON becomes import-only | Add verification status, `verified_by`, `verified_at`, `archived_at` |
| Honest dates (H6) | `data_service.py:483`, `hospital_importer.py`, `hospital_service.py:365` | Separate "imported" from "verified" |
| Split `main.py` as routes are added | **new** `backend/app/routers/` | None |

**UI:** none for patients, except that unverified records may show no "last verified" date.
**API:** `/api/doctors/{id}` IDs will change once, to stable database IDs. No page uses that route today.
**Main risk:** the directory switch. Keep the JSON reader behind a setting until database results match it exactly.
**Undo:** each migration has a tested downgrade.

**Decision:** who becomes the first admin. Recommended: a one-time command on the server, never a web form.

---

# Later phases

## Phase 2: Admin MVP

| Aspect | Detail |
|---|---|
| Files | **new** `frontend/src/app/admin/**`, `components/admin/**`, `backend/app/routers/admin_*.py` |
| Database | Uses Phase 1B, plus moderation fields on `blood_requests` |
| API | New `/api/admin/*` routes, admin role only |
| Patient UI | None |
| Cost | None |
| Privacy | Admins see account and directory data. **No chats, images or medical notes** |
| Tests | Patients and doctors get 403 on every admin route; every change is logged |
| Undo | Remove the new routes and pages; patient app unaffected |

## Phase 3: Doctor accounts

| Aspect | Detail |
|---|---|
| Files | **new** `frontend/src/app/doctor/**`, `backend/app/routers/doctor.py` |
| Database | `doctor_profiles`, `doctor_verification_records`, `doctor_availability` |
| External | BMDC registration checked by a person; no automatic source is assumed |
| Cost | Private storage for credential documents, within your Supabase plan |
| Privacy | Credential documents private, opened through short-lived links |
| Tests | Unverified doctors cannot appear as verified or take bookings |

## Phase 4: Appointments

| Aspect | Detail |
|---|---|
| Files | **new** `backend/app/routers/appointments.py`, `frontend/src/app/dashboard/appointments/**` |
| Database | `appointments`, `appointment_status_history`, with a constraint that prevents double booking |
| Patient UI | One new sidebar link and a "Book" button, **both need approval** |
| Time | Stored in UTC, shown in Asia/Dhaka, am/pm |
| Tests | 50 simultaneous attempts at one slot give exactly 1 booking |
| Main risk | Only doctors who joined in Phase 3 can be booked. The 38 imported doctors have not agreed to it |

## Phase 5: Real blood donors

| Aspect | Detail |
|---|---|
| Database | `donor_profiles`, `donor_consents`; wider `blood_requests` status list; replaces the fixed 3-value rule |
| Patient UI | "Become a donor" form; **needs approval** |
| Privacy | Phone and exact address never public; contact only after the donor accepts |
| Tests | No API response contains a phone number without recorded consent |
| Note | Demo donors are hidden once real donors exist, never mixed |

## Phase 6: Medical records and prescriptions

| Aspect | Detail |
|---|---|
| Database | `patient_documents`, `document_access_grants`, `consent_records`, `prescriptions`, `prescription_versions` |
| External | Private storage; malware scanning to be chosen |
| Privacy | **Highest risk in the project.** Legal and clinical review first |
| Tests | Revoking access works immediately; final prescriptions cannot be edited, only amended |

## Phase 7: AI and discovery

| Aspect | Detail |
|---|---|
| Files | `ai_service.py`, `hospital_service.py`, `app/api/hospitals/route.js`, location page |
| AI | Conversation memory; consent notice and removal of photo location data (H5); second vision model; report explainer |
| Maps | Google first, OpenStreetMap as fallback, as you want. The Google code already exists and needs connecting |
| Cost | **Google billing account.** Leaving out phone and website uses a cheaper tier. Set a daily quota |
| Fixes | M4, M7 |

H5 should not wait for this phase if you host publicly first. See the roadmap.

## Phase 8: Optional

| Module | Cost | View |
|---|---|---|
| Medicine reminders | Email or SMS provider | Reasonable after Phase 4 |
| Bangla / English switch | None | Useful, but touches every page's text |
| Reviews | None | Only after real appointments exist |
| Video | Per-minute provider | Defer |
| Pharmacy directory | None | Defer; no reliable data source found |
| Payments | Gateway fees | Defer; needs a registered business |

## Phase 9: Production hardening

`Dockerfile`s, CI pipeline, monitoring, backup and restore test, load and accessibility tests, deployment guide. Monitoring may have a cost, depending on the provider.
