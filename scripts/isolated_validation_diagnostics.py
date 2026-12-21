"""Source-owned diagnostics and primary-failure-preserving transaction helpers."""
from contextlib import contextmanager
import re
import sys

from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError

from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from isolated_validation import ValidationRejected


def classify(error, operation, transaction):
    state = safe_sqlstate(error) or "unknown"
    if "source" in operation:
        category = "SOURCE_INTEGRITY_FAILURE"
    elif isinstance(error, (TypeError, AttributeError, KeyError, ValueError)):
        category = "PYTHON_CONTRACT_FAILURE"
    elif isinstance(error, (AuthorizationDenied, ValidationRejected)):
        category = "AUTHORIZATION_FAILURE"
    elif isinstance(error, (InterfaceError, OperationalError)) and (
        state == "unknown" or state.startswith("08")
    ):
        category = "CONNECTIVITY_FAILURE"
    elif isinstance(error, DBAPIError) or state != "unknown":
        category = "POSTGRESQL_FAILURE"
    else:
        category = "VALIDATION_OPERATION_FAILURE"
    if operation.endswith("transaction-commit"):
        category = "TRANSACTION_FAILURE"
    elif "committed-observation" in operation:
        category = "POST_COMMIT_OBSERVATION_FAILURE"
    return {"step": operation, "category": category, "sqlstate": state,
            "transaction": transaction}


class Diagnostics:
    def __init__(self):
        self.operation = "planned"
        self.transaction = "not_started"
        self.primary = None
        self.secondary = []
        self.outcomes = {}

    def step(self, operation):
        if re.fullmatch(r"[a-z][a-z0-9-]{0,100}", operation) is None:
            raise ValueError("Invalid source-owned operation identifier")
        self.operation = operation

    def capture(self, error):
        if self.primary is None:
            self.primary = classify(error, self.operation, self.transaction)
        return self.primary

    def dispose(self, engine):
        active = sys.exc_info()[1]
        if active is not None:
            self.capture(active)
        try:
            engine.dispose()
        except Exception as error:
            if self.primary is None:
                self.capture(error)
                raise
            self.secondary.append("engine-disposal-failed")

    @contextmanager
    def connection(self, engine):
        connection = None
        try:
            connection = engine.connect()
            yield connection
        except Exception as error:
            self.capture(error)
            raise
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception as error:
                    if self.primary is None:
                        self.capture(error)
                        raise
                    self.secondary.append("connection-close-failed")

    @contextmanager
    def begin(self, engine, phase):
        transaction = None
        attempted = False
        self.transaction = "not_started"
        self.step(phase + "-connection-acquire")
        with self.connection(engine) as connection:
            try:
                self.step(phase + "-transaction-begin")
                transaction = connection.begin()
                self.transaction = "active"
                yield connection
                self.step(phase + "-transaction-commit")
                attempted = True
                transaction.commit()
                self.transaction = "committed"
            except Exception as error:
                self.capture(error)
                self.transaction = "indeterminate" if attempted else self.transaction
                if transaction is not None:
                    try:
                        transaction.rollback()
                        if not attempted:
                            self.transaction = "rolled_back"
                    except Exception:
                        self.transaction = "indeterminate"
                        self.secondary.append("transaction-rollback-failed")
                self.primary["transaction"] = self.transaction
                raise
            finally:
                self.outcomes[phase] = self.transaction
