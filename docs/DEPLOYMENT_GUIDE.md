# Deployment guide

One Ubuntu server runs everything in Docker: Caddy (HTTPS), the website and the API. The database stays in Supabase.

| Address | Serves |
|---|---|
| `https://medinexa-ai.tech` | Website |
| `https://api.medinexa-ai.tech` | API |

Both must share the same main domain, or the login cookie will not work.

> **Status: the live Supabase project is UNVERIFIED.** Until the owner finishes Step 0, do not change a password, run a database file or start this version against any Supabase project. Nothing in this guide has been run on a live system.

**Do the steps in order. If one fails, stop there.** The order matters most in Step 4: the database files must be run **before** this version is started, on your PC or on the server. Never paste secrets into a chat, a ticket or a screenshot.

---

## Before you start

- [ ] Access to DNS for `medinexa-ai.tech`
- [ ] An Ubuntu 24.04 server: 2 CPU, 4 GB RAM (2 GB works with swap), public IPv4
- [ ] A contact email that you read
- [ ] An email-sending account (SMTP), for example Brevo, Resend or your domain host's mail
- [ ] Owner access to the Supabase project that Step 0 confirms
- [ ] Two-step login switched on for Supabase, the domain, the server host and the email account

## Step 0. Find out which Supabase project is the live one

**Project reference: UNVERIFIED.** Two were seen: one starting `aiqv` in the settings file, and one starting `aqjy` in the connected Supabase account. Neither is assumed to be right. Only the owner can confirm it. These checks only read:

1. In your own `.env`, look at `DATABASE_URL`. The project reference is the part after `postgres.` in the user name, or after `db.` in the address. Do not send the line to anyone.
2. In the Supabase dashboard, open **each** project that you or a partner own. If one is in another person's account, ask them to look. A paused project counts too.
3. In each project's SQL Editor, run this. It shows totals only:

```sql
SELECT count(*) AS users, min(created_at) AS first_sign_up, max(created_at) AS last_sign_up FROM public.users;
```

4. The live project is the one that holds your **real** users: the number and the dates must fit what you know, and an account that you know must be in its `users` table.
5. If the project in `DATABASE_URL` and the project with the real users are not the same, or if both hold real users, **stop and ask for help**. Do not join them by hand.

Write down the result. Everything below means **this** project:

| Confirmed reference | Confirmed by | Date |
|---|---|---|
| UNVERIFIED | | |

## Step 1. Back up and update your PC copy

1. Copy the whole `F:\medinexa-ai.tech` folder to another drive. Include hidden files and `frontend\.git`.
2. Extract `medinexa-release.zip` into a **new, empty folder**, for example `F:\medinexa-phase1`. Do not extract over the old folder: files this version deleted, such as the Google login, would stay behind.
3. Copy your old `.env` files into the same places in the new folder. Delete every line that contains `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `NEXT_PUBLIC_SUPABASE` or `EMAIL_RECOVERY_ENABLED`.

## Step 2. Rotate the exposed secrets

Only after Step 0. A new database password cuts off any site that still uses the old one.

| Secret | Where |
|---|---|
| Database password | Supabase > Database > Settings |
| Groq key | console.groq.com > API Keys. Create new, delete old |
| Google Maps key | Google Cloud > Credentials. **Delete it.** The first release does not use it |
| `JWT_SECRET` | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |

Also set a **monthly spending limit** in the Groq console.

## Step 3. Back up the database

Supabase > **Connect** > **Session pooler** gives your connection string (port **5432**). Add `?sslmode=require` at the end. If the password has symbols, URL-encode them.

With Docker Desktop, in PowerShell. Use the image number that matches your Postgres version (Supabase > Settings > Infrastructure):

```powershell
mkdir F:\medinexa-backups
$env:DBURL = Read-Host "Session pooler URL"
docker run --rm -e DBURL -v F:\medinexa-backups:/b postgres:17 sh -c 'pg_dump "$DBURL" -n public --no-owner --no-privileges -Fc -f /b/before-phase1.dump'
Remove-Item Env:DBURL
```

For later backups, change the file name each time (for example `2027-01-05.dump`), or the old backup is overwritten.

**Check that it restores** into a throwaway local database:

```powershell
docker run -d --name restoretest -e POSTGRES_PASSWORD=x -v F:\medinexa-backups:/b postgres:17
Start-Sleep 10
docker exec restoretest psql -U postgres -c "DROP SCHEMA public"
docker exec restoretest pg_restore -U postgres --no-owner --no-privileges --exit-on-error -d postgres /b/before-phase1.dump
docker exec restoretest psql -U postgres -c "SELECT count(*) FROM users"
docker rm -f restoretest
```

The count must match `SELECT count(*) FROM users` in Supabase. **If it does not match, or a command shows an error, do not go on.** Backups contain health data: keep them private.

## Step 4. Update the database

**Only for the project confirmed in Step 0, and only with a backup from Step 3 that you restored once.** Supabase > SQL Editor.

1. Run `backend/database/version_check.sql`. It only reads. Save the answer.
2. Run `backend/database/rls_check.sql`. It only reads. Save the answer.
3. Find your answer below. Run only the listed files from `backend/database/migrations`, one at a time, in this order. Stop at the first error.

**A. A fresh database** (a new project with no Medinexa tables, no users to keep)

| Answer | Run |
|---|---|
| `FRESH` | `backend/database/schema.sql`, then `001`, `002`, `003`, `004`, `005`, `006`, `007`, `008` |

**B. An existing database** (it has users). **Never run `schema.sql` here.**

| Answer | The database comes from | Run | Tables before |
|---|---|---|---|
| `BEFORE v1.0` | The original app, or Phase 1A | `001`, `002`, `003`, `004`, `005`, `006`, `007`, `008` | 7 |
| `PATIENT APP v1.0` | Phase 1 | `003`, `004`, `005`, `006`, `007`, `008` | 8 |
| `PHASE 2` | Phase 2 | `004`, `005`, `006`, `007`, `008` | 11 |
| `PHASE 3` | Phase 3, or the audited release | `005`, `006`, `007`, `008` | 17 |
| `PHASE 4` | Phase 4 | `006`, `007`, `008` | 17 |
| `PHASE 5` | Phase 5 | `007`, `008` | 21 |
| `PHASE 6` | Phase 6 | `008` | 26 |
| `PHASE 7` | This release | Nothing | 29 |
| `STOP` | A mixed or unsafe state | **Nothing.** See "When a database check is not OK" | |

The full names are `001_phase_1a.sql`, `002_phase_1.sql`, `003_phase_2.sql`, `004_phase_3.sql`, `005_phase_4.sql`, `006_phase_5.sql`, `007_phase_6.sql` and `008_phase_7.sql`. Never run `001_phase_1a_rollback.sql` here.

4. Run both checks again. `version_check.sql` must say `PHASE 7: nothing to run`. `rls_check.sql` must show **29 rows, all `OK`**. If not, do not start the app and do not run the files again. Go to "When a database check is not OK".
5. Existing database only: disable the demo login if it exists, because its password is written in the source code. Suspending it also stops anyone from opening it with a password-reset email:

```sql
UPDATE users SET password_hash = 'disabled', token_version = token_version + 1,
  suspended_at = now() AT TIME ZONE 'UTC', suspended_reason = 'Demo account'
WHERE email = 'shanjida@gmail.com';
```

6. This app never uses Supabase's Data API. If nothing else of yours uses this project, switch the Data API off in the project's settings. It is a second lock on the same door.

## Step 5. Email, and turning Google sign-in off

**Email is needed before launch if anyone ever signed up with Google.** They have no password, so a reset link is their only way in. Their account and data are untouched.

1. Create an SMTP account and verify the domain `medinexa-ai.tech` there. Add the SPF, DKIM and DMARC records it gives you to your DNS.
2. Keep its host, port, username and password for Step 8.
3. Supabase > Authentication > Sign In / Providers: turn **Google** off. This app has no Google sign-in any more. **Leave the setting for new sign-ups alone for now.** Step 11 says when to switch it off.
4. Google Cloud > Credentials: delete the OAuth client made for this app.

Without email, patients can use the site but nobody can reset a forgotten password, **and no first admin can be made** (Step 11), because an admin needs a confirmed email. Without an admin you cannot hide the doctor listings. So set up email before launch.

## Step 6. Point the domain at the server

Add three **A** records, all with the server's IPv4 address: `@`, `www`, `api`. Remove any old A or AAAA records for those names. Continue when all three answer correctly:

```bash
nslookup medinexa-ai.tech && nslookup www.medinexa-ai.tech && nslookup api.medinexa-ai.tech
```

## Step 7. Prepare the server

From your PC:

```powershell
scp medinexa-release.zip root@SERVER_IP:/root/
ssh root@SERVER_IP
```

On the server. Sign in with an SSH key, not a password, and switch password sign-in off once the key works:

```bash
apt update && apt upgrade -y && apt install -y unzip ufw
curl -fsSL https://get.docker.com | sh
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw --force enable
# Only for a 2 GB server:
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile && echo '/swapfile none swap sw 0 0' >> /etc/fstab
# Only for a first install. To update, see "Updating" below.
mkdir -p /opt/medinexa && unzip /root/medinexa-release.zip -d /opt/medinexa && cd /opt/medinexa
```

## Step 8. Production settings

```bash
cp .env.example .env && chmod 600 .env && nano .env
```

| Variable | Value | Secret? |
|---|---|---|
| `COMPOSE_FILE` | `docker-compose.yml:docker-compose.prod.yml` (**add this line**; without it the site starts in unsafe development mode) | No |
| `SITE_DOMAIN` | `medinexa-ai.tech` | No |
| `API_DOMAIN` | `api.medinexa-ai.tech` | No |
| `NEXT_PUBLIC_API_URL` | `https://api.medinexa-ai.tech` | No |
| `NEXT_PUBLIC_CONTACT_EMAIL` | your contact email | No |
| `DATABASE_URL` | Session pooler URL with `?sslmode=require` | **Yes** |
| `JWT_SECRET` | new, at least 32 characters | **Yes** |
| `GROQ_API_KEY` | new key | **Yes** |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | No |
| `GROQ_VISION_MODEL` | `qwen/qwen3.8-27b` | No |
| `AI_PROVIDER` | `groq`. For another provider, see [LOCAL_RUN_GUIDE.md](LOCAL_RUN_GUIDE.md). **Not Xingchi: it has no known owner or privacy policy** | No |
| `SHOW_DOCTOR_CONTACT` | `false` | No |
| `SMTP_HOST` | from your email provider. Empty keeps email off | No |
| `SMTP_PORT` | `587` with `starttls`, or `465` with `ssl` | No |
| `SMTP_SECURITY` | `starttls` or `ssl` | No |
| `SMTP_USERNAME` | from your email provider | No |
| `SMTP_PASSWORD` | from your email provider | **Yes** |
| `SMTP_FROM` | `"Medinexa AI <no-reply@medinexa-ai.tech>"` | No |
| `DOCUMENT_ENCRYPTION_KEY` | leave empty until Step 12 | **Yes** |
| `RECORDS_ENCRYPTION_KEY` | leave empty until Step 15 | **Yes** |
| `RECORDS_TOTAL_MB` | `250`, or less if your database plan is small | No |
| `CLAMAV_HOST`, `CLAMAV_PORT` | leave empty without a virus scanner | No |
| `PAYMENT_MODE` | `off` until Step 16. **Never `demo` on the real site** | No |
| `SSLCOMMERZ_STORE_ID` | leave empty until Step 16 | No |
| `SSLCOMMERZ_STORE_PASSWORD` | leave empty until Step 16 | **Yes** |
| `PUBLIC_API_URL` | `https://api.medinexa-ai.tech` | No |

If a secret contains `$`, write it as `$$`. The production file sets `APP_ENV`, `COOKIE_SECURE`, `FRONTEND_ORIGIN` and `TRUSTED_PROXY_HOPS` for you.

## Step 9. Check, then start

```bash
docker compose build
docker compose run --rm --no-deps backend python preflight.py
```

**Continue only when the last line says `READY`.** `[WARN]` lines are fine for doctor registration (closed until Step 12), medical records (closed until Step 15), `PAYMENT_MODE` (off) and database encryption, but not for email. It prints no secrets.

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 backend caddy
```

## Step 10. Test the live site

```bash
curl -s https://api.medinexa-ai.tech/api/health                                   # "status":"ok"
curl -sI https://medinexa-ai.tech | grep -iE "strict-transport|x-frame"           # both shown
curl -s -o /dev/null -w "%{http_code}\n" https://api.medinexa-ai.tech/docs        # 404
curl -s -o /dev/null -w "%{http_code}\n" https://api.medinexa-ai.tech/api/auth/me # 401
```

On a **real phone**, using your own test account and no real patient data:

- [ ] Register, log out, log in
- [ ] Press **বাংলা** in the menu: everything changes. Reload: it stays Bangla
- [ ] The confirmation email arrives (check spam) and its button works
- [ ] "Forgot your password?" sends a link and the new password works
- [ ] In Bangla, the AI answers in Bangla
- [ ] Ask "What helps a mild headache?" and get an AI answer
- [ ] Send "severe chest pain": urgent advice with 999 appears
- [ ] Upload a harmless photo: consent is asked, then a result appears in the chosen language
- [ ] Location page: GPS gives a hospital list and the map shows
- [ ] Privacy and Terms show your contact email
- [ ] Blood bank says demo only (until Step 14)
- [ ] After Step 11, the home page says that the doctor list is not open (if you hid the listings)
- [ ] The sign-up page does not offer doctor registration (until Step 12)
- [ ] Appointments says that booking is not open (until Step 13)
- [ ] Medical Records, Lab Reports and Prescriptions say that they are not open (until Step 15)
- [ ] Emergency SOS opens without an account, the phone offers to call 999, and the location is right
- [ ] Ambulance says that the list is empty (until Step 17), and nothing there is marked DEMO

## Step 11. Make the first admin, then close what is not needed

**Do these in order.** Sign-up must still work here: the first admin is an ordinary account that is promoted.

1. **Register** on the live site with your own email.
2. **Confirm** it with the button in the confirmation email. An account with an unconfirmed email cannot become admin. If no email arrives, fix Step 5 first.
3. **Promote** it. On the server, type your email again when it asks:

```bash
cd /opt/medinexa
docker compose exec backend python manage_admin.py grant you@example.com
```

4. Sign in again. **Admin Panel** is now in the menu.
5. **Doctor Listings > Hide all listings**, unless you have written permission from the source to publish them. Patients still see hospitals, and the website says that the doctor list is not open.
6. Make one trusted person a second admin. They register and confirm first, then Accounts > Open > Make admin. Admins cannot change or delete their own account.
7. **Now** you can switch new sign-ups off in Supabase.

**The two kinds of sign-up**

| | Supabase Authentication | Medinexa website |
|---|---|---|
| Used by this app? | No. It was only for the old Google sign-in | Yes. Every patient, doctor and admin starts here |
| When to switch it off | After steps 1 to 4 worked, and nothing else of yours uses this project's Authentication. Supabase > Authentication > Sign In / Providers | Keep it open, or new patients cannot join. There is no switch for it in this release |
| What happens then | Nobody can make an account there. People on the website notice nothing | |

After step 7, register one more test account on the website, to be sure that sign-up still works, then delete it. If you ever need to stop website sign-ups quickly, the only way in this release is to take the site offline.

**Announce the site only when every box is ticked.**

## Step 12. Open doctor registration (optional, later)

Doctor registration stays closed until you set a key. Without verified doctors there is no booking.

**Open it only when all of these are true:**

- [ ] A trusted person will check every BMDC number and ID photo
- [ ] A lawyer has approved collecting ID photos and the doctor part of the Privacy page
- [ ] Confirmation emails work, because approval needs a confirmed email

1. Make the key on the server:

```bash
docker compose exec backend python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

2. Save it in a password manager **before** using it. If you lose or change it, stored documents can never be opened again. Do not keep it beside the database backups.
3. Put it in `.env` as `DOCUMENT_ENCRYPTION_KEY`, then run `docker compose up -d backend`.
4. `docker compose run --rm --no-deps backend python preflight.py` must say `doctors can apply`.

**Checking an application** (Admin Panel > Doctor Verification):

1. Open the application and all three documents. Each one you open is logged.
2. Press **Open the official BMDC search** and look up the number.
3. Compare the name, the photo and the registration's validity with the application and the ID.
4. Tick the three checks and approve, or reject with a clear reason. The doctor reads that reason.
5. **If anything is unclear, reject.** The doctor can correct it and send again.

Never approve from a phone call, a message or a screenshot alone. Check existing doctors again from time to time, and use **End verification** if a registration has expired.

## Step 13. Open appointment booking (optional, later)

Booking is closed until you open it. **Open it only when all of these are true:**

- [ ] Step 12 is done, and at least one real doctor is verified
- [ ] That doctor has saved real hours and switched on **Show my profile and take requests** on their Schedule page. Nobody can do this for them
- [ ] Emails work, because patients need a confirmed email and doctors learn about requests by email
- [ ] Someone answers the contact email every day
- [ ] A lawyer has read the appointment parts of the Privacy and Terms pages

1. **Admin Panel > Appointments > Open booking.**
2. Test once with your own second account and a doctor who agreed: request, accept, change the time, cancel.

**The rules patients and doctors meet**

| Rule | Value |
|---|---|
| Earliest and latest booking | 2 hours to 30 days ahead |
| Change or cancel a confirmed visit | Until 2 hours before. The doctor can cancel until it starts |
| Open visits per patient | 5, and 1 per doctor |
| Changes of time | 3 per visit. The doctor accepts each new time |
| Time zone | Always Bangladesh time |

**If something goes wrong**

| Problem | Admin Panel > Appointments |
|---|---|
| Stop all new bookings | **Close booking**. Visits already made stay |
| One doctor | **Stop this doctor's bookings** |
| One visit | **Cancel appointment**, with a reason that both people read |
| A patient misuses booking | **Find patient account** (recorded), then suspend that account |

Suspending an account, or ending a doctor's verification, cancels their coming visits and tells the other side.

## Step 14. Open the blood donor service (optional, later)

Until you open it, the Blood Bank page is a labelled demo. **Open it only when all of these are true:**

- [ ] A lawyer has approved the consent texts and the blood parts of the Privacy and Terms pages, and has told you whether the Safe Blood Transfusion Act 2002 asks anything of a matching site
- [ ] A blood transfusion doctor has approved the age limits (18 to 60), the waiting time (120 days) and the safety text. To change the numbers, edit the top of `backend/app/blood.py` and the same numbers in the page texts
- [ ] A named person reads new reports **every day**, and a second person covers for them
- [ ] Emails work, because donors learn about requests by email
- [ ] Some real people have agreed to join. **Never enter donors yourself**: each donor must agree from their own account

1. **Admin Panel > Blood Donation > Open the service.** All sample donors disappear.
2. Test once with two people you know: join, request, accept, call, stop sharing, close.
3. Leave the donor list with the test accounts.

**Every day** (Admin Panel > Blood Donation)

| Situation | Action |
|---|---|
| Someone asked for money, or threatened a person | Reports > open the account > **Suspend account**, then **Action taken** |
| A request looks false | Blood requests > **Remove request**, with a reason that the person reads |
| A donor gives false details or never answers honestly | Donors > **Stop this donor**, with a reason |
| Nothing wrong | **No action needed** |
| Something serious, or a crime | Contact the police. The app does not do this for you |

The person who reported is told that an admin looked, not what was done. You cannot handle a report that is about you or from you.

## Step 15. Open medical records, lab explanations and prescriptions (optional, later)

Three services, all closed. Open them one at a time.

**Before medical records:**

- [ ] A lawyer has approved storing health documents and the new parts of the Privacy and Terms pages
- [ ] A backup was restored once, and your Supabase plan has room for `RECORDS_TOTAL_MB` plus the rest
- [ ] Someone answers the contact email every day

**Before lab explanations, also:**

- [ ] A clinician has approved the explanation texts and the list of urgent values. The list is in `backend/app/lab.py` and in the [Phase 6 report](PHASE_6_REPORT.md)
- [ ] A lawyer has approved sending reports to Groq
- [ ] You tested it in both languages with **made-up** reports, never a real patient's

**Before prescriptions, also:**

- [ ] Steps 12 and 13 are done
- [ ] A lawyer has confirmed that electronic prescriptions without a certified signature may be used in Bangladesh, and how long they must be kept
- [ ] A clinician has approved the form and the printed page

1. Make a **new** key. It must differ from `DOCUMENT_ENCRYPTION_KEY`:

```bash
docker compose exec backend python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

2. Save it in a password manager **before** using it, and give a second trusted person access. **If it is lost, every patient's documents and prescriptions are lost.** Do not keep it beside the database backups.
3. Put it in `.env` as `RECORDS_ENCRYPTION_KEY`, then run `docker compose up -d backend`.
4. `docker compose run --rm --no-deps backend python preflight.py` must say `an admin can open medical records`.
5. **Admin Panel > Health Records > Open the service**, for the one that is ready.
6. Test with your own two accounts and made-up documents: upload, share, open as the doctor, stop, delete.

**Virus scanner (optional).** Without one, the app checks the file type, refuses PDFs with scripts, forms or attached files, and opens PDFs in a closed-off process. If you run ClamAV somewhere private, set `CLAMAV_HOST` and `CLAMAV_PORT`. Every upload must then pass it, and **uploads are refused while it does not answer**. It is not part of this release, because it needs much more memory than the server above.

**If something goes wrong**

| Problem | What to do |
|---|---|
| Stop new uploads, shares, explanations or prescriptions | **Close the service**. Patients keep access, and doctors can still correct and cancel |
| A doctor misuses shared documents or prescriptions | Doctor Verification > **End verification**, or suspend the account. All access ends at once |
| A patient got a wrong prescription | The doctor presses **Cancel** and phones the patient. Admins cannot see or change it |
| The space is almost full | Raise `RECORDS_TOTAL_MB` only if your database plan has room |

## Step 16. Open online payment (optional, later)

Payment is off until the server has a mode **and** an admin opens it. Patients can always pay at the clinic. Nothing here has been tested with a real SSLCOMMERZ account.

**First with the test system. It moves no real money:**

1. Make a sandbox account at [developer.sslcommerz.com](https://developer.sslcommerz.com/registration/). You get a store ID and a store password.
2. In `.env`: `PAYMENT_MODE=sandbox`, both values, and `PUBLIC_API_URL`. Then `docker compose up -d backend`, and the preflight must say `sandbox`.
3. In the SSLCOMMERZ panel, set the IPN address to `https://api.medinexa-ai.tech/api/payments/gateway/ipn`.
4. **Admin Panel > Payments > Open the service.** With test accounts and the gateway's test cards, try: success, failure, cancelling, closing the browser after paying, and a refund. The pages must say TEST.
5. Close the service again. Real patients must not meet a test payment.

**Real money, only when all of these are true:**

- [ ] SSLCOMMERZ has approved your merchant account. This usually needs business papers and a bank account
- [ ] All five sandbox tests passed on this server
- [ ] The server's public IP is registered with SSLCOMMERZ. Refunds need it
- [ ] A lawyer has read the payment and refund parts of the Terms and Privacy pages, and you know your tax duties
- [ ] A named admin looks at **Admin Panel > Payments > Waiting for an admin** every day

Then set `PAYMENT_MODE=live` and the live store values, restart, open the service, and pay and refund one small amount yourself.

| Situation | What to do |
|---|---|
| **Refund needed** | The paid visit was cancelled or declined. Press **Send the money back**, then **Check the refund** until it says Refunded |
| **Held for a check: risk** | Look at it in the SSLCOMMERZ panel. Accept it or refund it |
| **Held: duplicate or wrong amount** | Refund it |
| A refund stays "on its way" for days, or was refused | Look in the SSLCOMMERZ panel. The app does not guess |
| Stop new payments | **Close the service**. Payments already made stay |

## Step 17. Fill the ambulance list (optional, later)

The list is empty in this release, because no provider could be checked. The page still shows 999.

1. **Admin Panel > Ambulances > Add a service.** Take the number from the service itself or its official page, never from an unchecked list.
2. **Phone it.** Ask for the name, the area, whether it runs day and night, and whether you may publish the number.
3. Press **Check and show**. Without this step, patients never see it.
4. Check each one again every 90 days. After 180 days it disappears by itself. Any edit also hides it until the next check.
5. **Never press Show DEMO examples on the real site.**

## Updating

Use this for every update of a live site. Nothing is live yet, so skip it for the first launch.

1. Back up the database (Step 3) with a new file name.
2. Do Step 4. The version check says which files are missing. Go on only with `PHASE 7` and 29 rows, all `OK`. The old site keeps working meanwhile.
3. Unzip into a **new** folder, because files left from an old version could be built into the site:

```bash
cd /opt && mkdir medinexa-new && unzip /root/medinexa-release.zip -d medinexa-new && cp -p medinexa/.env medinexa-new/.env
cd /opt/medinexa && docker compose down
cd /opt && mv medinexa medinexa-previous && mv medinexa-new medinexa && cd medinexa
docker compose build --pull && docker compose run --rm --no-deps backend python preflight.py
```

4. Only when it says `READY`: `docker compose up -d`, then Step 10.

The folder must be called `medinexa`, or Docker makes new storage and asks for new certificates. Delete `medinexa-previous` when you no longer need it, because it holds a copy of your secrets.

### When a database check is not OK

**Do not run the files again to see if it helps.** Some causes are not fixed by them, and a second run can hide what happened. In this order:

1. If a row says `EXPOSED`, or the app reports missing safety rules, take the site offline first: `docker compose down`.
2. Make a new backup (Step 3) with a new file name, even if you have an older one.
3. Save the output of both checks. Then find the cause:

| What you see | What it means | Repair, after the backup |
|---|---|---|
| `EXPOSED` or `RLS off` on a table of this app | Its file was not run, or someone switched the protection off | If the version check names missing files, run those. Otherwise find out who changed it, then run only the file that protects this table (below) |
| `RLS on, but public grants remain` | Normal right after restoring a backup. At any other time, someone gave the permissions back | Run only the file that protects this table (below) |
| `RLS on - review policies` | Someone added an access policy. **The files never remove it** | Read it with `SELECT * FROM pg_policies WHERE schemaname = 'public';`. This app needs none. Ask for help before you remove it |
| Fewer than 29 rows | A file was not run | Go back to Step 4 with the version check's answer |
| More than 29 rows | The project has tables that are not from this app | Do not delete them. Find out what uses them. Their rows are not covered by this guide |
| `STOP: tables without their safety rules` | An old app version was started before its file was run | "Tables without their rules" below |
| `STOP: mixed state` | The history does not fit any release | Change nothing. Ask for help, with both saved outputs |

| File | Protects these tables |
|---|---|
| `001` | `users`, `patient_profiles`, `chat_history`, `blood_requests`, `hospitals`, `doctors`, `doctor_hospitals` |
| `002` | `auth_tokens` |
| `003` | `audit_logs`, `hidden_listings`, `site_settings` |
| `004` | `doctor_profiles`, `doctor_documents`, `doctor_availability`, `doctor_time_off`, `appointments`, `notifications` |
| `005` | None. It changes tables from `004` |
| `006` | `donor_profiles`, `donor_requests`, `donor_contacts`, `user_reports` |
| `007` | `medical_records`, `record_files`, `record_shares`, `lab_readings`, `prescriptions` |
| `008` | `payments`, `ambulance_providers`, `emergency_contacts` |

4. Run both checks again. If they are still not right, stop. Keep the site offline and ask for help.

### Tables without their rules

The API stops with "Some tables were not made by the migration files", or the version check says `STOP: tables without their safety rules`. An earlier version was started before its database file was run, so the tables lack their safety rules and browsers may be able to read them.

1. `docker compose down`, then a new backup, and save the output of both checks.
2. Run `backend/database/repair_phase_3_tables.sql`. It removes the six Phase 3 tables, and empty prescriptions and payments tables, **only if all are empty**, and otherwise changes nothing.
3. If it says that a table holds data, **stop and ask for help**. Do not delete anything by hand.
4. If it worked, run `003_phase_2.sql`, `004_phase_3.sql`, `005_phase_4.sql`, `006_phase_5.sql`, `007_phase_6.sql` and `008_phase_7.sql`, all six, in this order. This is the one case where files run again, because their empty tables were just removed.
5. Run both checks. Start only with `PHASE 7` and 29 rows, all `OK`.

---

## Rollback

| Problem | Action |
|---|---|
| Anything unsafe | `docker compose down`. The site goes offline and the data is untouched |
| Only AI misbehaves | Empty `GROQ_API_KEY` in `.env`, then `docker compose up -d backend`. Emergency advice still works |
| An update breaks | `cd /opt/medinexa && docker compose down`, then `cd /opt && mv medinexa medinexa-broken && mv medinexa-previous medinexa && cd medinexa && docker compose up --build -d` |
| Stop new doctor applications | Empty `DOCUMENT_ENCRYPTION_KEY` in `.env`, then `docker compose up -d backend`. Put the **same** key back later |
| Stop new appointments | Admin Panel > Appointments > **Close booking** |
| Stop the blood donor service | Admin Panel > Blood Donation > **Close the service** |
| Stop online payment | Admin Panel > Payments > **Close the service**. Do not change the store values while refunds are on their way |
| Stop records, lab explanations or prescriptions | Admin Panel > Health Records > **Close the service**. Patients keep what they have. Do not empty or change `RECORDS_ENCRYPTION_KEY` for this |
| Your PC copy | Restore the folder from Step 1 |
| API cannot read tables after Step 4 | Almost always the wrong login: check that `DATABASE_URL` uses the `postgres` role. Do not run `001_phase_1a_rollback.sql` on your own. It removes a protection, and the API then refuses to start in production. Make a backup and ask for help |

The database does **not** need rolling back with the code: the API of v1.0, Phase 2, the audited Phase 3 release, Phase 4, Phase 5 and Phase 6 was each tested on the Phase 7 database, on a local test copy. But versions before the audited Phase 3 release can be frozen or crashed by a small number of requests, so go back only for a short time.

**Before going back from Phase 7:** close payment and finish every refund that is on its way. Phase 6 has no page for payments, ambulances or emergency contacts, and shows new kinds of notifications without text. Keep the tables: everything is back when you return.

**Before going back further, from Phase 6:** close the three services in Admin Panel > Health Records, and ask patients to download what they need. Older versions have no page for documents or prescriptions, and doctors cannot cancel a prescription there. Keep the tables and the key: everything is back when you return.

**Before going back further, to before Phase 5:** close the blood donor service and remove the open blood requests, so that no phone number stays shared. Older versions show the demo page again and do not erase old donor data by themselves, so do not stay on one for long.

**Before going back further, to before Phase 4:** close booking, and cancel or finish the coming visits. Older versions cannot answer, change or cancel them. The audited Phase 3 release also shows a doctor the patient's account name and note for each of their visits, even declined ones, instead of only what was shared.

v1.0 also ignores suspensions and hidden listings, and only Phase 3 and later delete old doctor documents. Never put the original code, from before v1.0, on a public server.

### Restoring data

Never restore over the live database. Use a **new Supabase project** and switch to it at the end:

1. `docker compose down`, so no new data is lost.
2. In PowerShell, with the new project's Session pooler URL:

```powershell
$env:NEWDB = Read-Host "NEW project's Session pooler URL"
docker run --rm -e NEWDB -v F:\medinexa-backups:/b postgres:17 sh -c 'pg_restore --no-owner --no-privileges -d "$NEWDB" /b/YOUR-BACKUP.dump'
Remove-Item Env:NEWDB
```

3. One error is expected: `schema "public" already exists`. Any other error means that the restore failed.
4. **Check, then close the tables again.** A restore into a Supabase project gives browsers' table permissions back.
   - Run `version_check.sql` and `rls_check.sql`, and save both.
   - Expected: the version that the backup came from, and `RLS on, but public grants remain` on this app's tables. **If you see anything else, stop** and use "When a database check is not OK".
   - If it is as expected, run the files from `001` up to that version. This is safe here because the cause is known, the copy is new and the backup exists. Then run any file that the version check still asks for.
   - Both checks again: `PHASE 7` and 29 rows, all `OK`.
5. Compare `SELECT count(*) FROM users` with what you expect.
6. Put the new URL in `.env`, run the preflight, then start.

Doctor documents open only with the `DOCUMENT_ENCRYPTION_KEY` that was used when they were uploaded. Medical records and prescriptions open only with their `RECORDS_ENCRYPTION_KEY`. With another key the server refuses to start, so that nothing is mixed. Put the right key back.

## Weekly

- Run the Step 3 backup, and test a restore once a month. Medical records make it larger, so check the free space
- Admin Panel > Health Records: look at the space used
- `apt update && apt upgrade -y`
- Monthly: `docker compose pull caddy && docker compose build --pull && docker compose up -d`, for security fixes in the base images
- Check Groq usage and `docker compose logs --since 168h backend | grep -i error`

## Deletion requests

Patients can delete their own account on the My Profile page. If someone cannot sign in, confirm that the request came from the account's own email address, then:

```sql
DELETE FROM users WHERE email = 'person@example.com';  -- also removes profile, chats, donor details, requests, medical records, prescriptions, emergency contacts and doctor documents. Payment records stay, without a link to the person
```

If they once used Google, also delete them in Supabase > Authentication > Users.
