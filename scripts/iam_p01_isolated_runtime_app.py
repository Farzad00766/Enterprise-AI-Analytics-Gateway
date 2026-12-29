"""Worker entry point for an attested VAL-AD-001 isolated IAM P01 runtime."""
import argparse
import json
from pathlib import Path

from eaag_control_plane.acc01_postgresql import create_isolated_postgresql_app
from eaag_control_plane.console_runtime import ProductConsole
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.values import PrincipalReference, PrincipalType


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--credentials", required=True)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--initial-administrator", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--console-directory")
    args = parser.parse_args()
    attestation = json.loads(Path(args.attestation).read_text("utf-8"))
    operator = PrincipalReference(args.operator, PrincipalType.HUMAN_USER)
    administrator = PrincipalReference(args.initial_administrator, PrincipalType.HUMAN_USER)
    config = RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT, host="127.0.0.1", port=args.port)
    app = create_isolated_postgresql_app(
        config, attestation=attestation, credentials_directory=args.credentials,
        operator=operator, initial_administrator=administrator,
    )
    served = app
    if args.console_directory:
        served = ProductConsole(app, args.console_directory)
    import uvicorn

    uvicorn.run(
        served, host="127.0.0.1", port=args.port, loop="asyncio", http="h11", ws="none",
        lifespan="on", workers=1, proxy_headers=False, access_log=False,
        server_header=False, limit_concurrency=32, timeout_keep_alive=5,
        timeout_graceful_shutdown=10, h11_max_incomplete_event_size=16384,
    )


if __name__ == "__main__":
    main()
