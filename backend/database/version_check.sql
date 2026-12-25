-- Medinexa AI: READ-ONLY. Shows which database files have been applied. Changes nothing and shows no personal data.
-- Run in Supabase > SQL Editor BEFORE any migration. The guide (Step 4) says what to run for each answer.
WITH found AS (
  SELECT to_regclass('public.users') IS NOT NULL AS base,
         to_regclass('public.auth_tokens') IS NOT NULL                                       AS f2,
         to_regclass('public.audit_logs') IS NOT NULL                                        AS f3,
         to_regclass('public.doctor_profiles') IS NOT NULL                                   AS f4,
         EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public'
                 AND table_name = 'appointments' AND column_name = 'shared_name')            AS f5,
         to_regclass('public.donor_profiles') IS NOT NULL                                    AS f6,
         to_regclass('public.medical_records') IS NOT NULL                                   AS f7,
         to_regclass('public.payments') IS NOT NULL                                          AS f8,
         -- Safety rules that only the files create. An old app could make tables without them.
         EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'audit_logs_no_change')             AS r3,
         EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'doctor_profiles_status_check') AS r4,
         (SELECT count(*) = 2 FROM pg_constraint
           WHERE conname IN ('appointments_doctor_overlap', 'appointments_patient_overlap')) AS r5,
         EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'prescriptions_no_rewrite')         AS r7,
         EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'payments_no_rewrite')              AS r8
)
SELECT CASE
         WHEN NOT (base OR f2 OR f3 OR f4 OR f5 OR f6 OR f7 OR f8) THEN 'FRESH: no Medinexa tables'
         WHEN (f3 AND NOT r3) OR (f4 AND NOT r4) OR (f5 AND NOT r5) OR (f7 AND NOT r7)
              OR (f8 AND NOT r8)
                                                                  THEN 'STOP: tables without their safety rules, run nothing'
         WHEN base AND f2 AND f3 AND f4 AND f5 AND f6 AND f7 AND f8 THEN 'PHASE 7: nothing to run'
         WHEN base AND f2 AND f3 AND f4 AND f5 AND f6 AND f7 THEN 'PHASE 6: run 008'
         WHEN base AND f2 AND f3 AND f4 AND f5 AND f6 AND NOT f8 THEN 'PHASE 5: run 007, 008'
         WHEN base AND f2 AND f3 AND f4 AND f5 AND NOT (f7 OR f8) THEN 'PHASE 4: run 006, 007, 008'
         WHEN base AND f2 AND f3 AND f4 AND NOT (f6 OR f7 OR f8) THEN 'PHASE 3: run 005, 006, 007, 008'
         WHEN base AND f2 AND f3 AND NOT (f5 OR f6 OR f7 OR f8) THEN 'PHASE 2: run 004, 005, 006, 007, 008'
         WHEN base AND f2 AND NOT (f4 OR f5 OR f6 OR f7 OR f8) THEN 'PATIENT APP v1.0: run 003, 004, 005, 006, 007, 008'
         -- schema.sql alone also gives this answer. File 001 is always needed: it closes the tables to browsers.
         WHEN base AND NOT (f2 OR f3 OR f4 OR f5 OR f6 OR f7 OR f8) THEN 'BEFORE v1.0: run 001, 002, 003, 004, 005, 006, 007, 008'
         ELSE 'STOP: mixed state, run nothing and ask for help'
       END AS database_version,
       (SELECT count(*) FROM pg_class WHERE relkind IN ('r', 'p')
          AND relnamespace = 'public'::regnamespace) AS tables_in_public
FROM found;
