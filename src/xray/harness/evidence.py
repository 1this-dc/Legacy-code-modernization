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


def _equivalence(snapshot: dict) -> dict:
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
            "junit": gate,
        }
    base = Path(java_dir)
    services = sorted(base.rglob("*Service.java")) if base.exists() else []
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
            "junit": gate,
        }
    report = compile_java(services)
    return {
        "files": files,
        "compile": {
            "mode": report.mode,
            "ok": report.ok,
            "detail": report.detail,
        },
        "junit": gate,
    }


def build_evidence(root: Path | None, snapshot: dict, java_dir: Path | None = None,
                   junit: dict | None = None) -> dict:
    """Build the pack. ``root`` is accepted for callers but never serialised."""
    del root
    graph = snapshot["graph"]
    return {
        "schema": SCHEMA,
        "tool": {"name": TOOL, "version": snapshot.get("version", "")},
        "snapshot": {
            "sha256": snapshot["sha256"],
            "manifest": snapshot["manifest"],
        },
        "coverage": snapshot["coverage"],
        "programs": _programs(snapshot),
        "rules": _rules(snapshot),
        "equivalence": _equivalence(snapshot),
        "graph": {
            "nodes": len(graph["nodes"]),
            "edges": len(graph["edges"]),
            "dead": graph["dead"],
        },
        "java": _java(java_dir, junit),
    }


def write_evidence(snapshot_dir: Path, evidence: dict) -> Path:
    snapshot_dir = Path(snapshot_dir)
    payload = json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")
    target = snapshot_dir / "evidence.json"
    target.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    (snapshot_dir / "evidence.json.sha256").write_text(digest + "\n", encoding="utf-8")
    return target
