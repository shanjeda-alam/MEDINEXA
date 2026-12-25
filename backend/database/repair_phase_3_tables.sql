-- Only for the message "Some tables were not made by the migration files".
-- It happens when the app was started before 004_phase_3.sql was run.
-- Removes the six Phase 3 tables, and `prescriptions` and `payments`, which hang on them, ONLY IF ALL ARE EMPTY. If any holds a row, it stops and changes nothing.
-- First stop the app and make a new backup. Follow 'Tables without their rules' in docs/DEPLOYMENT_GUIDE.md.
-- Afterwards run 003, 004, 005, 006, 007 and 008 in this order, then version_check.sql and rls_check.sql.

BEGIN;
DO $$
DECLARE t TEXT; has_rows BOOLEAN;
BEGIN
  FOREACH t IN ARRAY ARRAY['payments', 'prescriptions', 'notifications', 'appointments', 'doctor_time_off',
                           'doctor_availability', 'doctor_documents', 'doctor_profiles']
  LOOP
    IF to_regclass('public.' || t) IS NOT NULL THEN
      EXECUTE format('LOCK TABLE public.%I IN ACCESS EXCLUSIVE MODE', t);
      EXECUTE format('SELECT EXISTS (SELECT 1 FROM public.%I)', t) INTO has_rows;
      IF has_rows THEN
        RAISE EXCEPTION 'Table % holds data. Nothing was changed. Do not delete it: ask for help.', t;
      END IF;
      EXECUTE format('DROP TABLE public.%I', t);
    END IF;
  END LOOP;
END $$;
COMMIT;
