"""User-operated, read-only Slice 06.4 preservation review. No database access on import.
Run outside the repository. No dependency installation, fixture creation, migration, or Git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
FINAL_SHA = 'ce37dd5cd1efedb873d0b15bd3f31066dd36028c259d0fc205f503e18c84cc10'
MIG_SHA = 'ebfd7b483deb3ba9dd68390a8610bfdb1a96834af5a2104138e80a5ed6b02557'
BOUNDARY_SHA = '7e23ab6d7029bd1baba9e6d33c5d83863cc697d8bd687268e8432b75eee17639'
STAGES = ('mig01', 'int01', 'audit01', 'pg01', 'all01')
BLOCK_COUNTS = (0, 11, 22, 33, 45)
BOUND = 100000
AUDIT_QUERIES = {
    'audit.events': 'SELECT to_jsonb(t),t.sequence FROM audit.events t',
    'audit.outbox': 'SELECT to_jsonb(t),e.sequence FROM audit.outbox t LEFT JOIN audit.events e ON e.audit_event_id=t.audit_event_id',
    'audit.claim_ids': 'SELECT to_jsonb(t),e.sequence FROM audit.claim_ids t LEFT JOIN audit.events e ON e.audit_event_id=t.audit_event_id',
    's06_test.mutations': 'SELECT to_jsonb(t),e.sequence FROM s06_test.mutations t LEFT JOIN audit.events e ON e.audit_event_id=t.operation_id AND e.organization_id=t.organization_id',
}
ORG_QUERIES = {
    'organization.organizations': 'SELECT to_jsonb(t),t.organization_id FROM organization.organizations t',
    'organization.workspaces': 'SELECT to_jsonb(t),t.organization_id FROM organization.workspaces t',
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def aggregate(payloads) -> dict:
    # Exactly the existing audit_validation.snapshot row-hashing algorithm.
    hashes = [digest(json.dumps(p, sort_keys=True, default=str).encode()) for p in payloads]
    if len(hashes) > BOUND:
        raise ValueError('snapshot-capacity-exceeded')
    return {'count': len(hashes), 'sha256': digest(''.join(sorted(hashes)).encode())}


def projection(rows) -> dict:
    # Same ordering/serialization as seed_projection. Caller retains DB ORDER BY.
    return {'count': len(rows), 'sha256': digest(json.dumps(rows, default=str).encode())}


def fixture_run(org: str) -> int | None:
    m = re.match(r'^(?:org-r|other-r|access-|foreign-|coord-)([0-9]+)-', org)
    return int(m.group(1)) if m else None


def checks_for_rows(rows, stages, predicate):
    results = {}
    for tag, state in stages.items():
        selected = aggregate(p for p, marker in rows if predicate(tag, state, marker))
        results[tag] = selected
    return results


def self_test():
    assert aggregate([]) == {'count': 0, 'sha256': hashlib.sha256(b'').hexdigest()}
    a = {'sequence': 1, 'a': 'old'}
    b = {'sequence': 2, 'a': 'new'}
    assert aggregate([a,b]) == aggregate([b,a])
    assert aggregate([a]) != aggregate([{'sequence': 1, 'a': 'altered'}])
    assert aggregate([a,a]) != aggregate([a])
    for prefix in ('org-r', 'other-r', 'access-', 'foreign-', 'coord-'):
        assert fixture_run(prefix+'123-example') == 123
    assert fixture_run('af64-1234') is None
    assert fixture_run('org-r123x-example') is None
    states = {'mig01': {'sequence': [1, True]}, 'all01': {'sequence': [2, True]}}
    got = checks_for_rows([(a,1),(b,2)], states, lambda _,s,m: m<=s['sequence'][0])
    assert got == {'mig01':aggregate([a]), 'all01':aggregate([a,b])}
    assert projection([])['sha256'] == '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945'
    print('OFFLINE PURE CHECKS: PASSED (no database connection)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--authorize-read-only', action='store_true')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        if args.repo or args.output or args.authorize_read_only:
            parser.error('self-test must run alone')
        self_test()
        return 0
    if not args.repo or not args.output or not args.authorize_read_only:
        parser.error('explicit repository, external output and read-only authorization required')
    root, output = args.repo.resolve(), args.output.resolve()
    if output.is_relative_to(root) or output.exists() or not output.parent.is_dir() or output.suffix != '.json':
        parser.error('choose a new JSON path outside the repository in an existing directory')
    sys.path[:0] = [str(root / p) for p in (
        'scripts','packages/domain/src','packages/application/src','packages/persistence/src',
        'packages/identity-adapters/src','packages/policy-engine/src','apps/control-plane/src',
    )]
    from audit_lease_evidence import decode_json, publish_json, reserve
    from run_slice064_migration import evidence, read_reviewed, evidence_path
    from audit_integrity_inspection import inspect_candidate, historical
    from audit_validation import ROOT, STATE, load_config
    from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase
    from sqlalchemy import text
    if ROOT.resolve() != root:
        parser.error('imported repository differs from selected target')

    report = {'scope':'isolated synthetic fixture endpoint preservation; not production or transient-history proof',
              'passed':False, 'migrationExecuted':False, 'fixturesCreated':False,
              'postgresqlTestsExecuted':False, 'databaseWritesAuthorized':False,
              'toolSha256':digest(Path(__file__).read_bytes()), 'phase':'evidence-review'}
    with reserve(output):
        try:
            pre, current, binding, off, all_ids = evidence()
            if len(current)!=212 or len(off)!=604 or len(all_ids)!=803 or len(binding)!=14:
                raise ValueError('unexpected-reviewed-population')
            if digest(evidence_path('ver03').read_bytes())!=FINAL_SHA or digest(evidence_path('mig01').read_bytes())!=MIG_SHA:
                raise ValueError('unexpected-final-evidence-bytes')
            final = read_reviewed('ver03','verify-after',current,binding,off,all_ids,pre)['after']
            stages = {tag: decode_json(evidence_path(tag).read_bytes())['after'] for tag in STAGES}
            if final != stages['all01'] or final['sequence'] != [9681,True] or final['security']['boundarySha256']!=BOUNDARY_SHA:
                raise ValueError('unexpected-final-boundary')
            if stages['mig01']['sequence']!=[6359,True] or stages['mig01']['snapshot'] != {**historical()['snapshot'], 'audit.integrity_blocks':stages['mig01']['snapshot']['audit.integrity_blocks']}:
                raise ValueError('unexpected-historical-baseline')
            if [s['snapshot']['audit.integrity_blocks']['count'] for s in stages.values()]!=list(BLOCK_COUNTS):
                raise ValueError('unexpected-block-inventory')
            report.update(finalEvidenceSha256=FINAL_SHA,migrationEvidenceSha256=MIG_SHA,
                          sourcesVerified=len(current), historicalBindingHashesVerified=len(binding),
                          historicalEvidenceVerified=190, previousMigrationArtifactsVerified=19,
                          finalState= {'revision':final['revision'],'sequence':final['sequence'],
                                       'securityBoundarySha256':BOUNDARY_SHA})
            # This counter is a candidate partition selector, not trusted evidence of row identity.
            # Exact historical multiset hashes, independently pinned, are the acceptance oracle.
            counter = int((STATE/'run-counter').read_text().strip())
            if counter<4:
                raise ValueError('unexpected-fixture-counter')
            run_at = dict(zip(STAGES[1:], range(counter-3,counter+1), strict=True))
            run_at['mig01']=counter-4
            later_runs = {tag: {r for r in range(counter-3,counter+1) if r>run_at[tag]} for tag in STAGES}
            config = TestDatabase(load_config()['migrator'], MARKER)
            if config.parsed().port!=55432 or config.parsed().username!='eaag_s02_migrator':
                raise ValueError('unexpected-disposable-target')
            engine=config.engine()
            report['phase']='read-only-preservation'
            def begin(c):
                c.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'))
                c.execute(text("SET LOCAL lock_timeout='5s'"))
                c.execute(text("SET LOCAL statement_timeout='60s'"))
                identity=c.execute(text("SELECT current_database(), session_user, current_user, shobj_description(oid, 'pg_database') FROM pg_database WHERE datname=current_database()")).one()
                if tuple(identity)!=(DATABASE,'eaag_s02_migrator','eaag_s02_migrator',MARKER):
                    raise ValueError('unexpected-disposable-identity')
                if int(c.execute(text('SHOW server_version_num')).scalar_one())//10000!=17:
                    raise ValueError('unexpected-postgresql-major')
            try:
                with engine.connect() as c:
                    begin(c)
                    before=inspect_candidate(c)
                    if before!=final:
                        raise ValueError('live-state-differs-from-ver03')
                    report['beforeMatchesFinal']=True
                    findings={}
                    def collect(sql):
                        rows=list(c.execute(text(sql+' LIMIT 100001')))
                        if len(rows)>BOUND:
                            raise ValueError('snapshot-capacity-exceeded')
                        return rows
                    for name,sql in AUDIT_QUERIES.items():
                        rows=collect(sql)
                        unlinked=sum(marker is None for _,marker in rows)
                        selected=checks_for_rows(rows,stages,lambda _,s,m:m is not None and m<=s['sequence'][0])
                        findings[name]={'unlinkedRows':unlinked,'stages':{tag:{'expected':s['snapshot'][name], 'actual':selected[tag], 'matches':selected[tag]==s['snapshot'][name]} for tag,s in stages.items()}}
                    for name,sql in ORG_QUERIES.items():
                        rows=collect(sql)
                        selected=checks_for_rows(rows,stages,lambda tag,_,org:fixture_run(org) not in later_runs[tag])
                        findings[name]={'selector':'reviewed fixture grammar and local run-counter candidate; exact prior digest required','stages':{tag:{'expected':s['snapshot'][name], 'actual':selected[tag], 'matches':selected[tag]==s['snapshot'][name]} for tag,s in stages.items()}}
                    # No IDs or payloads are exported. The query also checks referential
                    # identity and finds the first event in each blocked scope.
                    blocks=collect('SELECT to_jsonb(b), b.organization_id,b.audit_event_id,b.event_sequence,b.reason_code,e.sequence,e.organization_id,(SELECT min(x.sequence) FROM audit.events x WHERE x.organization_id=b.organization_id) FROM audit.integrity_blocks b LEFT JOIN audit.events e ON e.audit_event_id=b.audit_event_id ORDER BY b.organization_id')
                    block_results={}
                    previous=0
                    for tag,s in stages.items():
                        upper=s['sequence'][0]
                        selected=[row for row in blocks if row[3]<=upper]
                        added=[row for row in selected if row[3]>previous]
                        agg=aggregate(row[0] for row in selected)
                        projected=projection([[row[1],row[2],row[3],row[4]] for row in selected])
                        valid=sum(bool(re.fullmatch(r'af64-[0-9a-f]{32}',row[1])) and row[3]==row[5] and row[1]==row[6] and row[7] is not None and previous<row[7]<=row[3] for row in added)
                        block_results[tag]={'count':len(selected),'newBlocks':len(added),'freshFixtureScopeAndLinkedEventCount':valid,
                            'snapshotMatches':agg==s['snapshot']['audit.integrity_blocks'],
                            'projectionMatches':projected==s['integrityBlockProjection'],
                            'allNewBlocksInFreshFixtureScopes':valid==len(added)}
                        previous=upper
                    report['historicalSubsets']=findings
                    report['integrityBlocksBySequenceWindow']=block_results
                    report['unchangedTableEndpoints']=[name for name,value in stages['mig01']['snapshot'].items() if name!='audit.integrity_blocks' and value==final['snapshot'][name]]
                    report['resetFixtureTable']={'table':'s04_test.audit_intents','before':stages['mig01']['snapshot']['s04_test.audit_intents'],'after':final['snapshot']['s04_test.audit_intents'],'source':'tests/integration/access/test_access_postgresql.py:setUp','preservationClaim':False,'reason':'explicit synthetic fixture TRUNCATE/repopulation'}
                    report['withinTransactionStatePreserved']=inspect_candidate(c)==before
                with engine.connect() as c:
                    begin(c)
                    report['independentAfterMatchesFinal']=inspect_candidate(c)==final
            finally:
                engine.dispose()
            report['allHistoricalSubsetHashesMatched']=all(all(x['matches'] for x in f['stages'].values()) and f.get('unlinkedRows',0)==0 for f in findings.values())
            report['allBlockChecksMatched']=all(x['snapshotMatches'] and x['projectionMatches'] and x['allNewBlocksInFreshFixtureScopes'] for x in block_results.values()) and len(blocks)==45
            report['passed']=bool(report['allHistoricalSubsetHashesMatched'] and report['allBlockChecksMatched'] and report['withinTransactionStatePreserved'] and report['independentAfterMatchesFinal'])
            report['phase']='completed' if report['passed'] else 'preservation-check-mismatch'
        except Exception as exc:
            # Never include DB URL, arbitrary exception messages, query parameters, or row content.
            report['failureType']=type(exc).__name__
            if isinstance(exc, ValueError) and len(exc.args)==1 and isinstance(exc.args[0],str) and re.fullmatch(r'[a-z0-9-]{1,100}',exc.args[0]):
                report['failureCode']=exc.args[0]
        publish_json(output,report)
    print(json.dumps({k:report.get(k) for k in ('passed','phase','beforeMatchesFinal','allHistoricalSubsetHashesMatched','allBlockChecksMatched','withinTransactionStatePreserved','independentAfterMatchesFinal','failureType','failureCode')}))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    sys.exit(main())
