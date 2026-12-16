"""Owned validation process: explicit synthetic bootstrap via stdin, graceful stdin stop.

Not a public endpoint, default account, production host or source of fake auth.
"""

import argparse
import json
import sys
import threading
from datetime import UTC, datetime, timedelta

import uvicorn
from eaag_control_plane.identity_profiles import PostgreSQLTarget
from eaag_control_plane.identity_runtime import create_identity_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.identity import SecretText
from eaag_domain.values import ResourceName
from eaag_identity_adapters.controlled import operator_channel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True, choices=["memory", "postgresql"])
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--credentials")
    args = parser.parse_args()
    class ControlledClock:
        value = datetime.now(UTC)

        def now(self):
            return self.value

    clock = ControlledClock() if args.profile == "memory" else None
    app = create_identity_app(
        RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT, port=args.port),
        persistence_profile=args.profile,
        postgresql_target=PostgreSQLTarget(55484) if args.profile == "postgresql" else None,
        postgresql_credentials=args.credentials,
        clock=clock,
    )
    initial = json.loads(sys.stdin.readline())
    if args.profile == "memory":
        with operator_channel():
            proof = app.service.arm("bootstrap")
            app.service.bootstrap(
                proof, initial["principalId"], ResourceName("Synthetic HTTP Account"),
                SecretText(initial["password"]),
            )
    initial.clear()
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=args.port, loop="asyncio", http="h11", ws="none",
        lifespan="on", access_log=False, proxy_headers=False, server_header=False,
        limit_concurrency=32, timeout_keep_alive=5, timeout_graceful_shutdown=10,
        h11_max_incomplete_event_size=16384,
    ))
    worker = threading.Thread(target=server.run)
    worker.start()
    try:
        for line in sys.stdin:
            if line.strip() == "stop":
                break
            if line.strip() == "expire-memory-session" and clock is not None:
                # Explicit stdin-only validation controller, never an HTTP operation.
                clock.value += timedelta(hours=1)
    finally:
        server.should_exit = True
        worker.join(timeout=15)
        if worker.is_alive():
            raise RuntimeError("Owned controlled shutdown deadline exceeded")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Controlled validation process failed; secret details suppressed.", file=sys.stderr)
        raise SystemExit(1) from None
