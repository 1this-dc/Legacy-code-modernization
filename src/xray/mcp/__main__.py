"""``python -m xray.mcp`` / ``xray-mcp``.

stdio is the default because the appliance ships to desktops and CI runners.
Streamable HTTP is loopback-only: an air-gapped engine has no business listening
on a routable interface, so a non-loopback host is refused instead of warned.
That listener also needs a bearer token, because its tools write into the
workspace root and any local process can reach an unauthenticated port. The
server applies that guard when it builds the HTTP app, so this CLI cannot skip
it and neither can an embedded host.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="xray-mcp",
        description="Legacy Code Modernization Engine MCP server",
    )
    parser.add_argument(
        "--root",
        default=os.environ.get("XRAY_MCP_ROOT") or str(Path.cwd()),
        help="workspace root that all tool paths are resolved against",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="stdio for local clients, streamable-http for a loopback service",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port")
    parser.add_argument(
        "--token",
        default=os.environ.get("XRAY_MCP_TOKEN") or None,
        help="bearer token required by streamable-http (default: XRAY_MCP_TOKEN); "
        "stdio ignores it",
    )
    parser.add_argument(
        "--audit-log",
        default=os.environ.get("XRAY_AUDIT_LOG") or None,
        help="append one JSON line per tool call to this file (default: XRAY_AUDIT_LOG)",
    )
    args = parser.parse_args(argv)

    if args.transport != "stdio":
        if args.host not in _LOOPBACK:
            print(
                f"refusing to bind {args.host}: the modernization engine is loopback-only",
                file=sys.stderr,
            )
            return 2
        if not args.token:
            print(
                "refusing to start streamable-http without a bearer token: "
                "set --token or XRAY_MCP_TOKEN",
                file=sys.stderr,
            )
            return 2

    from xray.mcp.server import build_server

    server = build_server(
        root=Path(args.root),
        host=args.host,
        port=args.port,
        token=args.token,
        audit_log=args.audit_log or None,
    )

    if args.transport == "stdio":
        server.run(transport="stdio")
        return 0

    import uvicorn

    # The app already carries the bearer guard; transport_security stays at the
    # FastMCP default, which enables DNS-rebinding protection for loopback hosts.
    uvicorn.run(
        server.streamable_http_app(),
        host=args.host,
        port=args.port,
        log_level="info",
        server_header=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
