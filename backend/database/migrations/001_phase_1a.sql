-- Medinexa AI, Phase 1A. Run once in Supabase > SQL Editor, after a backup.
-- Adds 3 columns and closes direct browser access to every table.
-- Deletes nothing and changes no existing row values. Safe to run again.

BEGIN;

ALTER TABLE public.users ADD COLUMN IF NOT EXISTS supabase_user_id VARCHAR(64);
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0;
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS ai_image_consent_at TIMESTAMP;
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_supabase_user_id
  ON public.users (supabase_user_id);

DO $$
DECLARE
  t TEXT;
  r TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY['users', 'patient_profiles', 'chat_history', 'blood_requests',
                           'hospitals', 'doctors', 'doctor_hospitals']
  LOOP
    -- No policies are created on purpose: only the table owner (the API) gets in.
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated']
    LOOP
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM %I', t, r);
      END IF;
    END LOOP;
  END LOOP;
END $$;

COMMIT;
