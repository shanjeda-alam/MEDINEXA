-- Medinexa AI: READ-ONLY security check. Changes nothing and shows no patient data.
-- Run in Supabase > SQL Editor. Each table should end with result = 'OK'.
-- Phase 7 has 29 tables. If a row is not OK, do not run the migrations again to see if it helps:
-- make a backup and follow 'When a database check is not OK' in docs/DEPLOYMENT_GUIDE.md.
-- Also works on an ordinary PostgreSQL, which has no 'anon' and 'authenticated' roles.
SELECT c.relname                                         AS table_name,
       pg_get_userbyid(c.relowner)                       AS owner,
       c.relrowsecurity                                  AS rls_on,
       c.relforcerowsecurity                             AS rls_forced,
       (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS policies,
       g.anon_reads                                      AS anon_can_select,
       g.signed_in_reads                                 AS signed_in_can_select,
       g.anon_writes                                     AS anon_can_write,
       (SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname = 'postgres') AS postgres_bypasses_rls,
       CASE
         WHEN NOT c.relrowsecurity AND g.any_use THEN 'EXPOSED - take the site offline'
         WHEN NOT c.relrowsecurity THEN 'RLS off, but no public grants'
         WHEN EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = c.oid) THEN 'RLS on - review policies'
         WHEN g.any_use_or_truncate THEN 'RLS on, but public grants remain'
         ELSE 'OK'
       END                                               AS result
FROM pg_class c
CROSS JOIN LATERAL (
  SELECT coalesce(bool_or(has_table_privilege(r.oid, c.oid, 'SELECT')) FILTER (WHERE r.rolname = 'anon'), false)          AS anon_reads,
         coalesce(bool_or(has_table_privilege(r.oid, c.oid, 'SELECT')) FILTER (WHERE r.rolname = 'authenticated'), false) AS signed_in_reads,
         coalesce(bool_or(has_table_privilege(r.oid, c.oid, 'INSERT, UPDATE, DELETE')) FILTER (WHERE r.rolname = 'anon'), false) AS anon_writes,
         coalesce(bool_or(has_table_privilege(r.oid, c.oid, 'SELECT, INSERT, UPDATE, DELETE')), false)                    AS any_use,
         coalesce(bool_or(has_table_privilege(r.oid, c.oid, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')), false)          AS any_use_or_truncate
  FROM pg_roles r WHERE r.rolname IN ('anon', 'authenticated')
) g
WHERE c.relkind IN ('r','p') AND c.relnamespace = 'public'::regnamespace
ORDER BY c.relname;
