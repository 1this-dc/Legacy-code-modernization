"""Command line entry point: analyze, harness emit, generate."""

from __future__ import annotations

import argparse
import os
import sys
from importlib.metadata import PackageNotFoundError, version as _dist_version
from pathlib import Path

from xray import pipeline


def _package_version() -> str:
    try:
        return _dist_version("cobol-xray")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xray", description="COBOL X-Ray pipeline")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {_package_version()}",
    )
    sub = parser.add_subparsers(dest="command")

    analyze = sub.add_parser("analyze", help="parse fixtures into a snapshot")
    analyze.add_argument("path")
    analyze.add_argument("--out", required=True)
    analyze.add_argument("--signing-key", default=os.environ.get("XRAY_SIGNING_KEY") or None,
                         help="local keyfile used to sign snapshot.json and evidence.json")

    harness = sub.add_parser("harness", help="emit equivalence tests")
    harness.add_argument("action", choices=["emit", "verify"],
                         help="emit the suites, or execute them with JUnit")
    harness.add_argument("--snapshot", required=True)
    harness.add_argument("--out", help="destination for emitted tests (emit)")
    harness.add_argument("--java", help="directory holding the emitted services (verify)")
    harness.add_argument("--tests", help="directory holding the emitted suites (verify)")
    harness.add_argument("--junit-jar", default=None,
                         help="JUnit console launcher (default: XRAY_JUNIT_JAR or build/tools)")
    harness.add_argument("--engine", choices=["auto", "maven", "junit"], default="auto",
                         help="verify engine: offline Maven when available, else JUnit")
    harness.add_argument("--signing-key", default=os.environ.get("XRAY_SIGNING_KEY") or None,
                         help="local keyfile used to verify the snapshot and re-sign evidence")

    generate = sub.add_parser("generate", help="emit Spring Boot services")
    generate.add_argument("--snapshot", required=True)
    generate.add_argument("--out", required=True)
    generate.add_argument("--signing-key", default=os.environ.get("XRAY_SIGNING_KEY") or None,
                          help="local keyfile used to verify the snapshot and re-sign evidence")

    demo = sub.add_parser("demo", help="analyze, generate and compile the built-in corpus")
    demo.add_argument("--out", default="xray-demo", help="working directory for the demo")
    demo.add_argument("--engine", choices=["auto", "maven", "junit"], default="auto",
                      help="verify engine for the demo run")

    export = sub.add_parser("export", help="write a portable snapshot ZIP")
    export.add_argument("--snapshot", required=True)
    export.add_argument("--out", required=True, help="destination .zip archive")

    serve = sub.add_parser("serve", help="serve the X-Ray dashboard")
    serve.add_argument("--snapshot", required=True)
    serve.add_argument("--java", default=None)
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument(
        "--token",
        default=os.environ.get("XRAY_API_TOKEN") or None,
        help="require this bearer token on /api/* (default: XRAY_API_TOKEN)",
    )
    serve.add_argument(
        "--signing-key",
        default=os.environ.get("XRAY_SIGNING_KEY") or None,
        help="local keyfile used to verify signed snapshots and evidence",
    )
    serve.add_argument(
        "--audit-log",
        default=os.environ.get("XRAY_AUDIT_LOG") or None,
        help="append one JSON line per /api request to this file (default: XRAY_AUDIT_LOG)",
    )

    audit = sub.add_parser("audit", help="apply retention to the audit trail")
    audit.add_argument("action", choices=["prune"])
    audit.add_argument(
        "--log",
        default=os.environ.get("XRAY_AUDIT_LOG") or None,
        help="JSONL audit trail to prune (default: XRAY_AUDIT_LOG)",
    )
    audit.add_argument("--keep-days", type=int, required=True,
                       help="keep events newer than this many days")
    audit.add_argument("--dry-run", action="store_true",
                       help="report what would be removed without rewriting the file")

    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_usage()
        return 2

    if args.command == "analyze":
        result = pipeline.analyze(Path(args.path), Path(args.out), signing_key=args.signing_key)
        print(f"snapshot: {result['snapshot']} sha256={result['sha256']}")
        print(f"programs: {result['programs']}")
        return 0

    if args.command == "harness":
        if args.action == "emit":
            if not args.out:
                parser.error("harness emit requires --out")
            written = pipeline.harness_emit(
                Path(args.snapshot), Path(args.out), signing_key=args.signing_key
            )
            for path in written:
                print(f"test: {path}")
            return 0

        if not (args.java and args.tests):
            parser.error("harness verify requires --java and --tests")
        report = pipeline.build_gate(
            Path(args.snapshot), Path(args.java), Path(args.tests),
            engine=args.engine, jar=args.junit_jar, signing_key=args.signing_key,
        )
        print(f"junit: mode={report['mode']} ok={report['ok']} tests={report['tests']} "
              f"failures={report['failures']} errors={report['errors']}")
        print(f"suites: {', '.join(report['programs_executed']) or '-'}")
        print(report["detail"])
        if report["output"]:
            print(report["output"].strip())
        return 0 if report["ok"] else 1

    if args.command == "generate":
        written = pipeline.generate(
            Path(args.snapshot), Path(args.out), gateway=None, signing_key=args.signing_key
        )
        for path in written:
            print(f"service: {path}")
        return 0

    if args.command == "demo":
        from xray.demo import run as run_demo

        return run_demo(Path(args.out), engine=args.engine)

    if args.command == "export":
        from xray.portable import export_archive

        archive = export_archive(Path(args.snapshot), Path(args.out))
        print(f"archive: {archive}")
        return 0

    if args.command == "audit":
        if not args.log:
            parser.error("audit prune requires --log or XRAY_AUDIT_LOG")
        from xray.audit import prune

        report = prune(Path(args.log), keep_days=args.keep_days, dry_run=args.dry_run)
        print(
            f"audit: kept={report['kept']} removed={report['removed']} "
            f"unparsed={report['unparsed']} cutoff={report['cutoff']}"
            f"{' (dry run)' if report['dry_run'] else ''}"
        )
        return 0

    if args.command == "serve":
        import uvicorn

        from xray.api.app import create_app

        application = create_app(
            Path(args.snapshot),
            Path(args.java) if args.java else None,
            token=args.token or None,
            signing_key=args.signing_key,
            audit_log=args.audit_log or None,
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
