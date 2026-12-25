-- Medinexa AI, Phase 2: roles, suspension, audit log, directory controls.
-- Run after 002_phase_1.sql and a backup. Only adds things. Safe to run again.

BEGIN;

-- Every existing account becomes a patient. No one becomes an admin here.
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'patient';
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS suspended_at TIMESTAMP;
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS suspended_reason VARCHAR(500);
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'users_role_check') THEN
    ALTER TABLE public.users ADD CONSTRAINT users_role_check CHECK (role IN ('patient', 'doctor', 'admin'));
  END IF;
END $$;
CREATE INDEX IF NOT EXISTS ix_users_staff ON public.users (role) WHERE role <> 'patient';

-- actor_id and target_id are plain values, not links, so entries outlive deleted accounts.
CREATE TABLE IF NOT EXISTS public.audit_logs (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  created_at TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'UTC'),
  actor_id INTEGER,
  actor_role VARCHAR(20) NOT NULL,
  action VARCHAR(60) NOT NULL,
  target_type VARCHAR(30),
  target_id VARCHAR(100),
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  ip VARCHAR(45)
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON public.audit_logs (action, id DESC);
CREATE INDEX IF NOT EXISTS ix_audit_logs_target ON public.audit_logs (target_type, target_id, id DESC);

CREATE OR REPLACE FUNCTION public.audit_logs_are_permanent() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  RAISE EXCEPTION 'audit_logs entries cannot be changed or deleted';
END $$;
DROP TRIGGER IF EXISTS audit_logs_no_change ON public.audit_logs;
CREATE TRIGGER audit_logs_no_change BEFORE UPDATE OR DELETE ON public.audit_logs
  FOR EACH ROW EXECUTE FUNCTION public.audit_logs_are_permanent();
DROP TRIGGER IF EXISTS audit_logs_no_truncate ON public.audit_logs;
CREATE TRIGGER audit_logs_no_truncate BEFORE TRUNCATE ON public.audit_logs
  FOR EACH STATEMENT EXECUTE FUNCTION public.audit_logs_are_permanent();

-- Imported doctor listings that an admin has taken down.
CREATE TABLE IF NOT EXISTS public.hidden_listings (
  external_key VARCHAR(255) PRIMARY KEY,
  reason VARCHAR(500) NOT NULL,
  hidden_at TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')
);

CREATE TABLE IF NOT EXISTS public.site_settings (
  key VARCHAR(60) PRIMARY KEY,
  value JSONB NOT NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')
);

DO $$
DECLARE t TEXT; r TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY['audit_logs', 'hidden_listings', 'site_settings']
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated']
    LOOP
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM %I', t, r);
        EXECUTE format('REVOKE ALL ON FUNCTION public.audit_logs_are_permanent() FROM %I', r);
      END IF;
    END LOOP;
  END LOOP;
END $$;

COMMIT;
