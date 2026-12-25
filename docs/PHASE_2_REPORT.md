# Phase 2 implementation report

**Date:** 25 December 2026. Covers roles, Admin Panel, audit log and analytics. Phase 1 is in [PHASE_1_REPORT.md](PHASE_1_REPORT.md).

## Status

| Area | Status |
|---|---|
| Phase 2 code | **Implemented and tested** in a local production rehearsal |
| Live Supabase, Groq, email and maps | **Not tested.** Needs your accounts |
| Docker image build | **Not tested.** Docker Hub is not reachable from the test environment |
| Deployed | **No** |

**Backup:** the previous release is `medinexa-patient-app-v1.0.zip`, unchanged.

## Test results

| Check | Result |
|---|---|
| Backend tests | **180 of 180 pass** (25 new) |
| Patient App browser checks, unchanged from Phase 1 | **58 of 58 pass** |
| Admin Panel browser checks | **23 of 23 pass** |
| Language crawl: 20 pages, 2 languages, desktop and mobile | **80 of 80 clean** |
| Translation check | 771 texts, no gaps |
| Lint, build, npm audit | 0 errors and 1 old warning, pass, 0 vulnerabilities |
| pip-audit | Same single finding as before (Pillow), not reachable |
| Migration on old data, run twice | Pass. The old user is kept as a patient |
| Row-level security | On for all 11 tables |
| v1.0 code on the new database | Pass: registration works, so code can be rolled back |

Groq and the mail server were local stand-ins.

## What was built

**Roles.** Every account is a patient, doctor or admin. The role is read from the database on every request, so removing it works at once. No form can set it. The doctor role exists but nobody can receive it until verification is built.

**Admin Panel**, in both languages, on phone and desktop:

| Page | What it does |
|---|---|
| Overview | Totals, and 30 days of new accounts and AI questions |
| Accounts | Search, suspend with a reason, reactivate, sign out everywhere, make or remove an admin |
| Doctor Listings | Take down one listing, or hide them all. Hidden doctors also disappear from AI answers and nearby care |
| Audit Log | Who did what and when, with filters |

**Safeguards**
- No admin page or address returns a patient's chats, photos, health profile or blood requests. A test checks this.
- Emails are masked in lists. Opening an account shows the full email and is logged.
- Making or removing an admin needs your password again.
- Admins cannot suspend, demote or delete themselves, so there is always one left.
- Admin sessions end after 8 hours.
- The database refuses to edit or delete audit entries. Entries hold account numbers only, not names, emails or reasons.
- The first admin is created on the server. There is no default admin and no default password.

The Privacy page now says what admins can see and what the log keeps, in both languages.

## Database: `003_phase_2.sql`

Adds `users.role`, `users.suspended_at`, `users.suspended_reason`, and the tables `audit_logs`, `hidden_listings` and `site_settings`. Removes nothing. Makes nobody an admin.

**No new environment settings.**

## Known limits

- **Admins sign in with a password only.** Two-step login is recommended before the team grows.
- Someone who controls the Supabase account can still switch off the audit log's protection. Protect that account with two-step login.
- Only accounts and doctor listings can be managed so far. Each later module adds its own admin page.
- When all listings are hidden, the public home page still describes doctor search. Patients see hospitals with "Doctors listed: 0".

## Next: Phase 3

Doctor registration with a BMDC number and documents, manual review by an admin, then the Doctor Dashboard. Verification comes first, because a dashboard must never open for someone unverified.
