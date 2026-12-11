"""The gate must actually execute both suites, and must fail on drift.

The second test is the point of the gate: it edits one expected value in the
emitted suite and requires JUnit, not a string check, to report the failure.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from xray import pipeline
from xray.harness.junit_gate import find_junit_jar

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"
JAR = find_junit_jar()

pytestmark = pytest.mark.skipif(
    JAR is None,
    reason="junit-platform-console-standalone jar not available; set XRAY_JUNIT_JAR",
)


def _build(base: Path) -> tuple[Path, Path, Path]:
    snapshot = base / "snap"
    java = base / "java"
    tests = base / "tests"
    pipeline.analyze(FX, snapshot)
    pipeline.generate(snapshot, java)
    pipeline.harness_emit(snapshot, tests)
    return snapshot, java, tests


def test_gate_executes_both_equivalence_suites(tmp_path):
    snapshot, java, tests = _build(tmp_path)
    report = pipeline.junit_gate(snapshot, java, tests, jar=JAR)

    assert report["ok"] is True, report["output"]
    assert report["mode"] == "junit"
    assert report["tests"] == 10, report
    assert report["failures"] == 0 and report["errors"] == 0
    assert report["programs_executed"] == ["CBACT04C", "CBTRN02C"]

    recorded = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    assert recorded["ok"] is True and recorded["tests"] == 10
    evidence = json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))
    assert evidence["java"]["junit"]["ok"] is True
    assert evidence["java"]["junit"]["tests"] == 10
    assert evidence["java"]["junit"]["failures"] == 0


def test_gate_accepts_the_snapshot_json_file(tmp_path):
    snapshot, java, tests = _build(tmp_path)
    report = pipeline.junit_gate(snapshot / "snapshot.json", java, tests, jar=JAR)

    assert report["ok"] is True, report["detail"]
    assert (snapshot / "junit.json").exists()


def test_gate_fails_when_one_expected_value_drifts(tmp_path):
    snapshot, java, tests = _build(tmp_path)
    target = next(tests.rglob("CBTRN02CEquivalenceTest.java"))
    drifted = target.read_text(encoding="utf-8").replace(
        'new BigDecimal("1250.75")', 'new BigDecimal("1250.76")'
    )
    assert drifted != target.read_text(encoding="utf-8")
    target.write_text(drifted, encoding="utf-8")

    report = pipeline.junit_gate(snapshot, java, tests, jar=JAR)

    assert report["ok"] is False
    assert report["failures"] >= 1
    assert report["tests"] == 10
    assert "1250.75" in report["output"]
    evidence = json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))
    assert evidence["java"]["junit"]["ok"] is False


def test_gate_reports_unavailable_without_a_launcher(tmp_path):
    snapshot, java, tests = _build(tmp_path)
    report = pipeline.junit_gate(snapshot, java, tests, jar=tmp_path / "missing.jar")
    assert report["mode"] == "unavailable"
    assert report["ok"] is False
    assert "XRAY_JUNIT_JAR" in report["detail"]


def test_gate_records_exact_per_program_vector_counts(tmp_path):
    snapshot, java, tests = _build(tmp_path)
    report = pipeline.junit_gate(snapshot, java, tests, jar=JAR)

    assert report["ok"] is True, report["detail"]
    assert report["expected_tests"] == 10
    assert report["tests"] == 10
    assert report["vector_counts"] == {
        "CBACT04C": {"expected": 8, "executed": 8, "passed": 8},
        "CBTRN02C": {"expected": 2, "executed": 2, "passed": 2},
    }
    assert report["duration_seconds"] > 0
    assert report["suite_results"]["CBACT04CEquivalenceTest"]["tests"] == 8
    assert report["suite_results"]["CBTRN02CEquivalenceTest"]["passed"] == 2


def test_gate_fails_when_one_vector_is_dropped(tmp_path):
    snapshot, java, tests = _build(tmp_path)
    target = next(tests.rglob("CBTRN02CEquivalenceTest.java"))
    lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if 'Arguments.of("T2"' in line)
    assert lines[index - 1].rstrip().endswith(",")
    lines[index - 1] = lines[index - 1].rstrip()[:-1] + "\n"
    del lines[index]
    target.write_text("".join(lines), encoding="utf-8")

    report = pipeline.junit_gate(snapshot, java, tests, jar=JAR)

    assert report["ok"] is False
    assert report["tests"] == 9
    assert report["vector_counts"]["CBTRN02C"] == {
        "expected": 2,
        "executed": 1,
        "passed": 1,
    }
    assert "vector count" in report["detail"].lower()

    recorded = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    assert recorded["vector_counts"]["CBTRN02C"]["executed"] == 1
    evidence = json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))
    assert evidence["equivalence"]["junit"]["tests"] == 9
    assert evidence["equivalence"]["junit"]["vector_counts"]["CBTRN02C"]["passed"] == 1
