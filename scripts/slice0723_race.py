"""Bounded test-only facts for the existing Attribution race."""

from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from time import monotonic

from audit_lease_harness import HarnessFailure, poll
from eaag_application.audit.ports import AdmissionStatus
from slice051_diagnostics import exception_facts, phase
from sqlalchemy import text

TEST = (
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_committed_latch_wins_independent_protected_admission_race"
)
BOUNDARIES = {
    "seed",
    "latch",
    "submission",
    "worker",
    "worker-append",
    "worker-readback",
    "observer",
    "observer-query",
    "poll",
    "dispatch",
    "durable-latch",
    "worker-result",
    "blocked-assertion",
    "candidate-absence",
    "unrelated-scope",
}
OUTCOMES = {"entered", "completed", "error", "timeout"}
BOOLEAN_FACTS = {
    "latchReasonMatches",
    "participantsIdentified",
    "waitVisible",
    "expectedAdvisoryLock",
    "exactBlockingRelationship",
    # Monotonic ever-observed facts, never overwritten down to False by a later sample.
    "legacyWaitObserved",
    "exactBlockingObserved",
    "advisoryKeyObserved",
    "waitVisibleObserved",
}
ENUM_FACTS = {
    "dispatchOutcome": {"committed", "rolled-back", "unknown"},
    "admissionStatus": {status.value for status in AdmissionStatus},
    "observationOutcome": {"completed", "timeout", "query-error", "exact-observation-rejected"},
}
COUNT_FACTS = {
    "pollElapsedMs": (0, 60000),
}
SAMPLE_LIMIT = 32
SOURCE_FILES = {
    "tests/integration/secrets/test_secret_attribution_postgresql.py",
    "scripts/slice0723_race.py",
    "packages/persistence/src/eaag_persistence/audit.py",
    "packages/persistence/src/eaag_persistence/repositories.py",
}
_active = ContextVar("slice0723_race", default=None)


class ObservationUnavailable(Exception):
    """The approved observer did not establish the required blocking edge."""


class RaceDiagnostics:
    def __init__(self):
        self.lock = Lock()
        self.events = []
        self.facts = {}
        self.errors = []
        self.samples = []
        self.sample_count = 0
        self.exact_witness = None
        self.terminal_witness = None

    @contextmanager
    def activate(self):
        token = _active.set(self)
        try:
            yield
        finally:
            _active.reset(token)

    def record(self, name, outcome, error=None):
        if name not in BOUNDARIES or outcome not in OUTCOMES:
            raise ValueError("unapproved-race-boundary")
        event = {"boundary": name, "outcome": outcome}
        if error is not None:
            event["exception"] = classify(error)
        with self.lock:
            if len(self.events) < 48:
                self.events.append(event)

    def fact(self, name, value):
        valid = (
            name in BOOLEAN_FACTS
            and type(value) is bool
            or name in ENUM_FACTS
            and type(value) is str
            and value in ENUM_FACTS[name]
        )
        if not valid:
            raise ValueError("unapproved-race-fact")
        with self.lock:
            self.facts[name] = value

    def count(self, name, value):
        lower, upper = COUNT_FACTS[name]
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError("unapproved-race-count")
        with self.lock:
            self.facts[name] = value

    def sample(self, legacy, identified, visible, key_matches, blocking):
        if not all(
            type(value) is bool for value in (legacy, identified, visible, key_matches, blocking)
        ):
            raise ValueError("unapproved-race-sample")
        with self.lock:
            self.sample_count += 1
            ordinal = self.sample_count
            if len(self.samples) < SAMPLE_LIMIT:
                self.samples.append(
                    {
                        "legacyWait": legacy,
                        "participantsIdentified": identified,
                        "waitVisible": visible,
                        "advisoryKey": key_matches,
                        "exactBlocking": blocking,
                    }
                )
            witness = {
                "ordinal": ordinal,
                "legacyWait": legacy,
                "participantsIdentified": identified,
                "waitVisible": visible,
                "advisoryKey": key_matches,
                "exactBlocking": blocking,
            }
            self.terminal_witness = witness
            # First correlated sample in which the exact participants, advisory-lock identity
            # and exact blocking relationship are simultaneously established, regardless of the
            # legacy predicate. A witness is one actual query's result, never synthesized.
            if self.exact_witness is None and identified and key_matches and blocking:
                self.exact_witness = witness
        # Monotonic ever-observed facts: independent positive samples are never combined into
        # a fabricated exact observation; the per-sample correlation remains in ``samples``.
        for name, value in (
            ("legacyWaitObserved", legacy),
            ("exactBlockingObserved", blocking),
            ("advisoryKeyObserved", key_matches),
            ("waitVisibleObserved", visible),
        ):
            if value:
                self.fact(name, True)

    def test_error(self, test, err):
        if test.id() == TEST and len(self.errors) < 4:
            self.errors.append({**classify(err[1]), "phase": phase(err[2])})

    def snapshot(self):
        with self.lock:
            return {
                "testIdentifier": TEST,
                "events": list(self.events),
                "facts": dict(self.facts),
                "samples": list(self.samples),
                "sampleCount": self.sample_count,
                "exactWitness": self.exact_witness,
                "terminalWitness": self.terminal_witness,
                "testErrors": list(self.errors),
            }


def classify(error):
    result = exception_facts(error)
    result["sourceFrames"] = [
        frame for frame in result["sourceFrames"] if frame["module"] in SOURCE_FILES
    ]
    del result["capabilities"]
    if type(error) in {HarnessFailure, ObservationUnavailable, TimeoutError}:
        category = {
            HarnessFailure: "observation-timeout",
            ObservationUnavailable: "exact-observation-unavailable",
            TimeoutError: "worker-result-timeout",
        }[type(error)]
        result.update(exceptionClass=type(error).__name__, category=category)
    return result


def reporting(method, *args):
    collector = _active.get()
    if collector is not None:
        try:
            getattr(collector, method)(*args)
        except Exception:
            # A diagnostic failure cannot replace the original test exception.
            pass


@contextmanager
def boundary(name):
    reporting("record", name, "entered")
    try:
        yield
    except Exception as error:
        outcome = "timeout" if name == "poll" and type(error) is HarnessFailure else "error"
        reporting("record", name, outcome, error)
        raise
    else:
        reporting("record", name, "completed")


@contextmanager
def preserve_primary(context):
    primary = None
    try:
        with context as value:
            try:
                yield value
            except Exception as error:
                primary = error
                raise
    except Exception as error:
        if primary is not None and primary is not error:
            raise primary.with_traceback(primary.__traceback__) from None
        raise


@contextmanager
def dispatch_transaction(transaction):
    primary = None
    with boundary("dispatch"):
        try:
            with transaction as writer:
                try:
                    yield writer
                except Exception as error:
                    primary = error
                    raise
        except Exception as error:
            if primary is not None and primary is not error:
                reporting("record", "dispatch", "error", error)
                reporting("fact", "dispatchOutcome", "unknown")
                raise primary.with_traceback(primary.__traceback__) from None
            reporting("fact", "dispatchOutcome", "rolled-back" if primary else "unknown")
            raise
        else:
            reporting("fact", "dispatchOutcome", "committed")


def admission_worker(action):
    collector = _active.get()

    def run():
        # Executor threads do not inherit ContextVars. Reset after the bound invocation.
        token = _active.set(collector)
        try:
            with boundary("worker"):
                status = action()
                if isinstance(status, AdmissionStatus):
                    reporting("fact", "admissionStatus", status.value)
                return status
        finally:
            _active.reset(token)

    return run


# pg_locks stores the bigint advisory key as two unsigned 32-bit words. Match
# both words, current database, object sub-ID, lock mode and actual PID edge.
OBSERVATION = text("""
WITH key AS (SELECT hashtextextended(:org,6061) AS id),
locks AS (
    SELECT l.pid,l.granted FROM pg_locks l CROSS JOIN key
    WHERE l.locktype='advisory' AND l.mode='ExclusiveLock' AND l.objsubid=1
      AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
      AND l.classid::bigint=((key.id >> 32) & 4294967295)
      AND l.objid::bigint=(key.id & 4294967295)
      AND l.pid IN (:holder,:waiter)
)
SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE usename='eaag_s06_audit'
              AND wait_event_type='Lock' AND wait_event='advisory'),
       EXISTS(SELECT 1 FROM pg_stat_activity WHERE pid=:waiter
              AND usename='eaag_s06_audit' AND wait_event_type IS NOT NULL),
       EXISTS(SELECT 1 FROM locks WHERE pid=:holder AND granted)
         AND EXISTS(SELECT 1 FROM locks WHERE pid=:waiter AND NOT granted),
       coalesce(:holder=ANY(pg_blocking_pids(CAST(:waiter AS integer))),false)
""")


def observe(observer, holder, worker_pid, organization):
    started = monotonic()

    def check():
        waiter = worker_pid()
        identified = type(waiter) is int and waiter > 0 and waiter != holder
        try:
            with preserve_primary(observer.begin()):
                observer.execute(text("SET TRANSACTION READ ONLY"))
                observer.execute(text("SET LOCAL statement_timeout='800ms'"))
                legacy, visible, key_matches, blocking = observer.execute(
                    OBSERVATION, {"holder": holder, "waiter": waiter, "org": organization}
                ).one()
        except Exception as error:
            reporting("record", "observer-query", "error", error)
            raise
        # Bounded per-sample correlated evidence plus monotonic ever-observed facts.
        reporting("sample", legacy, identified, visible, key_matches, blocking)
        for name, fact in (
            ("participantsIdentified", identified),
            ("waitVisible", visible),
            ("expectedAdvisoryLock", key_matches),
            ("exactBlockingRelationship", blocking),
        ):
            reporting("fact", name, fact)
        # Completion is the positively established exact blocking relationship: distinct
        # identified participants, the expected advisory-lock identity, and the exact holder in
        # the waiter's pg_blocking_pids result. The legacy pg_stat_activity predicate and wait
        # visibility are diagnostic observations only, never mandatory completion conditions.
        exact = identified and key_matches and blocking
        return (identified, key_matches, blocking) if exact else None

    def elapsed():
        return min(int((monotonic() - started) * 1000), 60000)

    with boundary("poll"):
        try:
            observed = poll(check)
        except HarnessFailure:
            reporting("fact", "observationOutcome", "timeout")
            reporting("count", "pollElapsedMs", elapsed())
            raise
        except Exception:
            reporting("fact", "observationOutcome", "query-error")
            reporting("count", "pollElapsedMs", elapsed())
            raise
        reporting("count", "pollElapsedMs", elapsed())
        # The completion sample simultaneously established distinct participants, the expected
        # advisory key and the exact blocking relationship. A defensive re-check; poll only
        # returns the exact tuple.
        exact = all(observed)
        reporting(
            "fact",
            "observationOutcome",
            "completed" if exact else "exact-observation-rejected",
        )
        if not exact:
            raise ObservationUnavailable()
