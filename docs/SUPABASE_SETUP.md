# Supabase setup

Supabase is used **only as the PostgreSQL database**. Sign-in is email and password, handled by our own API. Google sign-in and Supabase Auth are no longer used.

## Connection

Supabase > **Connect** > **Session pooler** (port **5432**). Add `?sslmode=require`. Put it in `DATABASE_URL`. Do not use the Transaction pooler (6543).

## Which project?

**The live project's reference is UNVERIFIED.** The owner must confirm it first (Step 0 of the [deployment guide](DEPLOYMENT_GUIDE.md)). Do not run a migration on a project that holds real users before that, and never without a tested backup.

## Database files

Run `backend/database/version_check.sql` first. It only reads, and its answer names the files to run.

| Database | Run in the SQL Editor, in this order |
|---|---|
| Fresh, no Medinexa tables | `schema.sql`, `001`, `002`, `003`, `004`, `005`, `006`, `007`, `008` |
| Original app or Phase 1A | `001`, `002`, `003`, `004`, `005`, `006`, `007`, `008` |
| Patient App v1.0 (Phase 1) | `003`, `004`, `005`, `006`, `007`, `008` |
| Phase 2 | `004`, `005`, `006`, `007`, `008` |
| Phase 3, or the audited release | `005`, `006`, `007`, `008` |
| Phase 4 | `006`, `007`, `008` |
| Phase 5 | `007`, `008` |
| Phase 6 | `008` |
| Phase 7 | Nothing |

Never run `schema.sql` on an existing database. Run the files **before** starting the app, which never makes tables itself. Then `rls_check.sql` must show **29 rows, all `OK`**. If it does not, do not run the files again: follow "When a database check is not OK" in the deployment guide.

Row-level security is on for all 29 tables with **no policies**, so browsers cannot read them. The API connects as the table owner. Do not add policies or grants for `anon` or `authenticated`.

## Turn off what is no longer used

1. Authentication > Sign In / Providers: turn **Google** off. Switch new sign-ups off there only after the first admin is registered, confirmed and promoted (Step 11 of the deployment guide).
2. Google Cloud > Credentials: delete the OAuth client made for this app.

`users.supabase_user_id` stays in the database but is unused.

**Medical records are not in Supabase Storage.** They are encrypted inside the database, so do not make a bucket for them. They use space in the database plan and in its backups.

The directory pages read the JSON files directly, so importing them with `python -m app.hospital_importer` is optional.
