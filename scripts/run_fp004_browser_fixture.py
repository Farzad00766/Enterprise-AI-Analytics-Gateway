"""Explicit authorized synthetic browser fixture; password arrives on stdin, never argv.

Not a public bootstrap route or a default runtime identity. No credentials printed
or persisted. Uses the real existing arm/bootstrap/hash/session services.
"""

import sys

from eaag_control_plane.identity_runtime import create_identity_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.identity import SecretText
from eaag_domain.values import ResourceName
from eaag_identity_adapters.controlled import operator_channel


def main():
    if sys.stdin.isatty():
        raise SystemExit("Use the interactive product bootstrap instead")
    password = sys.stdin.readline().rstrip("\r\n")
    if not password:
        raise SystemExit("Explicit synthetic fixture input required")
    app = create_identity_app(RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT))
    with operator_channel():
        capability = app.service.arm("bootstrap")
        app.service.bootstrap(
            capability, "synthetic-browser", ResourceName("Synthetic Browser Account"),
            SecretText(password),
        )
    password = ""
    import uvicorn

    uvicorn.run(
        app, host="127.0.0.1", port=8765, loop="asyncio", http="h11", ws="none",
        lifespan="on", workers=1, proxy_headers=False, access_log=False,
        server_header=False, limit_concurrency=32, timeout_keep_alive=5,
        timeout_graceful_shutdown=10, h11_max_incomplete_event_size=16384,
    )


if __name__ == "__main__":
    main()
