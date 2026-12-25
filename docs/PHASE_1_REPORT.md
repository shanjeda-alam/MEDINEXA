# Phase 1 implementation report

**Date:** 25 December 2026. This release contains Phase 1A and Phase 1. See [IMPLEMENTATION_MATRIX.md](IMPLEMENTATION_MATRIX.md) for all 27 modules.

## Status

| Area | Status |
|---|---|
| Phase 1 code | **Implemented and tested** in a local production rehearsal |
| Live Supabase, Groq, email and maps | **Not tested.** Needs your accounts |
| Docker image build | **Not tested.** Docker Hub is not reachable from the test environment |
| Deployed | **No** |

## Test results

| Check | Result |
|---|---|
| Backend tests | **155 of 155 pass** |
| Browser rehearsal, production mode over HTTPS | **58 of 58 pass** |
| Language crawl: 16 pages, 2 languages, desktop and mobile | **64 of 64 clean**: no untranslated text, nothing outside the screen |
| Translation check | 679 texts, no gaps |
| Every API message has Bangla | Pass |
| Frontend lint | 0 errors, 1 old warning |
| Production build | Pass |
| npm audit | 0 vulnerabilities |
| pip-audit | 1 finding, not reachable: Pillow CVE-2026-137940 needs TIFF images, which the app refuses |
| Migrations on a database with old data | Pass, safe to run twice, old user kept |
| Previous release on the migrated database | Pass: registration works, so code can be rolled back |
| Screenshot comparison, 10 pages, 3 sizes | English design kept. Differences are listed below |

Groq and the mail server were **local stand-ins**. The mail stand-in required TLS and a password. The build used local copies of the fonts, because Google Fonts is not reachable from the test environment.

Not measured: whether the live AI model always obeys the language instruction. Check this in Step 10 of the guide.

## What changed

**Google login removed.** Buttons, code, packages, settings and server routes are gone. No account or data was deleted. People who only used Google need a password reset link, so **set up email before launch**.

**বাংলা | English switch**, in the main menu, dashboard, sign-in, account and legal pages. It changes at once, is remembered, and English is the default. AI replies, photo results, emergency advice, errors and emails follow it. Doctor names, qualifications, designations, hospital names and addresses stay exactly as in the source, because guessing them could mislead.

**Accounts.** Email confirmation (a reminder, not a block), password reset, change password, download my data, delete my account.

**AI chat.** Remembers the last 10 messages within 6 hours. "Clear chat" erases the history.

**Serious problem found and fixed: patient details stayed in the browser after sign-out.** On a shared phone, the next person to sign in saw the previous patient's saved area in the profile form. This was also in the earlier release you received, so do not deploy that one. Sign-in, sign-out and account deletion now reload the page fully, and a test covers it.

**Also:** patients no longer see technical setup messages when photo analysis is off.

## Visible design differences

- Language switch in the headers. On phones, Log out shows only its icon to make room
- Google button removed, "Forgot your password?" added
- My Profile is longer: password, data and delete sections
- Doctor, Location and Image pages were always in Bangla. They are now in English when English is selected
- Demo wording for blood donors, from Phase 1A

## Database: `002_phase_1.sql`

Adds `users.email_verified_at` and the table `auth_tokens`, with row-level security on. Removes nothing. Links are stored only as hashes, work once, and expire after 30 minutes (reset) or 48 hours (confirmation).

## New settings

`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SECURITY`

**Removed:** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `EMAIL_RECOVERY_ENABLED`

## Must be done by you before launch

1. Back up the project and database, and rotate the exposed keys.
2. Confirm which Supabase project is live, then run both migrations and `rls_check.sql`.
3. Set up SMTP.
4. Get a server and DNS access.
5. Permission to publish the doctor listings, or remove them.
6. Have a clinician review the emergency wording and a fluent reader review the Bangla.
7. Have a lawyer review the Privacy and Terms pages.

## Known limits

- Login and AI limits are counted in memory: run one API process, and they reset on restart.
- A photo result stays in the language it was created in.
- The date picker follows the phone's own language.
- `/dashboard/industrial-defect` is still the web address of the medical photo page.
