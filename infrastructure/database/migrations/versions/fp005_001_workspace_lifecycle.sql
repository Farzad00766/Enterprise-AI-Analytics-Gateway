-- Necessary additive lifecycle value; no existing data/settings/ownership rewritten.
-- Exact lineage: s072_001 -> fp005_000 -> fp005_001. Not a runtime capability grant.
-- The guarded Python migration must positively identify a new FP005 target.
ALTER TABLE organization.workspaces DROP CONSTRAINT workspace_status;
ALTER TABLE organization.workspaces ADD CONSTRAINT workspace_status
 CHECK (status IN ('active', 'suspended', 'archived'));
-- Existing FORCE RLS, ownership immutability and revision constraints stay intact.
