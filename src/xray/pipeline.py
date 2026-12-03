"""Pipeline steps: analyze -> snapshot, emit harness, emit Java, parity matrix."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from xray.cobol.parser import parse_program
from xray.codegen.java_emitter import emit_service
from xray.graph.build import build_graph
from xray.graph.rules import extract_rules
from xray.graph.store import write_graph_db
from xray.harness.corpus import Case
from xray.harness.evidence import build_evidence, write_evidence
from xray.harness.junit import emit_junit
from xray.harness.junit_gate import run_junit
from xray.ir.interp import run
from xray.ir.lower import lower_program
from xray.ir.serialize import dump_program, load_program
from xray.snapshot import canonical_manifest, manifest_digest

VERSION = "0.1.0"


def _rule_dict(rule) -> dict:
    data = asdict(rule)
    data.pop("expr", None)
    return data


def _numbers(value):
    """Turn decimal strings in vector JSON into Decimal without touching IDs."""
    if isinstance(value, dict):
        return {key: _numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_numbers(item) for item in value]
    if isinstance(value, str):
        try:
            return Decimal(value)
        except (InvalidOperation, ValueError):
            return value
    return value


def _parity_cases(root: Path):
    path = root / "expected/parity_vectors.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            yield (
                row,
                json.loads(row["records"] or "{}"),
                json.loads(row["db"] or "{}"),
                json.loads(row["expected"] or "{}"),
                json.loads(row["java_inputs"] or "{}"),
            )


def _read_snapshot(path: Path) -> dict:
    path = Path(path)
    target = path / "snapshot.json"
    if not target.is_file():
        raise FileNotFoundError(f"no snapshot.json in {path}")
    return json.loads(target.read_text(encoding="utf-8"))


def _embedded_ir(snapshot: dict) -> dict[str, object]:
    """The IR is embedded at analyze time; a snapshot never needs the sources."""
    data = snapshot.get("ir")
    if not data:
        raise RuntimeError(
            "snapshot carries no embedded IR: it predates self-contained snapshots. "
            "Re-run `xray analyze` on the source tree."
        )
    return {name: load_program(program) for name, program in data.items()}


def equivalence(root: Path, programs: dict | None = None) -> dict:
    """Compare interpreter output against independently hand-computed values.

    ``expected/parity_vectors.csv`` carries one row per program/case and the
    fields that case verifies. The expected values were derived on paper, not
    from this interpreter, so agreement is evidence rather than a tautology.
    ``programs`` lets the caller reuse programs it already lowered; any parity
    program missing from it is parsed on demand.
    """
    root = Path(root)
    lowered: dict[str, object] = programs if programs is not None else {}
    rows = []
    cases = []
    seen: set[tuple[str, str]] = set()

    for row, records, db, expected, java_inputs in _parity_cases(root):
        program = row["program"].upper()
        ir = lowered.get(program)
        if ir is None:
            ast = parse_program(root / "cobol" / f"{program}.cbl", [root / "copybooks"])
            ir = lower_program(ast)
            lowered[program] = ir

        result = run(
            ir,
            records=_numbers(records),
            db=_numbers(db),
        )
        seen.add((program, row["case_id"]))
        # The snapshot keeps the vectors so `harness emit` never re-reads the
        # CSV; the JUnit inputs are the ones the generated services accept.
        cases.append(
            {
                "program": program,
                "case_id": row["case_id"],
                "input": row["input"],
                "expected": expected,
                "java_inputs": java_inputs,
            }
        )
        for field in sorted(expected):
            want = Decimal(str(expected[field]))
            actual = result.fields.get(field)
            rows.append(
                {
                    "program": program,
                    "case_id": row["case_id"],
                    "field": field,
                    "input": row["input"],
                    "expected": str(want),
                    "actual": str(actual) if actual is not None else None,
                    "delta": str(Decimal(actual) - want) if actual is not None else None,
                    "status": "pass" if actual is not None and Decimal(actual) == want else "fail",
                }
            )

    passed = sum(1 for r in rows if r["status"] == "pass")
    # Count distinct fields verified by an actual vector; repeated cases do not
    # inflate coverage.
    fields = sorted({row["field"] for row in rows})
    return {
        "rows": rows,
        "cases": cases,
        "passed": passed,
        "total": len(rows),
        "cases_run": len(seen),
        "percent": round(100.0 * passed / len(rows), 2) if rows else 0.0,
        "fields_compared": len(fields),
        "fields": fields,
        "oracle": "IR interpreter vs hand-authored Tier A values across programs",
        "junit": "emitted; compiler status is recorded in the evidence pack",
    }


def analyze(root: Path, out: Path) -> dict:
    root = Path(root)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    programs = []
    pairs = []
    lowered: dict[str, object] = {}
    all_unsupported = []
    for path in sorted((root / "cobol").glob("*.cbl")):
        ast = parse_program(path, [root / "copybooks"])
        ir = lower_program(ast)
        pairs.append((ast, ir))
        lowered[ast.name] = ir
        rules = extract_rules(ir)
        unsupported = [
            {"kind": u.kind, "detail": u.detail, "file": u.file, "line": u.line}
            for u in ast.coverage.unsupported
        ]
        all_unsupported.extend(unsupported)
        programs.append(
            {
                "name": ast.name,
                "file": path.name,
                "paragraphs": len(ast.paragraphs),
                "statements": len(ast.statements()),
                "data_items": len(ast.data_items),
                "rules": [_rule_dict(r) for r in rules],
                "unsupported": unsupported,
            }
        )

    graph = build_graph(root, pairs)
    parity = equivalence(root, lowered)
    manifest = canonical_manifest(root, VERSION)
    digest = manifest_digest(manifest)
    snapshot = {
        "tool": "cobol-xray",
        "version": VERSION,
        "root": str(root.as_posix()),
        "sha256": digest,
        "manifest": manifest,
        "programs": programs,
        # Embedded so generate and harness emit can run from the archive alone.
        "ir": {name: dump_program(ir) for name, ir in lowered.items()},
        "graph": graph,
        "equivalence": parity,
        "coverage": {"unsupported": all_unsupported, "clean": not all_unsupported},
    }
    payload = json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=False)
    (out / "snapshot.json").write_text(payload, encoding="utf-8")
    (out / "SHA256").write_text(digest + "\n", encoding="utf-8")
    write_graph_db(out / "graph.db", snapshot, pairs)
    write_evidence(out, build_evidence(root, snapshot))
    return {"snapshot": str(out), "sha256": digest, "programs": len(programs)}


def harness_emit(snapshot_path: Path, out: Path) -> list[Path]:
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path)
    cases = snapshot.get("equivalence", {}).get("cases") or []
    if not cases:
        raise RuntimeError(
            "snapshot carries no parity vectors: it predates self-contained "
            "snapshots. Re-run `xray analyze` on the source tree."
        )
    by_program: dict[str, list[Case]] = {}
    for case in cases:
        program = str(case["program"]).upper()
        by_program.setdefault(program, []).append(
            Case(
                case["case_id"],
                {key: Decimal(str(value)) for key, value in (case.get("java_inputs") or {}).items()},
                {key: Decimal(str(value)) for key, value in (case.get("expected") or {}).items()},
                "tier-a",
            )
        )
    written: list[Path] = []
    for program, program_cases in sorted(by_program.items()):
        written.extend(emit_junit(program, program_cases, out))
    return written


def generate(snapshot_path: Path, out: Path, gateway=None) -> list[Path]:
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path)
    programs = _embedded_ir(snapshot)
    out = Path(out)
    written: list[Path] = []
    for entry in snapshot["programs"]:
        if not entry["rules"]:
            continue
        ir = programs[entry["name"]]
        bundle = emit_service(ir, extract_rules(ir), out, gateway=gateway)
        written.extend(bundle.classes)
    write_evidence(snapshot_path, build_evidence(None, snapshot, java_dir=out))
    return written


def junit_gate(snapshot_path: Path, java_dir: Path, tests_dir: Path,
               jar: str | Path | None = None) -> dict:
    """Compile and execute both equivalence suites; refresh the evidence pack.

    The gate fails when javac rejects the sources, when JUnit reports any
    failure or error, or when an analyzed program has no suite at all -- a
    missing suite must not read as a pass.
    """
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path)
    java_dir = Path(java_dir)
    tests_dir = Path(tests_dir)
    services = sorted(java_dir.rglob("*Service.java"))
    tests = sorted(tests_dir.rglob("*EquivalenceTest.java"))
    data = run_junit(services, tests, jar=jar).as_dict()

    # Only programs with hand-authored vectors have a suite to execute.
    expected = sorted({case["program"] for case in snapshot["equivalence"]["cases"]})
    executed = sorted(
        name.rsplit(".", 1)[-1].removesuffix("EquivalenceTest") for name in data["suites"]
    )
    data["programs_expected"] = expected
    data["programs_executed"] = executed
    missing = [name for name in expected if name not in executed]
    if missing:
        data["ok"] = False
        prefix = f"{data['detail']}; " if data["detail"] else ""
        data["detail"] = f"{prefix}no executed suite for {', '.join(missing)}"

    (snapshot_path / "junit.json").write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_evidence(snapshot_path, build_evidence(None, snapshot, java_dir=java_dir, junit=data))
    return data
