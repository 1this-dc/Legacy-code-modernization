"""Regulated evidence pack: the artifact a reviewer can hand to an auditor.

The pack binds one canonical snapshot digest to the coverage that was actually
achieved, the rules and their source citations, the input/output vectors that
were compared, the emitted Java file hashes, and whether a compiler accepted
them. It carries no absolute workspace path and no timestamp, so two identical
repositories produce byte-identical evidence.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from xray.codegen.compile_gate import compile_java
from xray.harness.junit_gate import junit_telemetry
from xray.paths import resolve_within, write_bytes_within
from xray.sanitize import scrub
from xray.signing import SigningKey, SignatureError, load_signing_key, sign_file, signature_path
from xray.snapshot import SCHEMA

TOOL = "cobol-xray"


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _programs(snapshot: dict) -> list[dict]:
    rendered = []
    for program in sorted(snapshot["programs"], key=lambda item: item["name"]):
        unsupported = program.get("unsupported", [])
        rendered.append(
            {
                "name": program["name"],
                "file": program["file"],
                "paragraphs": program["paragraphs"],
                "statements": program["statements"],
                "rules": len(program.get("rules", [])),
                "coverage": {
                    "clean": not unsupported,
                    "unsupported": unsupported,
                },
            }
        )
    return rendered


def _rules(snapshot: dict) -> list[dict]:
    rules = []
    for program in sorted(snapshot["programs"], key=lambda item: item["name"]):
        for rule in program.get("rules", []):
            rules.append({"program": program["name"], **rule})
    return sorted(rules, key=lambda rule: (rule["program"], rule["citation"], rule["id"]))


def _equivalence(snapshot: dict, junit: dict | None = None) -> dict:
    source = snapshot.get("equivalence", {})
    rows = source.get("rows", [])
    fields = sorted({row["field"] for row in rows})
    return {
        "oracle": source.get("oracle", ""),
        "total": source.get("total", len(rows)),
        "passed": source.get("passed", 0),
        "percent": source.get("percent", 0.0),
        "cases_run": source.get("cases_run", len({row["case_id"] for row in rows})),
        "fields_compared": len(fields),
        "fields": fields,
        "cases": rows,
        "junit": junit_telemetry(junit),
    }


def _java(java_dir: Path | None, junit: dict | None = None) -> dict:
    gate = junit or {
        "mode": "not-run",
        "ok": False,
        "detail": "no JUnit execution gate result supplied to the evidence builder",
    }
    if java_dir is None:
        return {
            "files": [],
            "compile": {
                "mode": "not-run",
                "ok": False,
                "detail": "no Java directory supplied to the evidence builder",
            },
            "junit": junit_telemetry(gate),
        }
    # Resolve so a relative --out still yields paths relative to this base;
    # resolve_within returns absolute paths and relative_to would otherwise
    # mix an absolute file path with a relative base (CI passes build/ci-java).
    base = Path(java_dir).resolve()
    services = sorted(base.rglob("*Service.java")) if base.exists() else []
    services = [
        resolve_within(base, path.relative_to(base).as_posix(), label="emitted service",
                       must_exist=True, want_file=True)
        for path in services
    ]
    files = [
        {"path": path.relative_to(base).as_posix(), "sha256": _sha256(path)}
        for path in services
    ]
    if not services:
        return {
            "files": files,
            "compile": {
                "mode": "not-run",
                "ok": False,
                "detail": "no emitted service files found",
            },
            "junit": junit_telemetry(gate),
        }
    if gate.get("mode") == "maven" and gate.get("compiled"):
        compile_data = {
            "mode": "maven",
            "ok": True,
            "detail": "mvn -o test compiled src/main and src/test against the offline repository",
        }
    else:
        report = compile_java(services)
        compile_data = {
            "mode": report.mode,
            "ok": report.ok,
            "detail": report.detail,
        }
    return {
        "files": files,
        "compile": compile_data,
        # The raw gate carries a command line and Maven's temp paths. Only the
        # measured telemetry belongs in a buyer's evidence pack.
        "junit": junit_telemetry(gate),
    }


def build_evidence(root: Path | None, snapshot: dict, java_dir: Path | None = None,
                   junit: dict | None = None) -> dict:
    """Build the pack. ``root`` is used only to scrub host paths."""
    graph = snapshot["graph"]
    document = {
        "schema": SCHEMA,
        "tool": {"name": TOOL, "version": snapshot.get("version", "")},
        "snapshot": {
            "sha256": snapshot["sha256"],
            "manifest": snapshot["manifest"],
        },
        "coverage": snapshot["coverage"],
        "programs": _programs(snapshot),
        "rules": _rules(snapshot),
        "equivalence": _equivalence(snapshot, junit),
        "graph": {
            "nodes": len(graph["nodes"]),
            "edges": len(graph["edges"]),
            "dead": graph["dead"],
        },
        "java": _java(java_dir, junit),
    }
    roots = (str(Path(root).resolve()),) if root is not None else ()
    return scrub(document, roots)


def write_evidence(
    snapshot_dir: Path,
    evidence: dict,
    signing_key: str | Path | SigningKey | None = None,
) -> Path:
    snapshot_dir = Path(snapshot_dir)
    if snapshot_dir.is_file():
        snapshot_dir = snapshot_dir.parent
    key = load_signing_key(signing_key)
    payload = json.dumps(
        scrub(evidence), indent=2, sort_keys=True, ensure_ascii=False
    ).encode("utf-8")
    target = snapshot_dir / "evidence.json"
    sig_path = signature_path(target)
    if key is None and sig_path.exists():
        raise SignatureError(
            "evidence.json is signed; pass the signing key before rewriting it"
        )
    target = write_bytes_within(snapshot_dir, "evidence.json", payload,
                                label="evidence")
    digest = hashlib.sha256(payload).hexdigest()
    write_bytes_within(snapshot_dir, "evidence.json.sha256",
                       (digest + "\n").encode("utf-8"), label="evidence digest")
    if key is not None:
        sign_file(target, key)
    return target
