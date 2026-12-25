-- Only needed if the API cannot read its own tables after 001_phase_1a.sql.
-- WARNING: this removes a protection. Public grants stay revoked, so tables remain
-- closed to browsers. The 3 added columns are harmless to the old code and are kept.

BEGIN;
DO $$
DECLARE t TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY['users', 'patient_profiles', 'chat_history', 'blood_requests',
                           'hospitals', 'doctors', 'doctor_hospitals']
  LOOP
    EXECUTE format('ALTER TABLE public.%I DISABLE ROW LEVEL SECURITY', t);
  END LOOP;
END $$;
COMMIT;
