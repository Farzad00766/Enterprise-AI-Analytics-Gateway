-- No event/outbox row or digest is modified. Extend only the platform history
-- capability with fail-closed validation of its mandatory local outbox obligation.
GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_writer;
SET LOCAL ROLE eaag_s06_audit_writer;
CREATE OR REPLACE FUNCTION audit.fp004_platform_history()
RETURNS SETOF audit.events LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF session_user<>'eaag_s03_identity' OR current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'platform audit capability denied' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(310016);
 IF (SELECT count(*) FROM audit.events WHERE scope_type='platform')>4096 THEN
  RAISE EXCEPTION 'platform audit history capacity' USING ERRCODE='53000';
 END IF;
 IF EXISTS(SELECT 1 FROM audit.events e LEFT JOIN audit.outbox o USING(audit_event_id)
  WHERE e.scope_type='platform' AND (o.audit_event_id IS NULL
   OR o.delivery_state<>'pending' OR o.attempts<>0 OR o.claim_id IS NOT NULL)) THEN
  RAISE EXCEPTION 'platform audit outbox integrity unavailable' USING ERRCODE='23514';
 END IF;
 RETURN QUERY SELECT * FROM audit.events WHERE scope_type='platform'
 AND organization_id IS NULL ORDER BY sequence;
END $$;
RESET ROLE;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_writer;
