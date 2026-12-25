# Test report

26 December 2026. Every number below comes from a real run on the files in the release ZIP, on local test copies: PostgreSQL 16, the production build of the website, HTTPS, and Chrome. All people, doctors, payments and ambulances in the tests were made up. None are in the release.

## 1. Run, final result

| Test | Passed | Failed |
|---|---|---|
| The same, through the **Google Gemini** adapter, with a **local stand-in** in Google's documented format | 88 | 0 |
| Waiting and failing AI, long titles, photo page on a phone | 10 | 0 |
| **Whole project on `http://localhost:3000`, no AI key:** set up from the ZIP with `setup_local.py`, then every area below in Chrome 159 | 86 | 0 |
| The same, AI answers from a **local stand-in** in the Responses format | 88 | 0 |
| The same, the provider refuses the app (`client_not_allowed`) | 86 | 0 |
| Backend tests (16 new for Google Gemini). The full run gave 778 passed and 1 failed. That one was an old test, updated and passed afterwards on its own | 779 | 0 |
| Browser: SOS, ambulances, contacts, demo payment, refund, notifications, large photos, help, every link on the main pages | 45 | 0 |
| Browser: SSLCOMMERZ flow with a **local stand-in** for the gateway | 20 | 0 |
| Browser: records, lab reports, prescriptions | 49 | 0 |
| Browser: blood donors | 38 | 0 |
| Browser: appointments | 38 | 0 |
| Browser: doctor registration to dashboard | 39 | 0 |
| Browser: Admin Panel | 23 | 0 |
| Browser: Patient App, sign-in, chat, photos | 58 | 0 |
| *From the version before Gemini:* Patient App and records again, through the OpenAI-compatible provider code with a local stand-in | 107 | 0 |
| Browser: first-launch state, everything closed | 12 | 0 |
| *From the version before Gemini:* pages opened in 2 languages, desktop and phone, services closed and open | 324 | 0 |
| *From earlier versions:* hostile input to every API route, 10,575 requests in demo mode and 10,575 in sandbox mode | No server errors | 0 |
| Production build | Pass | |
| Lint | 0 errors, 1 old warning | |
| Translations: 1,712 texts | No gaps | |
| npm audit | 0 vulnerabilities | |
| pip-audit | 1 known finding, not reachable | |
| Real secrets in the ZIP or in the website's code | 0 found | |

**Areas in the walk on localhost:** landing page, registration, sign-in and sign-out, permissions, patient, doctor and admin dashboards, booking, demo payment, notifications, AI chat, image analysis, SOS, ambulance, Help Center, medical records, lab explanation, prescriptions, blood donors, and 29 pages in Bangla. On each page it also looked for errors in the browser console, failed requests, missing pictures and sideways scrolling. **None were found**, except the expected answers: 401 for visitors who are not signed in, a wrong password, and AI requests without a key.

**Pressure tests** (run on the previous version; this code did not change)

| Test | Result |
|---|---|
| 25 rounds: 8 payment starts at once, then 8 repeated gateway messages, then 6 refunds at once | Each visit was paid once, told once and refunded once |
| 8 emergency contacts added at once | 3 saved, the limit |
| Records, shares and prescriptions by 20 patients at once | Nothing reached the wrong person, no server errors |
| Blood requests and answers at once | No number shown wrongly |

**Database tests** (the same)

| Test | Result |
|---|---|
| File 008 on the original database, after 001 to 007, and all files twice | Old accounts kept |
| Backup and restore with payments, contacts and encrypted records | Every row identical, files open with the right key only |
| Going back: v1.0, Phase 2, audited Phase 3, Phase 4, Phase 5, Phase 6 on the new database | All start and work |
| Demo setup from the demo guide, on an empty database, without Docker | Works |

## 2. Run and failed first

| What failed | Cause | Now |
|---|---|---|
| The photo page let people choose a photo when no AI key was set | **Error in the app** | It says first that photos are not available |
| Page titles were cut off on phones, and search boxes on the photo page stood outside their card | **Errors in the app** | Fixed |
| Old lab and photo tests, after the Gemini change | They did not know the new rule and the new argument | Tests updated |
| "Server error shown in Bangla", once | The test read an empty box too early | Passed when repeated |
| **The website could not be built** without reaching Google's font server | **Error in the project.** It would also fail in Docker or on a filtered network | Fonts are part of the project |
| `rls_check.sql` stopped with an error on an ordinary PostgreSQL | **Error in the file.** It expected Supabase's roles | Works on both, same answers as before |
| Consent texts and the Privacy page said "Groq" even if another company gets the data | **Untrue text**, once the provider can change | The real receiver is named everywhere |
| Two permission checks in the new walk | The test asked for an address that does not exist | Test corrected |
| AI through the stand-in, first try | The stand-in had a certificate for another name, and the app refused it. That is right | Stand-in corrected |
| "Emails name no time or amount", once | A random link code held the letters that the test looked for | Passed when repeated |
| Two refund requests at once sent the refund twice | **Error in the new payment code** | Fixed, with a test |
| A map crashed the page when it closed during a zoom | **Error in the app**, from an earlier phase | Fixed |
| Map buttons were not in Bangla | **Missing translation** | Fixed |
| One backend test about notifications | The answer has a new field for older notifications | Test updated |
| Four blood donor tests | The run crossed midnight, and the tests had fixed "today" at the start | Passed in the next full run. The app was right |
| One Patient App check asked for the old map address | The address was removed on purpose | Now checks that it is gone |
| One hostile-input error | The test itself had taken the first ID number | Test corrected, 0 errors in the next run |
| "Wrong number refused" once in the browser | The test looked too early | Now waits for the message. Passed again |

## 3. Written, but not tested against the real service

| Service | Tested with | Missing |
|---|---|---|
| **SSLCOMMERZ** | A stand-in built from its public documentation and its official signature rule | A sandbox account. **Do not call it working before that** |
| **Google Gemini, `gemini-4-hydrogen`** | A stand-in in the format of Google's documentation. The real address was **blocked by my test environment** with HTTP 403, before it reached Google | `python check_ai.py --all` on your PC. **Do not call it working before that says `REAL ANSWERS RECEIVED`** |
| **`api.xingchiapi.com`** | A stand-in built from descriptions by other people. The real address was **blocked by my test environment**: `CONNECT tunnel failed, response 403`. | `python check_ai.py --all` on your PC |
| **Groq AI** (chat, photos, lab explanations) | A local stand-in | A key. The quality of real answers is unknown |
| **Email** | A local mail server with TLS | An SMTP account |
| **OpenStreetMap** (map pictures, hospital search) | Error handling only. It was not reachable here | Internet on the server |

## 4. Not run

| Item | Why |
|---|---|
| Live Supabase | **The project is UNVERIFIED**, and you asked for no live changes |
| Docker images | Docker Hub was not reachable. Both Compose files were checked with `docker compose config`, and the database files ran in the same order in a new PostgreSQL 16 |
| Real phones, iPhone Safari, Firefox | Only Chrome was available, also in phone size |
| Real HTTPS certificates | Needs the domain and the server |
| Real 999 or ambulance calls | Must not be tested |
| Screen readers, by a person | Not done |
| Independent security test | The same assistant wrote and tested the code |

## 5. Security checks of the new parts

| Check | Result |
|---|---|
| Patient, doctor or visitor opens an admin address | Refused |
| Patient opens, pays or ends another person's payment | Not found |
| Forged, changed, replayed or unsigned gateway message | Ignored |
| Wrong amount or currency, a transaction number used twice | Never becomes "paid" |
| Browser returns with a genuine-looking message, but nothing was paid | Stays unpaid |
| Setting a real payment to "paid" directly in the database without proof | Refused by the database |
| Demo ambulance with a phone number or a check | Refused by the database |
| Patients see an unchecked, changed or outdated ambulance | Never |
| SQL text in every field | No error, no effect. Pages show typed text as plain text, and no new page inserts raw HTML |
| Browser access to the tables through Supabase's public roles | None, 29 of 29 tables |
| Requests from another website | Refused |
| Store password in logs, errors or the website | Not found |

**pip-audit:** Pillow 13.0.0, CVE-2026-137940. No fixed version exists. The app does not use the affected function.
