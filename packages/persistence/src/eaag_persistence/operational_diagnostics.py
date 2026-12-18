"""S05 bounded stdlib logging adapter, no configuration/handlers/database effects."""

import logging

from eaag_application.audit.operation_ports import OperationalDiagnostic
from eaag_domain.errors import InvalidValue

LOGGER_NAME = "eaag.audit.operations"
MESSAGE_TEMPLATE = "Mandatory Audit operational diagnostic"


class LoggingOperationalDiagnostics:
    def report(self, diagnostic: OperationalDiagnostic) -> None:
        if type(diagnostic) is not OperationalDiagnostic:
            raise InvalidValue("Typed operational diagnostic required")
        diagnostic.__post_init__()
        logging.getLogger(LOGGER_NAME).error(
            MESSAGE_TEMPLATE,
            extra={
                "diagnostic_code": diagnostic.code.value,
                "correlation_id": diagnostic.correlation_id,
            },
            exc_info=None,
            stack_info=False,
        )
