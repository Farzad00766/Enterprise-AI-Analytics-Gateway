-- H08 forward-only successor of installed acc01_006. No historical policy/body
-- is replaced. Apply only through the attested installer/isolated upgrade port.
DO $predecessor$
BEGIN
 IF (SELECT count(*) FROM s02_migrations.alembic_version)<>1
 OR (SELECT version_num FROM s02_migrations.alembic_version) IS DISTINCT FROM 'acc01_006'
 OR NOT has_schema_privilege('eaag_s02_owner','audit','USAGE')
 OR NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='eaag_s06_audit_writer'
  AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit)
 OR EXISTS(SELECT 1 FROM pg_auth_members WHERE member=(
  SELECT oid FROM pg_roles WHERE rolname='eaag_s06_audit_writer'))
 OR EXISTS(SELECT 1 FROM pg_policy WHERE polrelid='audit.events'::regclass
  AND polname='iam_p01_platform_writer_insert_v2')
 THEN
  RAISE EXCEPTION 'IAM permission successor predecessor mismatch' USING ERRCODE='42501';
 END IF;
END $predecessor$;

-- Only NEW P01 platform facts; historical authentication/resource-read behavior
-- remains under its original policies. No wildcard type/action/scope allowance.
CREATE POLICY iam_p01_platform_writer_insert_v2 ON audit.events
 FOR INSERT TO eaag_s06_audit_writer
 WITH CHECK (
  scope_type='platform' AND organization_id IS NULL AND workspace_id IS NULL
  AND schema_version='v1alpha1' AND reason_code='iam-p01'
  AND actor_resolution='authenticated' AND principal_type='human-user'
  AND principal_id IS NOT NULL AND classification='internal'
  AND changed_field_names='[]'::jsonb
  AND execution_id IS NULL AND policy_decision_id IS NULL
  AND attempt_id IS NULL AND destination_id IS NULL
  AND resource_revision IS NULL
  AND (
   (session_user='eaag_fp005_operator' AND event_type='role-assignment'
    AND action='identity.management.enroll' AND outcome='succeeded'
    AND resource_kind='principal' AND resource_id IS NOT NULL)
   OR
   (session_user='eaag_fp005_management' AND event_type='principal-change'
    AND action IN ('identity.create','identity.update','identity.suspend',
     'identity.reactivate','identity.sessions.revoke')
    AND outcome='succeeded' AND resource_kind='principal' AND resource_id IS NOT NULL)
   OR
   (session_user='eaag_fp005_management' AND event_type='authorization-denied'
    AND outcome='denied' AND resource_id IS NULL AND resource_kind IS NULL
    AND action IN (
     'identity.list','identity.read','identity.create','identity.update',
     'identity.suspend','identity.reactivate','identity.sessions.read',
     'identity.sessions.revoke','identity.activity.read','identity.operation.read',
     'identity.management.enroll','identity.subject.admit','organization.identity.list',
     'organization.identity.read','organization.identity.activity.read','membership.manage',
     'workspace.membership.manage','membership.read','membership.scopes.read',
     'membership.add','membership.suspend','membership.reactivate','membership.revoke'))
  )
 );

-- Required nested call: Identity read -> Audit projection. Keep the writer owner,
-- SECURITY DEFINER and fixed search_path; ordinary logins must use Identity root.
GRANT EXECUTE ON FUNCTION audit.iam_p01_activity(text,text,text) TO eaag_s02_owner;
REVOKE EXECUTE ON FUNCTION audit.iam_p01_activity(text,text,text)
 FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;

-- Fail before transaction commit if successor metadata is not the exact envelope.
DO $postconditions$
BEGIN
 IF NOT has_function_privilege('eaag_s02_owner','audit.iam_p01_activity(text,text,text)','EXECUTE')
 OR EXISTS(SELECT 1 FROM pg_roles r WHERE r.rolname IN
  ('eaag_s03_identity','eaag_fp005_management','eaag_fp005_operator')
  AND has_function_privilege(r.oid,'audit.iam_p01_activity(text,text,text)','EXECUTE'))
 OR NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='audit.iam_p01_activity(text,text,text)'::regprocedure
  AND r.rolname='eaag_s06_audit_writer' AND p.prosecdef
  AND p.proconfig @> ARRAY['search_path=pg_catalog'])
 OR NOT EXISTS(SELECT 1 FROM pg_policy p WHERE p.polrelid='audit.events'::regclass
  AND p.polname='iam_p01_platform_writer_insert_v2' AND p.polcmd='a'
  AND p.polpermissive AND p.polroles=ARRAY[
   (SELECT oid FROM pg_roles WHERE rolname='eaag_s06_audit_writer')])
 THEN
  RAISE EXCEPTION 'IAM permission successor envelope mismatch' USING ERRCODE='42501';
 END IF;
END $postconditions$;
-- The caller owns the ledger transition and transaction; no COMMIT here.
