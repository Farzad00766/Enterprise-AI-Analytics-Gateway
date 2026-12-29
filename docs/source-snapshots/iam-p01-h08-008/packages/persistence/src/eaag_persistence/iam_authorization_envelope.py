"""Catalog-only IAM 008 readiness, never an authorization decision."""
from eaag_domain.errors import AuthorizationDenied


def verify_iam_authorization_envelope(connection):
    ready = connection.exec_driver_sql("""
        SELECT
        has_function_privilege('eaag_s02_owner','organization.valid_identifier(text)','EXECUTE')
        AND NOT EXISTS(
          SELECT 1 FROM pg_roles WHERE rolname IN
          ('eaag_s02_owner','eaag_s041_identity_cap','eaag_s03_identity')
          AND NOT has_function_privilege(oid,'organization.valid_timezone(text)'::regprocedure,'EXECUTE'))
        AND EXISTS(SELECT 1 FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner
          WHERE c.oid=to_regclass('audit.iam_p01_integrity_fences')
          AND c.relrowsecurity AND c.relforcerowsecurity AND r.rolname='eaag_s06_audit_delivery')
        AND EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='audit.integrity_blocks'::regclass
          AND tgname='iam_p01_integrity_block_fence' AND tgenabled='O'
          AND tgfoid='audit.iam_p01_integrity_block_fence()'::regprocedure
          AND tgtype=31 AND NOT tgisinternal AND tgqual IS NULL AND tgnargs=0)
        AND EXISTS(SELECT 1 FROM pg_class WHERE oid='audit.integrity_blocks'::regclass
          AND relrowsecurity AND relforcerowsecurity)
        AND (SELECT count(*)=1 AND bool_and(polname='integrity_block_read'
          AND polcmd='r' AND polpermissive
          AND polroles=ARRAY[(SELECT oid FROM pg_roles WHERE rolname='eaag_s06_audit_delivery')]
          AND regexp_replace(pg_get_expr(polqual,polrelid),
            '[[:space:]()]|::text','','g')=
              $scope$organization_id=nullifcurrent_setting'eaag.organization_id',true,''$scope$)
          FROM pg_policy WHERE polrelid='audit.integrity_blocks'::regclass
          AND polcmd IN ('r','*') AND
            (0=ANY(polroles) OR (SELECT oid FROM pg_roles
              WHERE rolname='eaag_s06_audit_delivery')=ANY(polroles)))
        AND (SELECT count(*)=1 AND bool_and(polname='iam_p01_fence_scope'
          AND polcmd='*' AND polpermissive
          AND polroles=ARRAY[(SELECT oid FROM pg_roles WHERE rolname='eaag_s06_audit_delivery')]
          AND regexp_replace(pg_get_expr(polqual,polrelid),
            '[[:space:]()]|::text','','g')=
              $scope$organization_id=nullifcurrent_setting'eaag.organization_id',true,''$scope$
          AND pg_get_expr(polwithcheck,polrelid)=pg_get_expr(polqual,polrelid))
          FROM pg_policy WHERE polrelid='audit.iam_p01_integrity_fences'::regclass)
        AND (SELECT count(*)=3 AND bool_and(p.prosecdef
          AND r.rolname='eaag_s06_audit_delivery'
          AND p.proconfig = ARRAY['search_path=pg_catalog']
          AND p.pronargdefaults=0 AND p.provariadic=0 AND p.prokind='f')
          FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN
          ('audit.iam_p01_touch_integrity_fence(text)'::regprocedure,
           'audit.iam_p01_integrity_status_serializable(text)'::regprocedure,
           'audit.iam_p01_integrity_block_fence()'::regprocedure))
        AND has_function_privilege('eaag_s06_audit_writer',
          'audit.iam_p01_integrity_status_serializable(text)','EXECUTE')
        AND has_function_privilege('eaag_s06_audit_writer',
          'audit.workspace_owned(text,text)','EXECUTE')
        AND NOT has_table_privilege('eaag_s06_audit_writer','organization.workspaces','SELECT')
        AND NOT has_any_column_privilege('eaag_s06_audit_writer','organization.workspaces','SELECT')
        AND NOT has_schema_privilege('eaag_s06_audit_delivery','audit','CREATE')
        AND NOT EXISTS(SELECT 1 FROM pg_roles r CROSS JOIN pg_class c
          WHERE r.rolname IN ('eaag_s03_identity','eaag_fp005_management','eaag_fp005_operator',
                              'eaag_s06_audit_writer')
          AND c.oid='audit.iam_p01_integrity_fences'::regclass
          AND (has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE')
               OR has_any_column_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE')))
        AND NOT EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL
          aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid IN ('organization.valid_identifier(text)'::regprocedure,
                         'organization.valid_timezone(text)'::regprocedure,
                         'audit.iam_p01_touch_integrity_fence(text)'::regprocedure,
                         'audit.iam_p01_integrity_status_serializable(text)'::regprocedure,
                         'audit.iam_p01_integrity_block_fence()'::regprocedure)
          AND a.grantee=0 AND a.privilege_type='EXECUTE')
        AND NOT EXISTS(SELECT 1 FROM pg_roles r WHERE r.rolname IN
          ('eaag_s03_identity','eaag_fp005_management','eaag_fp005_operator')
          AND (has_function_privilege(r.oid,
               'audit.iam_p01_integrity_status_serializable(text)'::regprocedure,'EXECUTE')
            OR has_function_privilege(r.oid,
               'audit.iam_p01_touch_integrity_fence(text)'::regprocedure,'EXECUTE')))
        AND NOT EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL
          aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid IN ('audit.iam_p01_touch_integrity_fence(text)'::regprocedure,
                         'audit.iam_p01_integrity_status_serializable(text)'::regprocedure,
                         'audit.iam_p01_integrity_block_fence()'::regprocedure)
          AND a.grantee<>p.proowner
          AND NOT (p.oid='audit.iam_p01_integrity_status_serializable(text)'::regprocedure
            AND a.grantee=(SELECT oid FROM pg_roles WHERE rolname='eaag_s06_audit_writer')
            AND a.privilege_type='EXECUTE' AND NOT a.is_grantable))
        AND NOT EXISTS(SELECT 1 FROM pg_class c CROSS JOIN LATERAL
          aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a
          WHERE c.oid='audit.iam_p01_integrity_fences'::regclass
          AND a.grantee<>c.relowner)
        AND NOT EXISTS(SELECT 1 FROM pg_roles r WHERE r.rolname IN
          ('eaag_s02_owner','eaag_s06_audit_writer','eaag_s06_audit_delivery',
           'eaag_s06_audit_reader','eaag_s051_organization_read','eaag_s041_identity_cap',
           'eaag_s041_governance_cap','eaag_s051_governance_read','eaag_s051_identity_read')
          AND (r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolinherit
            OR EXISTS(SELECT 1 FROM pg_auth_members m WHERE m.member=r.oid)))
        AND (SELECT count(*)=2 AND bool_and(NOT p.prosecdef AND p.proisstrict
              AND p.prorettype='boolean'::regtype
              AND p.proowner<>(SELECT oid FROM pg_roles WHERE rolname='eaag_s02_owner'))
          FROM pg_proc p WHERE p.oid IN ('organization.valid_identifier(text)'::regprocedure,
                                         'organization.valid_timezone(text)'::regprocedure))
        AND (SELECT count(*)=2 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
          WHERE n.nspname='organization' AND p.proname IN ('valid_identifier','valid_timezone'))
    """).scalar_one()
    if ready is not True:
        raise AuthorizationDenied("IAM 008 authorization envelope unavailable")
