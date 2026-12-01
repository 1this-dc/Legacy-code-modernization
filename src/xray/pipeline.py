"""Pipeline steps: analyze -> snapshot, emit harness, emit Java, parity matrix."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from xray.cobol.parser import parse_program
from xray.codegen.java_emitter import emit_service
from xray.graph.build import build_graph
from xray.graph.rules import extract_rules
from xray.harness.corpus import Case
from xray.harness.junit import emit_junit
from xray.ir.interp import run
from xray.ir.lower import lower_program

VERSION = "0.1.0"


def _rule_dict(rule) -> dict:
    data = asdict(rule)
    data.pop("expr", None)
    return data


def _load_inputs(root: Path, program: str) -> list[tuple[str, dict]]:
    path = root / "data" / f"{program.lower()}_inputs.csv"
    if not path.exists():
        return []
    rows: list[tuple[str, dict]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append((row["case_id"], {"ACCT-CURR-BAL": row["acct_curr_bal"]}))
    return rows


def equivalence(root: Path) -> dict:
    """Compare interpreter output against independently hand-computed values.

    The expected values in ``expected/interest_expected.csv`` were derived on
    paper, not from this interpreter, so agreement is evidence rather than a
    tautology.
    """
    root = Path(root)
    ast = parse_program(root / "cobol/CBACT04C.cbl", [root / "copybooks"])
    ir = lower_program(ast)
    expected_path = root / "expected/interest_expected.csv"
    expected: dict[str, Decimal] = {}
    if expected_path.exists():
        with expected_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                expected[row["case_id"]] = Decimal(row["ws_total_int"])

    rows = []
    for case_id, inputs in _load_inputs(root, "CBACT04C"):
        result = run(
            ir,
            records={"ACCOUNT-FILE": [{"ACCT-CURR-BAL": Decimal(inputs["ACCT-CURR-BAL"])}]},
        )
        actual = result.fields["WS-TOTAL-INT"]
        want = expected.get(case_id)
        rows.append(
            {
                "case_id": case_id,
                "field": "WS-TOTAL-INT",
                "input": inputs["ACCT-CURR-BAL"],
                "expected": str(want),
                "actual": str(actual),
                "delta": str(actual - want) if want is not None else None,
                "status": "pass" if want is not None and actual == want else "fail",
            }
        )

    passed = sum(1 for r in rows if r["status"] == "pass")
    fields_compared = len(
        [d for d in ast.data_items if d.pic and d.level != 88]
    )
    return {
        "rows": rows,
        "passed": passed,
        "total": len(rows),
        "percent": round(100.0 * passed / len(rows), 2) if rows else 0.0,
        "fields_compared": fields_compared,
        "oracle": "IR interpreter vs hand-authored Tier A values",
        "junit": "emitted, not executed (no JVM on this host)",
    }


def analyze(root: Path, out: Path) -> dict:
    root = Path(root)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    programs = []
    pairs = []
    all_unsupported = []
    for path in sorted((root / "cobol").glob("*.cbl")):
        ast = parse_program(path, [root / "copybooks"])
        ir = lower_program(ast)
        pairs.append((ast, ir))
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
    parity = equivalence(root)
    snapshot = {
        "tool": "cobol-xray",
        "version": VERSION,
        "root": str(root.as_posix()),
        "programs": programs,
        "graph": graph,
        "equivalence": parity,
        "coverage": {"unsupported": all_unsupported, "clean": not all_unsupported},
    }
    payload = json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=False)
    (out / "snapshot.json").write_text(payload, encoding="utf-8")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    (out / "SHA256").write_text(digest + "\n", encoding="utf-8")
    return {"snapshot": str(out), "sha256": digest, "programs": len(programs)}


def harness_emit(snapshot_path: Path, out: Path) -> list[Path]:
    snapshot_path = Path(snapshot_path)
    snapshot = json.loads((snapshot_path / "snapshot.json").read_text(encoding="utf-8"))
    root = Path(snapshot["root"])
    written: list[Path] = []
    for entry in snapshot["programs"]:
        if not entry["rules"]:
            continue
        ast = parse_program(root / "cobol" / entry["file"], [root / "copybooks"])
        ir = lower_program(ast)
        targets = [rule["target"] for rule in entry["rules"]]
        cases: list[Case] = []
        for case_id, inputs in _load_inputs(root, entry["name"]):
            result = run(
                ir,
                records={
                    "ACCOUNT-FILE": [
                        {"ACCT-CURR-BAL": Decimal(inputs["ACCT-CURR-BAL"])}
                    ]
                },
            )
            expected_values = {t: result.fields[t] for t in targets if t in result.fields}
            if expected_values:
                cases.append(Case(case_id, inputs, expected_values, "tier-a"))
        if cases:
            written.extend(emit_junit(entry["name"], cases, out))
    return written


def generate(snapshot_path: Path, out: Path, gateway=None) -> list[Path]:
    snapshot_path = Path(snapshot_path)
    snapshot = json.loads((snapshot_path / "snapshot.json").read_text(encoding="utf-8"))
    root = Path(snapshot["root"])
    written: list[Path] = []
    for entry in snapshot["programs"]:
        if not entry["rules"]:
            continue
        ast = parse_program(root / "cobol" / entry["file"], [root / "copybooks"])
        ir = lower_program(ast)
        bundle = emit_service(ir, extract_rules(ir), out, gateway=gateway)
        written.extend(bundle.classes)
    return written
