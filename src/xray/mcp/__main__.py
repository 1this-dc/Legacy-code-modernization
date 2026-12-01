"""``python -m xray.mcp`` / ``xray-mcp``.

stdio is the default because the appliance ships to desktops and CI runners.
Streamable HTTP is loopback-only: an air-gapped engine has no business listening
on a routable interface, so a non-loopback host is refused instead of warned.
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
    args = parser.parse_args(argv)

    if args.transport != "stdio" and args.host not in _LOOPBACK:
        print(
            f"refusing to bind {args.host}: the modernization engine is loopback-only",
            file=sys.stderr,
        )
        return 2

    from xray.mcp.server import build_server

    server = build_server(root=Path(args.root), host=args.host, port=args.port)
    server.run(transport=args.transport)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
