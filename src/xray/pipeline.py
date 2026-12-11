"""Pipeline steps: analyze -> snapshot, emit harness, emit Java, parity matrix."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from xray.cobol.parser import parse_program
from xray.codegen.java_emitter import emit_service
from xray.codegen.naming import equivalence_class, program_prefix
from xray.codegen.maven_gate import find_maven, find_maven_repo, run_maven_project
from xray.graph.build import build_graph
from xray.graph.rules import extract_rules
from xray.graph.store import write_graph_db
from xray.harness.corpus import Case
from xray.harness.evidence import build_evidence, write_evidence
from xray.harness.junit import emit_junit
from xray.harness.junit_gate import junit_telemetry, run_junit
from xray.ir.interp import run
from xray.ir.lower import lower_program
from xray.ir.serialize import dump_program, load_program
from xray.paths import resolve_within
from xray.paths import write_bytes_within, write_target_within
from xray.sanitize import scrub_snapshot
from xray.signing import SigningKey, load_signing_key, sign_file
from xray.snapshot import canonical_manifest, manifest_digest, normalize_source
from xray.snapshot_schema import (
    load_snapshot_document,
    validate_ir_paths,
    validate_snapshot,
)

VERSION = "0.2.2"

_GATE_FIELDS = (
    "mode",
    "ok",
    "compiled",
    "tests",
    "passed",
    "failures",
    "errors",
    "skipped",
    "duration_seconds",
    "suites",
    "suite_results",
    "programs_expected",
    "programs_executed",
    "expected_tests",
    "vector_counts",
    "detail",
)


def _gate_document(data: dict) -> dict:
    """Keep measured telemetry; never persist Maven commands or temp output."""
    return {key: data[key] for key in _GATE_FIELDS if key in data}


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
    path = resolve_within(
        root, "expected/parity_vectors.csv", label="parity vectors",
        must_exist=True, want_file=True,
    )
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            yield (
                row,
                json.loads(row["records"] or "{}"),
                json.loads(row["db"] or "{}"),
                json.loads(row["expected"] or "{}"),
                json.loads(row["java_inputs"] or "{}"),
            )


def _read_snapshot(path: Path, signing_key: str | Path | SigningKey | None = None) -> dict:
    """Read a snapshot through the signed, schema-checked loader."""
    return load_snapshot_document(Path(path), signing_key=signing_key)


def _snapshot_dir(path: Path) -> Path:
    """Return the directory that owns a snapshot's sidecars.

    The loader accepts either the directory or the ``snapshot.json`` file; the
    writers always need the directory. Keeping the normalisation here means
    ``generate`` and ``harness verify`` behave the same for both forms.
    """
    path = Path(path)
    return path.parent if path.is_file() else path


def _embedded_ir(snapshot: dict) -> dict[str, object]:
    """The IR is embedded at analyze time; a snapshot never needs the sources."""
    data = snapshot.get("ir")
    if not isinstance(data, dict) or not data:
        raise RuntimeError(
            "snapshot carries no embedded IR: it predates self-contained snapshots. "
            "Re-run `xray analyze` on the source tree."
        )
    validate_ir_paths(data)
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
            source_path = resolve_within(
                root, f"cobol/{program}.cbl", label="parity source",
                must_exist=True, want_file=True,
            )
            ast = parse_program(source_path, [root / "copybooks"])
            ir = lower_program(ast)
            lowered[program] = ir

        result = run(
            ir,
            records=_numbers(records),
            db=_numbers(db),
            programs=lowered,
            inputs=_numbers(java_inputs),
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
        # Execution telemetry is recorded by `harness verify`; analyze alone
        # must never imply the suites have run.
        "junit": junit_telemetry(None),
    }


def analyze(root: Path, out: Path, signing_key: str | Path | SigningKey | None = None) -> dict:
    root = Path(root).resolve()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    key = load_signing_key(signing_key)
    programs = []
    pairs = []
    lowered: dict[str, object] = {}
    all_unsupported = []
    for path in sorted((root / "cobol").glob("*.cbl")):
        contained = resolve_within(
            root, path.relative_to(root).as_posix(), label="source",
            must_exist=True, want_file=True,
        )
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
                # Portable source: the dashboard can render this after the
                # original checkout has been deleted or shipped elsewhere.
                "source": normalize_source(contained, root),
            }
        )

    graph = build_graph(root, pairs)
    parity = equivalence(root, lowered)
    manifest = canonical_manifest(root, VERSION)
    digest = manifest_digest(manifest)
    snapshot = {
        "tool": "cobol-xray",
        "version": VERSION,
        "sha256": digest,
        "manifest": manifest,
        "programs": programs,
        # Embedded so generate and harness emit can run from the archive alone.
        "ir": {name: dump_program(ir) for name, ir in lowered.items()},
        "graph": graph,
        "equivalence": parity,
        "coverage": {"unsupported": all_unsupported, "clean": not all_unsupported},
    }
    # No host path survives into the buyer-facing document. Source text was
    # already normalised against the root above.
    snapshot = scrub_snapshot(snapshot, root)
    validate_snapshot(snapshot)
    payload = json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=False)
    snapshot_path = write_bytes_within(out, "snapshot.json", payload.encode("utf-8"),
                                       label="snapshot")
    if key is not None:
        sign_file(snapshot_path, key)
    write_bytes_within(out, "SHA256", (digest + "\n").encode("utf-8"),
                       label="snapshot digest")
    write_graph_db(write_target_within(out, "graph.db", label="graph database"),
                   snapshot, pairs)
    write_evidence(out, build_evidence(root, snapshot), signing_key=key)
    return {"snapshot": str(out), "sha256": digest, "programs": len(programs)}


def harness_emit(
    snapshot_path: Path,
    out: Path,
    signing_key: str | Path | SigningKey | None = None,
) -> list[Path]:
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path, signing_key=signing_key)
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
    prefixes: dict[str, str] = {}
    for program in by_program:
        prefix = program_prefix(program)
        other = prefixes.get(prefix)
        if other is not None:
            raise RuntimeError(
                f"COBOL programs {other} and {program} map to the same Java class "
                f"prefix {prefix}; rename one before emitting"
            )
        prefixes[prefix] = program

    written: list[Path] = []
    for program, program_cases in sorted(by_program.items()):
        written.extend(emit_junit(program, program_cases, out))
    return written


def generate(
    snapshot_path: Path,
    out: Path,
    gateway=None,
    signing_key: str | Path | SigningKey | None = None,
) -> list[Path]:
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path, signing_key=signing_key)
    programs = _embedded_ir(snapshot)
    out = Path(out)
    written: list[Path] = []
    case_programs = {
        str(case.get("program", "")).upper()
        for case in snapshot.get("equivalence", {}).get("cases", [])
    }
    # A called subprogram may carry no extracted rule of its own while still
    # owning equivalence vectors that a generated test invokes.
    entries = [
        entry
        for entry in snapshot["programs"]
        if entry["rules"] or entry["name"] in case_programs
    ]
    prefixes: dict[str, str] = {}
    for entry in entries:
        prefix = program_prefix(entry["name"])
        other = prefixes.get(prefix)
        if other is not None:
            raise RuntimeError(
                f"COBOL programs {other} and {entry['name']} map to the same Java "
                f"class prefix {prefix}; rename one before generating"
            )
        prefixes[prefix] = entry["name"]

    for entry in entries:
        ir = programs[entry["name"]]
        bundle = emit_service(ir, extract_rules(ir), out, gateway=gateway)
        for path in bundle.classes:
            if path not in written:
                written.append(path)
    write_evidence(
        _snapshot_dir(snapshot_path),
        build_evidence(None, snapshot, java_dir=out),
        signing_key=signing_key,
    )
    return written


def _apply_vector_counts(snapshot: dict, data: dict) -> dict:
    """Enforce exact per-program vector counts on a measured test report."""
    cases = snapshot.get("equivalence", {}).get("cases") or []
    expected = sorted({str(case["program"]).upper() for case in cases})
    expected_counts: dict[str, int] = {}
    for case in cases:
        program = str(case["program"]).upper()
        expected_counts[program] = expected_counts.get(program, 0) + len(case.get("expected") or {})
    expected_tests = sum(expected_counts.values())

    prefix_to_program: dict[str, str] = {}
    problems: list[str] = []
    for program in expected:
        prefix = program_prefix(program)
        other = prefix_to_program.get(prefix)
        if other is not None:
            problems.append(
                f"programs {other} and {program} share Java class prefix {prefix}"
            )
            continue
        prefix_to_program[prefix] = program

    executed_prefixes = sorted(
        name.rsplit(".", 1)[-1].removesuffix("EquivalenceTest")
        for name in data.get("suites", [])
    )
    executed = [prefix_to_program.get(prefix, prefix) for prefix in executed_prefixes]
    data["programs_expected"] = expected
    data["programs_executed"] = executed
    data["expected_tests"] = expected_tests

    suite_results = data.get("suite_results") or {}
    vector_counts = {}
    for program in expected:
        suite = suite_results.get(equivalence_class(program), {})
        vector_counts[program] = {
            "expected": expected_counts[program],
            "executed": int(suite.get("tests", 0)),
            "passed": int(suite.get("passed", 0)),
        }
    data["vector_counts"] = vector_counts

    missing = [name for name in expected if name not in executed]
    if missing:
        problems.append(f"no executed suite for {', '.join(missing)}")
    if int(data.get("tests", 0)) != expected_tests:
        problems.append(
            f"vector count mismatch: expected {expected_tests} total, "
            f"executed {data.get('tests', 0)}"
        )
    for program, counts in vector_counts.items():
        if counts["executed"] != counts["expected"] or counts["passed"] != counts["expected"]:
            problems.append(
                f"vector count mismatch: {program} expected {counts['expected']} vector(s), "
                f"executed {counts['executed']}, passed {counts['passed']}"
            )
    if problems:
        data["ok"] = False
        prefix = f"{data['detail']}; " if data.get("detail") else ""
        data["detail"] = f"{prefix}{'; '.join(problems)}"
    return data


def _record_gate(
    snapshot_path: Path,
    snapshot: dict,
    java_dir: Path,
    data: dict,
    signing_key: str | Path | SigningKey | None = None,
) -> dict:
    _apply_vector_counts(snapshot, data)
    payload = json.dumps(_gate_document(data), indent=2, sort_keys=True,
                         ensure_ascii=False) + "\n"
    root = _snapshot_dir(snapshot_path)
    write_bytes_within(root, "junit.json", payload.encode("utf-8"),
                       label="junit telemetry")
    write_evidence(
        root,
        build_evidence(None, snapshot, java_dir=java_dir, junit=data),
        signing_key=signing_key,
    )
    return data


def junit_gate(snapshot_path: Path, java_dir: Path, tests_dir: Path,
               jar: str | Path | None = None,
               signing_key: str | Path | SigningKey | None = None) -> dict:
    """Compile and execute both equivalence suites with the JUnit launcher.

    This is the portable fallback. It compiles against the annotation stub;
    ``maven_gate`` is the production build check when an offline repository is
    available. Both paths enforce the same strict vector counts.
    """
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path, signing_key=signing_key)
    java_dir = Path(java_dir)
    tests_dir = Path(tests_dir)
    services = sorted(java_dir.rglob("*Service.java"))
    tests = sorted(tests_dir.rglob("*EquivalenceTest.java"))
    data = run_junit(services, tests, jar=jar).as_dict()
    return _record_gate(snapshot_path, snapshot, java_dir, data, signing_key=signing_key)


def maven_gate(snapshot_path: Path, java_dir: Path, tests_dir: Path | None = None,
               repo: str | Path | None = None, timeout: int = 600,
               signing_key: str | Path | SigningKey | None = None) -> dict:
    """Build and test the emitted Spring Boot project with ``mvn -o test``.

    The main and test trees may be emitted into the same project root or split
    across two roots; both are staged into one temporary Maven workspace.
    """
    snapshot_path = Path(snapshot_path)
    snapshot = _read_snapshot(snapshot_path, signing_key=signing_key)
    java_dir = Path(java_dir)
    tests_dir = Path(tests_dir) if tests_dir is not None else java_dir
    data = run_maven_project(java_dir, tests_dir, repo=repo, timeout=timeout).as_dict()
    return _record_gate(snapshot_path, snapshot, java_dir, data, signing_key=signing_key)


def build_gate(snapshot_path: Path, java_dir: Path, tests_dir: Path,
               engine: str = "auto", jar: str | Path | None = None,
               repo: str | Path | None = None, timeout: int = 600,
               signing_key: str | Path | SigningKey | None = None) -> dict:
    """Choose Maven when the offline toolchain is present, else the JUnit jar."""
    if engine not in ("auto", "maven", "junit"):
        raise ValueError(f"unknown build engine: {engine}")
    if engine == "maven" or (
        engine == "auto"
        and find_maven() is not None
        and find_maven_repo() is not None
        and (Path(java_dir) / "pom.xml").is_file()
    ):
        return maven_gate(
            snapshot_path, java_dir, tests_dir, repo=repo, timeout=timeout,
            signing_key=signing_key,
        )
    return junit_gate(snapshot_path, java_dir, tests_dir, jar=jar, signing_key=signing_key)
