"""Product entrypoint for the authorized control-plane development profile."""

import argparse

from eaag_control_plane.runtime import ApplicationRuntime, ExecutionMode, RuntimeConfig


def main() -> None:
    parser = argparse.ArgumentParser(description="ORACLE NEXUS control plane")
    parser.add_argument("--mode", choices=tuple(ExecutionMode), required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        config = RuntimeConfig(mode=ExecutionMode(args.mode), host=args.host, port=args.port)
    except ValueError as error:
        parser.error(str(error))

    import uvicorn

    from eaag_control_plane.http import create_app

    uvicorn.run(
        create_app(ApplicationRuntime(config, dependencies=())),
        host=config.host,
        port=config.port,
        loop="asyncio",
        http="h11",
        ws="none",
        lifespan="on",
        workers=1,
        proxy_headers=False,
        server_header=False,
        access_log=False,
        log_level=config.log_level.lower(),
        limit_concurrency=2 * config.max_concurrent_requests,
        timeout_keep_alive=config.request_timeout_seconds,
        timeout_graceful_shutdown=config.shutdown_grace_seconds,
        h11_max_incomplete_event_size=16384,
    )


if __name__ == "__main__":
    main()
