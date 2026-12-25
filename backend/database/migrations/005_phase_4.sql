-- Medinexa AI, Phase 4: appointment booking.
-- Run after 004_phase_3.sql and a backup. Deletes no data. Safe to run again.
-- Booking stays closed, and no doctor becomes visible to patients, until people switch both on.

BEGIN;

-- A doctor decides whether patients may see their profile and hours. An admin can stop it.
ALTER TABLE public.doctor_profiles ADD COLUMN IF NOT EXISTS accepting_bookings BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE public.doctor_profiles ADD COLUMN IF NOT EXISTS public_consent_at TIMESTAMP;
ALTER TABLE public.doctor_profiles ADD COLUMN IF NOT EXISTS bookings_blocked_at TIMESTAMP;
ALTER TABLE public.doctor_profiles ADD COLUMN IF NOT EXISTS bookings_blocked_reason VARCHAR(500);

ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS reschedules SMALLINT NOT NULL DEFAULT 0;
-- What the patient chose to share for this visit. Nothing else about them is given to the doctor.
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS shared_name VARCHAR(150);
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS contact_phone VARCHAR(20);
-- Kept so the patient's own history still makes sense if the doctor leaves.
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS doctor_name VARCHAR(150);
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS workplace VARCHAR(255);
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS workplace_address VARCHAR(500);
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS reason VARCHAR(500);
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS closed_by VARCHAR(10);
ALTER TABLE public.appointments ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();

ALTER TABLE public.notifications ADD COLUMN IF NOT EXISTS appointment_id INTEGER;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'appointments_closed_by_check') THEN
    ALTER TABLE public.appointments ADD CONSTRAINT appointments_closed_by_check
      CHECK (closed_by IN ('patient', 'doctor', 'admin'));
  END IF;

  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'notifications_appointment_fk') THEN
    ALTER TABLE public.notifications ADD CONSTRAINT notifications_appointment_fk
      FOREIGN KEY (appointment_id) REFERENCES public.appointments (id) ON DELETE SET NULL;
  END IF;

  -- When a doctor deletes their account, the patient keeps the record of the visit.
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'appointments_doctor_fk') THEN
    ALTER TABLE public.appointments DROP CONSTRAINT IF EXISTS appointments_doctor_id_fkey;
    ALTER TABLE public.appointments ALTER COLUMN doctor_id DROP NOT NULL;
    ALTER TABLE public.appointments ADD CONSTRAINT appointments_doctor_fk
      FOREIGN KEY (doctor_id) REFERENCES public.users (id) ON DELETE SET NULL;
  END IF;

  -- The database itself refuses two active visits that overlap, for a doctor and for a patient.
  -- An id is written as a range of one number, so no extension is needed.
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'appointments_doctor_overlap') THEN
    ALTER TABLE public.appointments ADD CONSTRAINT appointments_doctor_overlap EXCLUDE USING gist (
      int4range(doctor_id, doctor_id, '[]') WITH &&, tstzrange(starts_at, ends_at) WITH &&
    ) WHERE (status IN ('requested', 'confirmed') AND doctor_id IS NOT NULL);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'appointments_patient_overlap') THEN
    ALTER TABLE public.appointments ADD CONSTRAINT appointments_patient_overlap EXCLUDE USING gist (
      int4range(patient_id, patient_id, '[]') WITH &&, tstzrange(starts_at, ends_at) WITH &&
    ) WHERE (status IN ('requested', 'confirmed'));
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_appointments_doctor ON public.appointments (doctor_id, starts_at);
CREATE INDEX IF NOT EXISTS ix_notifications_appointment ON public.notifications (appointment_id);

COMMIT;
