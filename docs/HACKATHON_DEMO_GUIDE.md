# Hackathon demo guide

Everything runs on your own PC with an **empty demo database**. Never use the live Supabase project, real patients or real doctors. No email or payment account is needed.

**You need:** Docker Desktop, Python 3, the extracted ZIP, internet for the map. An AI key is needed only for AI answers.

**How far this was tested:** the whole preparation and every page were run in Chrome on `localhost`, without Docker. The Docker build itself could not be tested. **Do one full rehearsal at least a day before.**

## 1. Prepare the PC

Follow part A of [LOCAL_RUN_GUIDE.md](LOCAL_RUN_GUIDE.md). It makes the settings with `PAYMENT_MODE=demo` and an empty demo database. Then:

```powershell
docker compose exec backend python check_ai.py --all
```

**If the AI check fails, decide now:** use another key, or show only the parts that need no AI. Open `http://localhost:3000`.

`preflight.py` checks a production server, so it says `NOT READY` here. That is expected.

## 2. Prepare the accounts

Use names that start with **DEMO**, so nobody takes them for real people.

1. Register three accounts: `demo.admin@example.com`, `demo.doctor@example.com`, `demo.patient@example.com`.
2. There is no email in this setup, so confirm them in the **demo** database, then make the admin:

```powershell
docker compose exec db psql -U postgres -c "UPDATE users SET email_verified_at = now() WHERE email LIKE 'demo.%@example.com'"
docker compose exec backend python manage_admin.py grant demo.admin@example.com
```

3. **Doctor:** Join as a doctor. Name `DEMO Doctor`, BMDC number `9999999`, which only stands in for a number, and three blank pictures as documents.
4. **Admin:** sign in again, then
   - Doctor Verification: approve the demo doctor. This is a demo approval only
   - Appointments: Open booking
   - Payments: Open the service
   - Ambulances: Show DEMO examples
   - Health Records: Open the service, for records and prescriptions
5. **Doctor:** sign in again. Schedule: set hours for today and the next days, set a fee such as 500, and switch on taking requests.
6. **Only to show a prescription:** the visit must have begun. Book one with the patient, accept it as the doctor, then move it in the **demo** database:

```powershell
docker compose exec db psql -U postgres -c "UPDATE appointments SET starts_at = now() - interval '10 minutes', ends_at = now() + interval '10 minutes' WHERE id = (SELECT max(id) FROM appointments)"
```

Do this **before** the talk. Book a second visit for the payment, after the first one has ended.

Use three browser profiles, so that nobody signs in and out on stage. Take screenshots of every step as a fallback.

## 3. The demo, about 7 minutes

| Time | Show | Say |
|---|---|---|
| 0:00 | Home page, press **বাংলা** | Everything works in Bangla and English |
| 0:40 | **Emergency SOS**, without signing in. Show my location, open "Heavy bleeding" | 999 always comes first. It works without an account or AI. The location stays on this screen |
| 1:30 | **Ambulance** | We list only services that a person checked, with the date. These examples are marked DEMO and have no number, because we have no checked data yet |
| 2:10 | Chatbot: "severe chest pain", then an ordinary question | Danger signs are caught by ordinary code, before any AI |
| 3:00 | Patient: book the DEMO doctor. Doctor: accept | Only verified doctors appear. No double bookings |
| 4:10 | Patient: **Try a DEMO payment**, simulate success | It is a simulation and says so. In real mode, only the gateway's answer to our server can mark a visit as paid |
| 5:00 | Notifications, then the doctor's view | Both sides know at once |
| 5:30 | Medical records: share a made-up document, open it as the doctor, stop sharing | The patient decides, and it stops at once. The file is encrypted |
| 6:20 | Admin Panel: Payments, Ambulances, Audit Log | Admins run the service without seeing health data |

If a question comes about a live payment or a real ambulance: say plainly that both wait for a merchant account and checked numbers.

## 4. Do not say

- That it diagnoses, prescribes with AI, or replaces a doctor
- That a payment was real, or that an ambulance is coming
- That it has legal or medical approval, or that it is live
- That the demo doctor is a real doctor

## 5. If something fails on stage

| Problem | Do this |
|---|---|
| AI is slow or has no key | Show the chest pain message. It needs no AI |
| No internet | The map stays empty. Everything else except AI works |
| Location does not appear | Browsers allow it on `localhost` or `https` only. Choose the district by hand |
| "Payment is not open" | Admin Panel > Payments > Open the service, and `PAYMENT_MODE=demo` in `.env` |
| A page shows an error | `docker compose logs --tail=50 backend`, or go to the screenshots |

A phone cannot use `http://YOUR-PC` for location or sign-in. Use the phone view of the browser (F12).

## 6. Afterwards

`docker compose down -v`. This also deletes the demo database. **Never copy this database or its `.env` to the real site.**
