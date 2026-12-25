# Production readiness report

**Updated:** 26 December 2026, for the Hackathon MVP (Phase 7). The audit itself covered Phases 1 to 3.

## What is implemented, and what is proven

| Part | Implemented | Tested on local copies | Live-tested |
|---|---|---|---|
| Phase 1: Patient App, Bangla and English | Yes | Yes | **No** |
| Phase 2: roles, Admin Panel, audit log | Yes | Yes | **No** |
| Phase 3: doctor registration and verification | Yes, closed by default | Yes | **No** |
| Phase 4: appointments | Yes, closed by default | Yes | **No** |
| Phase 5: blood donors | Yes, closed by default | Yes | **No** |
| Phase 6: medical records, lab explanations, prescriptions | Yes, closed by default | Yes | **No** |
| Phase 7: SOS, image analysis, notifications, help | Yes | Yes | **No** |
| Phase 7: payment | Yes, off by default | With a **stand-in** for SSLCOMMERZ | **No. BLOCKED** until a merchant account exists |
| Phase 7: ambulance search | Yes, with an empty list | Yes | **No. BLOCKED** until providers are checked |
| Video consultation | No | | **BLOCKED** |

Nothing has been deployed. No migration has been run on a live database.

## Recommendation

| Question | Answer |
|---|---|
| Show it at the hackathon, from your PC with a demo database? | **GO, after one full rehearsal.** See [HACKATHON_DEMO_GUIDE.md](HACKATHON_DEMO_GUIDE.md) |
| Open the site to the public today? | **NO-GO** |
| Set it up on your server and test it privately? | **GO, after Step 0** of the deployment guide: the live Supabase project is still UNVERIFIED |
| Open doctor registration, appointments, the blood donor service, health records or online payment? | **NO-GO**. Each stays closed until you switch it on, and has its own list in the deployment guide (Steps 12 to 16) |

**The code is no longer the reason to wait.** The NO-GO is because the steps below need your accounts or decisions, and could not be tested here.

It becomes **GO for the public** when all of these are done:

1. **The owner has confirmed which Supabase project holds the real users.** It is UNVERIFIED now. No live migration before that.
2. That database is backed up, the backup is restored once as a test, and the files for its version have run. The release has eight files. `version_check.sql` says `PHASE 7`, and `rls_check.sql` shows **29 rows, all `OK`**.
3. The exposed database password, Groq key, Google Maps key and `JWT_SECRET` are replaced.
4. SMTP works, and the preflight says `READY` on the real server.
5. The first admin has registered, confirmed the email and been promoted. Only after that are new sign-ups switched off in Supabase Authentication.
6. Every box in Step 10 is ticked on the live address, using a real phone.
7. Doctor listings are hidden unless you have written permission to publish them.
8. A doctor has reviewed the AI wording, the emergency wording and the first aid steps on the SOS page. A lawyer has reviewed the Privacy and Terms pages. A fluent reader has checked the Bangla.

Before medical records, lab explanations or prescriptions open, a lawyer and a clinician must approve them, and `RECORDS_ENCRYPTION_KEY` must be saved in a safe place. **No legal or medical approval exists today.**

Before the blood donor service opens, a lawyer, a blood transfusion doctor and a person who reads reports every day are needed too.

## Problems found and fixed in the audit

The first four could have taken the site down or exposed data. Earlier test rounds missed them because they tested one user at a time.

| # | Severity | Problem | Before | After |
|---|---|---|---|---|
| 1 | Critical | One account could crash the server with 20 tiny photos sent together | 9.8 GB of memory | 0.55 GB |
| 2 | Critical | About 150 page loads at the same moment froze the site | 62 of 450 answered | 450 of 450 |
| 3 | Critical | 15 people waiting for the AI blocked everyone else | Up to 21 seconds for a simple page | Instant |
| 4 | Critical | Starting the new version before its database file created doctor tables that browsers could read. The file then reported success but left safety rules missing | Reproduced | The app refuses to start, and a repair file is included |
| 5 | High | After restoring a backup, browsers got their table permissions back, and the check still said `OK` | Every table | The check reports it, and the guide explains the fix |
| 6 | Medium | Hidden characters or huge numbers caused server errors | 95 places | 0 |
| 7 | Medium | A rejected form sent the typed password back in the error message | Yes | Never |
| 8 | Medium | When the database was unreachable, people saw a wrong "check your internet" message | Yes | "The service is busy" |
| 9 | Medium | Hospital website links came unchecked from a map that anyone can edit | Any link | Ordinary web links only |
| 10 | Low | AI replies could load pictures from other websites | Yes | No |
| 11 | Medium | The website offered doctor search even when listings were hidden | Yes | It says the list is not open |
| 12 | Low | Sign-up offered doctor registration when it was closed | Yes | Shown only when open |
| 13 | Low | "Download my data" left out doctors' notifications | Missing | Included |
| 14 | Low | The Privacy page did not say how long a verified doctor's certificates are kept | Missing | Added in both languages |

## Corrections to the deployment guide

- **Restoring a backup** had no commands, and did not say that a restore opens the tables to browsers again. Now rehearsed and written out.
- **Updating** unpacked over the old folder, so deleted files could stay in the site. It now uses a new folder.
- It did not say that the first admin **cannot be made without email**.
- It did not say that leaving out `COMPOSE_FILE` starts an unsafe development mode.
- The demo account could still be opened through a password-reset email. The guide now suspends it.
- A second backup would have overwritten the first.
- The firewall opened a port that nothing uses.
- Added: the strict order of database files and app start, SSH keys, two-step login, base image updates, and the repair steps for problem 4.

## Test results of this release

All results, including what failed first and what was not run, are in [TEST_REPORT.md](TEST_REPORT.md). In short: 779 backend tests passed, 324 page views showed no problem, and 10,575 hostile requests caused no server error.

## What was verified

| Area | Result |
|---|---|
| Sign-in | Email and password only. No Google sign-in code remains. Password change, reset, sign-out everywhere and lockout work |
| Admin | Only admins get in. No route returns a patient's chats, photos or health profile. Admins see appointments and blood requests without names, phone numbers or contact details. A complaint shows what the person wrote in it, and the note on the request |
| Doctors | An applicant has no doctor access. Ending verification or suspending works on the next request |
| Documents | Encrypted, rebuilt as clean images, and bound to their owner. Only admins can open them, and each view is logged |
| Medical records | Encrypted in the database, opened only by the patient and a doctor the patient chose, checked at every page. Guessing an address gives nothing. No admin page can open one |
| Prescriptions | Only verified doctors with a visit. The database itself refuses to change an issued one |
| Migrations 001 to 008 | Run from each earlier version, and twice on the oldest database. Old accounts are kept |
| Access rules | On for all 29 tables, with no browser access |
| Rollback | The API of v1.0, Phase 2, the audited Phase 3, Phase 4, Phase 5 and Phase 6 starts and works on the Phase 7 database |
| Backup and restore | Rehearsed on PostgreSQL 16, with encrypted health data in it. Every row identical, and files open with the right key only |
| Payments | Only our own question to the gateway can make a visit paid. Repeated or forged messages change nothing. The database refuses a real payment without the gateway's number |
| Ambulances | Patients see only what an admin checked in the last 180 days. The release holds no provider |
| Settings | Every setting the app needs is in the example file and passed on by Docker Compose. Both Compose files and the Caddy file are valid |
| Unfinished services | Not advertised. While closed, booking says that it is not open, the blood bank says demo, and the health pages say that they are not open |

## Not tested, because it needs something from outside

| Item | What is needed |
|---|---|
| Live Supabase database | **The project is UNVERIFIED.** Two references were seen, `aiqv…` in the settings file and `aqjy…` in the connected account. The owner must confirm which one holds the real users (Step 0) |
| Real AI answers | A key. Local stand-ins were used here |
| `api.xingchiapi.com` | A key, and the provider's permission. **Not suitable for real patients:** no known owner, terms or privacy policy |
| SSLCOMMERZ, even its test system | A sandbox account, then an approved merchant account |
| Real ambulance providers | Someone who phones and checks each one |
| Real email delivery | An SMTP account and DNS records |
| Hospital map search | Internet access from the server. OpenStreetMap was not reachable here |
| Building the Docker images | Docker Hub was not reachable. Step 9 of the guide is the first real test |
| HTTPS certificates | The domain pointing at the server |
| BMDC checks | A person. The app never checks a number automatically |
| Medical, legal and Bangla review | Qualified people |
| Lab explanations, prescriptions | Real AI answers with made-up reports, a clinician's review, and a lawyer's answer on electronic prescriptions |
| Virus scanner | Optional. A real ClamAV was tested here, but none is included |
| Blood donor service | Legal review, a blood transfusion doctor, and a person who reads reports every day |
| Checked phone numbers | An SMS provider. Not built |

The audit and the tests were done by the same assistant that wrote the code. An independent security test is worthwhile before many patients use the site.

## Known limits

- Admins and doctors sign in with a password only. Two-step login is recommended next.
- Run one API container. The rate limits and daily clean-up assume that.
- Sign-up tells a person when an email is already registered.
- SOS shows numbers and the location. It does not alert anyone by itself.
- Never use `PAYMENT_MODE=demo` or the DEMO ambulances on the real site.
- The two document keys cannot be changed without losing the stored documents.
- Medical records are stored in the database. Watch its size and the size of its backups.
- The release contains the imported doctor listings, some with chamber phone numbers. The website does not show the numbers. Do not publish the ZIP or the code.

## Changed files

See [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) and the reports of each phase.
