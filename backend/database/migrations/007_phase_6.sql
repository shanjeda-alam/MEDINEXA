-- Medinexa AI, Phase 6: medical records, sharing with doctors, lab report readings, prescriptions.
-- Run after 006_phase_5.sql and a backup. Only adds tables. Safe to run again.
-- Everything stays closed until RECORDS_ENCRYPTION_KEY is set and an admin opens each service.
-- Titles, names, notes, files, lab values and medicines are stored encrypted. This file never sees them.

BEGIN;

CREATE TABLE IF NOT EXISTS public.medical_records (
  id UUID PRIMARY KEY,
  patient_id INTEGER NOT NULL REFERENCES public.users (id) ON DELETE CASCADE,
  category VARCHAR(20) NOT NULL
    CHECK (category IN ('lab_report', 'prescription', 'scan', 'discharge', 'vaccination', 'bill', 'other')),
  -- Title, date, hospital, doctor, note and file name, encrypted together.
  details BYTEA NOT NULL,
  file_type VARCHAR(4) NOT NULL CHECK (file_type IN ('pdf', 'jpg', 'png', 'webp')),
  pages SMALLINT NOT NULL CHECK (pages BETWEEN 1 AND 30),
  -- Bytes used in the database by the file and its viewing copy.
  size INTEGER NOT NULL CHECK (size > 0),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_medical_records_patient ON public.medical_records (patient_id, created_at DESC);

-- 'original' is what the patient sent. 'view' is a picture without hidden data. PDF pages are drawn when needed.
CREATE TABLE IF NOT EXISTS public.record_files (
  record_id UUID NOT NULL REFERENCES public.medical_records (id) ON DELETE CASCADE,
  part VARCHAR(8) NOT NULL CHECK (part IN ('original', 'view')),
  encrypted BYTEA NOT NULL,
  PRIMARY KEY (record_id, part)
);

CREATE TABLE IF NOT EXISTS public.record_shares (
  id UUID PRIMARY KEY,
  record_id UUID NOT NULL REFERENCES public.medical_records (id) ON DELETE CASCADE,
  patient_id INTEGER NOT NULL REFERENCES public.users (id) ON DELETE CASCADE,
  doctor_id INTEGER NOT NULL REFERENCES public.users (id) ON DELETE CASCADE,
  purpose VARCHAR(20) NOT NULL CHECK (purpose IN ('appointment', 'second_opinion', 'ongoing_care')),
  consent_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ,
  -- Shown to the patient.
  opened_at TIMESTAMPTZ,
  opened_count INTEGER NOT NULL DEFAULT 0,
  CHECK (patient_id <> doctor_id),
  CHECK (expires_at > consent_at AND expires_at <= consent_at + interval '31 days')
);
-- Only one live permission for the same record and doctor.
CREATE UNIQUE INDEX IF NOT EXISTS uq_record_shares_live
  ON public.record_shares (record_id, doctor_id) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_record_shares_doctor ON public.record_shares (doctor_id, expires_at);
CREATE INDEX IF NOT EXISTS ix_record_shares_patient ON public.record_shares (patient_id);

-- What was read from a lab report, and its explanation. Both encrypted.
CREATE TABLE IF NOT EXISTS public.lab_readings (
  record_id UUID PRIMARY KEY REFERENCES public.medical_records (id) ON DELETE CASCADE,
  source VARCHAR(8) NOT NULL CHECK (source IN ('text', 'picture')),
  readings BYTEA NOT NULL,
  -- The patient compared the values with the report.
  confirmed_at TIMESTAMPTZ,
  explanations BYTEA,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (explanations IS NULL OR confirmed_at IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS public.prescriptions (
  id UUID PRIMARY KEY,
  patient_id INTEGER NOT NULL REFERENCES public.users (id) ON DELETE CASCADE,
  -- Empty when the doctor's account is gone. The doctor's name is kept inside `content`.
  doctor_id INTEGER REFERENCES public.users (id) ON DELETE SET NULL,
  appointment_id INTEGER REFERENCES public.appointments (id) ON DELETE SET NULL,
  -- The prescription that this one corrects.
  replaces_id UUID UNIQUE REFERENCES public.prescriptions (id) ON DELETE CASCADE,
  content BYTEA NOT NULL,
  issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  status VARCHAR(12) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'superseded', 'cancelled')),
  -- Why it was corrected or cancelled, encrypted.
  closed_reason BYTEA,
  closed_at TIMESTAMPTZ,
  CHECK ((status = 'active') = (closed_at IS NULL)),
  CHECK ((status = 'active') = (closed_reason IS NULL)),
  CHECK (replaces_id IS DISTINCT FROM id)
);
CREATE INDEX IF NOT EXISTS ix_prescriptions_patient ON public.prescriptions (patient_id, issued_at DESC);
CREATE INDEX IF NOT EXISTS ix_prescriptions_doctor ON public.prescriptions (doctor_id, issued_at DESC);

-- An issued prescription can never be rewritten, not even by a mistake in the app. It can only be closed, once.
CREATE OR REPLACE FUNCTION public.prescriptions_keep_history() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  IF NEW.id IS DISTINCT FROM OLD.id OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
     OR NEW.content IS DISTINCT FROM OLD.content OR NEW.issued_at IS DISTINCT FROM OLD.issued_at
     OR NEW.replaces_id IS DISTINCT FROM OLD.replaces_id
     OR (NEW.doctor_id IS DISTINCT FROM OLD.doctor_id AND NEW.doctor_id IS NOT NULL)
     OR (NEW.appointment_id IS DISTINCT FROM OLD.appointment_id AND NEW.appointment_id IS NOT NULL)
     OR (OLD.status <> 'active' AND (NEW.status IS DISTINCT FROM OLD.status
         OR NEW.closed_reason IS DISTINCT FROM OLD.closed_reason OR NEW.closed_at IS DISTINCT FROM OLD.closed_at))
  THEN
    RAISE EXCEPTION 'An issued prescription cannot be changed.';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS prescriptions_no_rewrite ON public.prescriptions;
CREATE TRIGGER prescriptions_no_rewrite BEFORE UPDATE ON public.prescriptions
  FOR EACH ROW EXECUTE FUNCTION public.prescriptions_keep_history();

DO $$
DECLARE t TEXT; r TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY['medical_records', 'record_files', 'record_shares', 'lab_readings', 'prescriptions']
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated']
    LOOP
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM %I', t, r);
        EXECUTE format('REVOKE ALL ON FUNCTION public.prescriptions_keep_history() FROM %I', r);
      END IF;
    END LOOP;
  END LOOP;
END $$;
REVOKE ALL ON FUNCTION public.prescriptions_keep_history() FROM PUBLIC;

COMMIT;
