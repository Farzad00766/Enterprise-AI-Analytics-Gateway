"""Additional database defense for exact workspace-role binding and revoke-only lifecycle."""

from alembic import op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s04_003"
down_revision = "s04_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().execute(
        text("""
CREATE FUNCTION governance.assignment_scope_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE role_workspace varchar(128);
BEGIN
 SELECT workspace_id INTO role_workspace FROM governance.roles
  WHERE organization_id=NEW.organization_id AND role_id=NEW.role_id AND scope_type=NEW.scope_type;
 IF NOT FOUND OR role_workspace IS DISTINCT FROM NEW.workspace_id THEN
  RAISE EXCEPTION 'incompatible role assignment scope' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER assignment_scope BEFORE INSERT OR UPDATE ON governance.assignments
 FOR EACH ROW EXECUTE FUNCTION governance.assignment_scope_guard();
CREATE FUNCTION governance.no_reactivation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.status='revoked' AND NEW.status<>'revoked' THEN
  RAISE EXCEPTION 'reactivation unsupported' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER org_member_no_restore BEFORE UPDATE ON organization.organization_memberships
 FOR EACH ROW EXECUTE FUNCTION governance.no_reactivation();
CREATE TRIGGER workspace_member_no_restore BEFORE UPDATE ON organization.workspace_memberships
 FOR EACH ROW EXECUTE FUNCTION governance.no_reactivation();
CREATE TRIGGER assignment_no_restore BEFORE UPDATE ON governance.assignments
 FOR EACH ROW EXECUTE FUNCTION governance.no_reactivation();
REVOKE ALL ON FUNCTION governance.assignment_scope_guard() FROM PUBLIC;
REVOKE ALL ON FUNCTION governance.no_reactivation() FROM PUBLIC;
""")
    )


def downgrade() -> None:
    raise AuthorizationDenied("Integrity rollback disabled")
