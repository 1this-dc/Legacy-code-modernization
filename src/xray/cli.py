"""Command line entry point: analyze, harness emit, generate."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from xray import pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xray", description="COBOL X-Ray pipeline")
    sub = parser.add_subparsers(dest="command")

    analyze = sub.add_parser("analyze", help="parse fixtures into a snapshot")
    analyze.add_argument("path")
    analyze.add_argument("--out", required=True)

    harness = sub.add_parser("harness", help="emit equivalence tests")
    harness.add_argument("action", choices=["emit"])
    harness.add_argument("--snapshot", required=True)
    harness.add_argument("--out", required=True)

    generate = sub.add_parser("generate", help="emit Spring Boot services")
    generate.add_argument("--snapshot", required=True)
    generate.add_argument("--out", required=True)
    generate.add_argument("--no-llm", action="store_true")

    serve = sub.add_parser("serve", help="serve the X-Ray dashboard")
    serve.add_argument("--snapshot", required=True)
    serve.add_argument("--java", default=None)
    serve.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_usage()
        return 2

    if args.command == "analyze":
        result = pipeline.analyze(Path(args.path), Path(args.out))
        print(f"snapshot: {result['snapshot']} sha256={result['sha256']}")
        print(f"programs: {result['programs']}")
        return 0

    if args.command == "harness":
        written = pipeline.harness_emit(Path(args.snapshot), Path(args.out))
        for path in written:
            print(f"test: {path}")
        return 0

    if args.command == "generate":
        written = pipeline.generate(Path(args.snapshot), Path(args.out), gateway=None)
        for path in written:
            print(f"service: {path}")
        return 0

    if args.command == "serve":
        import uvicorn

        from xray.api.app import create_app

        application = create_app(
            Path(args.snapshot), Path(args.java) if args.java else None
        )
        uvicorn.run(
            application,
            host="127.0.0.1",
            port=args.port,
            log_level="info",
            server_header=False,
        )
        return 0

    return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
