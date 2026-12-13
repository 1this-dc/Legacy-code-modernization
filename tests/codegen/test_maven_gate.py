"""The generated Spring Boot project must pass a real offline Maven test run.

The javac gate only proves that the service classes and JUnit sources parse. It
does not resolve ``@Service``, does not build a test classpath and does not run
Surefire. These tests require the emitted project to be a genuine Maven project
whose dependencies are already in the local repository.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from xray import pipeline
from xray.codegen.java_emitter import emit_service
from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.ir.lower import lower_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _emit(tmp_path: Path) -> Path:
    program = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    bundle = emit_service(program, extract_rules(program), tmp_path / "project")
    return bundle.root


def test_emitted_project_has_real_spring_boot_maven_dependencies(tmp_path):
    root = _emit(tmp_path)
    pom = (root / "pom.xml").read_text(encoding="utf-8")

    assert "spring-boot-starter-web" in pom
    assert "spring-boot-maven-plugin" in pom
    assert "junit-jupiter" in pom
    assert "maven-surefire-plugin" in pom
    assert "<maven.compiler.release>21</maven.compiler.release>" in pom

    money = root / "src/main/java/com/acme/modernized/Money.java"
    assert money.is_file(), "the Maven project must carry a BigDecimal utility"
    source = money.read_text(encoding="utf-8")
    assert "BigDecimal" in source
    assert "RoundingMode" in source


def test_maven_gate_runs_offline_and_executes_all_vectors(tmp_path):
    from xray.codegen.maven_gate import find_maven, find_maven_repo

    if find_maven() is None:
        pytest.skip("Maven is not installed under build/tools or PATH")
    if find_maven_repo() is None:
        pytest.skip("offline Maven repository is not seeded")

    snapshot = tmp_path / "snap"
    project = tmp_path / "project"
    pipeline.analyze(FX, snapshot)
    pipeline.generate(snapshot, project)
    pipeline.harness_emit(snapshot, project)

    report = pipeline.maven_gate(snapshot, project)

    assert report["mode"] == "maven", report
    assert report["compiled"] is True, report
    assert report["ok"] is True, report["output"]
    assert report["tests"] == 10, report
    assert report["passed"] == 10, report
    assert report["failures"] == 0 and report["errors"] == 0, report
    assert report["vector_counts"]["CBACT04C"] == {
        "expected": 8,
        "executed": 8,
        "passed": 8,
    }
    assert report["vector_counts"]["CBTRN02C"] == {
        "expected": 2,
        "executed": 2,
        "passed": 2,
    }
    assert "Tests run: 10, Failures: 0" in report["output"]
    assert "BUILD SUCCESS" in report["output"]
    assert "-o" in report["command"]
    assert any(part.startswith("-Dmaven.repo.local=") for part in report["command"])

    recorded = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    assert recorded["mode"] == "maven"
    assert recorded["tests"] == 10

    evidence = json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))
    assert evidence["java"]["compile"]["mode"] == "maven"
    assert evidence["java"]["junit"]["mode"] == "maven"
    assert evidence["equivalence"]["junit"]["tests"] == 10


def test_discovery_prefers_build_tools_without_path_or_maven_home(tmp_path, monkeypatch):
    """A checkout's build/tools must resolve even when mvn is not on PATH.

    This is the CI shape: the pinned launcher and the offline repository live
    under build/tools while neither PATH nor MAVEN_HOME is set. The launcher is
    created under both names so the assertions hold on Windows and Linux.
    """
    from xray.codegen import maven_gate

    bin_dir = tmp_path / "build" / "tools" / "apache-maven-3.9.9" / "bin"
    bin_dir.mkdir(parents=True)
    for name in ("mvn", "mvn.cmd"):
        (bin_dir / name).write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    repository = tmp_path / "build" / "tools" / "m2"
    (repository / "org" / "apache").mkdir(parents=True)

    monkeypatch.setattr(maven_gate, "_ROOT", tmp_path)
    monkeypatch.delenv("XRAY_MAVEN", raising=False)
    monkeypatch.delenv("XRAY_MAVEN_REPO", raising=False)
    monkeypatch.delenv("MAVEN_HOME", raising=False)
    monkeypatch.setenv("PATH", "")

    found = maven_gate.find_maven()
    assert found is not None, "build/tools Maven must be found without PATH or MAVEN_HOME"
    assert found.parent == bin_dir
    assert found.name in {"mvn", "mvn.cmd"}
    assert maven_gate.find_maven_repo() == repository


def test_explicit_maven_override_wins_over_project_tooling(tmp_path, monkeypatch):
    from xray.codegen import maven_gate

    custom = tmp_path / "custom-maven" / "mvn"
    custom.parent.mkdir(parents=True)
    custom.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    monkeypatch.setenv("XRAY_MAVEN", str(custom))
    assert maven_gate.find_maven() == custom


def test_maven_gate_runs_the_second_corpus_and_call_subprogram(tmp_path):
    from xray.codegen.maven_gate import find_maven, find_maven_repo

    if find_maven() is None:
        pytest.skip("Maven is not installed under build/tools or PATH")
    if find_maven_repo() is None:
        pytest.skip("offline Maven repository is not seeded")

    snapshot = tmp_path / "snap"
    project = tmp_path / "project"
    corpus = Path(__file__).resolve().parents[2] / "fixtures/loans"
    pipeline.analyze(corpus, snapshot)
    pipeline.generate(snapshot, project)
    pipeline.harness_emit(snapshot, project)

    report = pipeline.maven_gate(snapshot, project)

    assert report["mode"] == "maven", report
    assert report["ok"] is True, report["output"]
    assert report["tests"] == 11, report
    assert report["passed"] == 11, report
    assert report["vector_counts"]["LNMAIN"] == {
        "expected": 9,
        "executed": 9,
        "passed": 9,
    }
    assert report["vector_counts"]["LNINT"] == {
        "expected": 2,
        "executed": 2,
        "passed": 2,
    }
    assert "Tests run: 11, Failures: 0" in report["output"]
    assert "BUILD SUCCESS" in report["output"]


def test_maven_gate_runs_the_commercial_loan_estate_corpus(tmp_path):
    from xray.codegen.maven_gate import find_maven, find_maven_repo

    if find_maven() is None:
        pytest.skip("Maven is not installed under build/tools or PATH")
    if find_maven_repo() is None:
        pytest.skip("offline Maven repository is not seeded")

    snapshot = tmp_path / "snap"
    project = tmp_path / "project"
    corpus = Path(__file__).resolve().parents[2] / "fixtures/corpus_commercial_loan"
    pipeline.analyze(corpus, snapshot)
    pipeline.generate(snapshot, project)
    pipeline.harness_emit(snapshot, project)

    report = pipeline.maven_gate(snapshot, project)

    assert report["mode"] == "maven", report
    assert report["ok"] is True, report["output"]
    assert report["tests"] == 26, report
    assert report["passed"] == 26, report
    assert report["failures"] == 0 and report["errors"] == 0, report
    assert report["programs_executed"] == [
        "CLAMORT", "CLFEE", "CLMAIN", "CLPOST", "CLRATE"
    ], report["programs_executed"]
    assert report["vector_counts"] == {
        "CLAMORT": {"expected": 2, "executed": 2, "passed": 2},
        "CLFEE": {"expected": 3, "executed": 3, "passed": 3},
        "CLMAIN": {"expected": 15, "executed": 15, "passed": 15},
        "CLPOST": {"expected": 4, "executed": 4, "passed": 4},
        "CLRATE": {"expected": 2, "executed": 2, "passed": 2},
    }, report["vector_counts"]
    assert "Tests run: 26, Failures: 0" in report["output"]
    assert "BUILD SUCCESS" in report["output"]

    recorded = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    assert recorded["mode"] == "maven"
    assert recorded["tests"] == 26
    assert recorded["programs_executed"] == [
        "CLAMORT", "CLFEE", "CLMAIN", "CLPOST", "CLRATE"
    ]
