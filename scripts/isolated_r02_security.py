"""Shared read-only R02 structural security assertions, no effects on import."""
from sqlalchemy import text

from acc01_org_ux_r02_upgrade import envelope
from isolated_validation import require


def verify_security(connection):
    envelope(connection)
    for signature, owner in (
        ("organization.acc01_principal_discovery(text,text,text,integer,integer)",
         "eaag_s051_organization_read"),
        ("identity.acc01_active_human_summary(text)", "eaag_s051_identity_read"),
    ):
        row = connection.execute(text("""
            SELECT r.rolname,p.prosecdef,p.proconfig
            FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
            WHERE p.oid=to_regprocedure(:signature)
        """), {"signature": signature}).one()
        require(tuple(row) == (owner, True, ["search_path=pg_catalog"]), "function-ownership")
    require(connection.exec_driver_sql("""
        SELECT bool_and(c.relrowsecurity AND c.relforcerowsecurity)
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE (n.nspname,c.relname) IN (
          ('organization','organizations'),('organization','organization_memberships'),
          ('governance','assignments'),('governance','roles'),('governance','role_permissions'))
    """).scalar_one() is True, "rls-envelope")
    require(connection.exec_driver_sql("""
        SELECT count(*) >= 1 AND bool_and(t.tgenabled IN ('O','A'))
        FROM pg_trigger t WHERE NOT t.tgisinternal
        AND t.tgfoid='governance.coordinated_writer_guard()'::regprocedure
    """).scalar_one() is True, "writer-trigger-envelope")
