"""End-to-end backend check: analyze -> emit -> generate -> test execution.

Two structurally different estates are exercised end to end. Each owns a
separate snapshot and Java project, and each gate must execute exactly the
number of golden vectors shipped with the corpus.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xray.codegen.maven_gate import find_maven, find_maven_repo  # noqa: E402
from xray.harness.junit_gate import find_junit_jar  # noqa: E402


CORPORA = [
    {
        "name": "carddemo",
        "root": "fixtures/carddemo",
        "snapshot": "snap",
        "java": "java",
        "programs": {"CBACT04C", "CBTRN02C"},
        "suites": {"CBACT04CEquivalenceTest.java", "CBTRN02CEquivalenceTest.java"},
        "fields_compared": 3,
        "cases_run": 6,
        "tests": 10,
        "vector_counts": {
            "CBACT04C": {"expected": 8, "executed": 8, "passed": 8},
            "CBTRN02C": {"expected": 2, "executed": 2, "passed": 2},
        },
    },
    {
        "name": "commercial-loan",
        "root": "fixtures/corpus_commercial_loan",
        "snapshot": "snap-commercial",
        "java": "java-commercial",
        "programs": {"CLAMORT", "CLFEE", "CLMAIN", "CLPOST", "CLRATE"},
        "suites": {
            "CLAMORTEquivalenceTest.java",
            "CLFEEEquivalenceTest.java",
            "CLMAINEquivalenceTest.java",
            "CLPOSTEquivalenceTest.java",
            "CLRATEEquivalenceTest.java",
        },
        "fields_compared": 5,
        "cases_run": 12,
        "tests": 26,
        "vector_counts": {
            "CLAMORT": {"expected": 2, "executed": 2, "passed": 2},
            "CLFEE": {"expected": 3, "executed": 3, "passed": 3},
            "CLMAIN": {"expected": 15, "executed": 15, "passed": 15},
            "CLPOST": {"expected": 4, "executed": 4, "passed": 4},
            "CLRATE": {"expected": 2, "executed": 2, "passed": 2},
        },
    },
]


def read_evidence(snapshot: Path) -> dict:
    """Return evidence.json after checking it still matches its sidecar digest."""
    path = snapshot / "evidence.json"
    digest = (snapshot / "evidence.json.sha256").read_text().strip()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    return json.loads(path.read_text(encoding="utf-8"))


def run(args: list[str]) -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run([sys.executable, "-m", "xray", *args], cwd=ROOT, env=env,
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(f"command failed: xray {' '.join(args)}")
    print(result.stdout.strip())


def check_corpus(spec: dict, engine: str, jar: Path | None) -> str:
    snapshot = ROOT / "build" / spec["snapshot"]
    java = ROOT / "build" / spec["java"]

    # Generate into an empty directory: on a case-insensitive filesystem a
    # stale file keeps its original casing and javac then rejects the class.
    for stale in (snapshot, java):
        if stale.exists():
            shutil.rmtree(stale)

    run(["analyze", spec["root"], "--out", str(snapshot)])
    run(["harness", "emit", "--snapshot", str(snapshot), "--out", str(java)])
    run(["generate", "--snapshot", str(snapshot), "--out", str(java), "--no-llm"])

    data = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    assert data["coverage"]["clean"], data["coverage"]["unsupported"]
    assert (snapshot / "SHA256").read_text().strip()
    assert (java / "pom.xml").exists()
    junit = {path.name for path in java.rglob("*EquivalenceTest.java")}
    assert spec["suites"] <= junit, (spec["name"], junit)
    assert list(java.rglob("*Service.java")), f"{spec['name']}: no Java services emitted"

    assert (snapshot / "graph.db").exists(), "no graph.db written"
    evidence = read_evidence(snapshot)
    assert evidence["snapshot"]["sha256"] == data["sha256"]
    assert evidence["rules"] and evidence["java"]["compile"]["ok"]
    assert evidence["equivalence"]["fields_compared"] == spec["fields_compared"]
    assert evidence["equivalence"]["cases_run"] == spec["cases_run"]
    assert str(ROOT.as_posix()) not in (snapshot / "evidence.json").read_text(encoding="utf-8")

    first = (snapshot / "SHA256").read_text().strip()
    run(["analyze", spec["root"], "--out", str(snapshot)])
    second = (snapshot / "SHA256").read_text().strip()
    assert first == second, f"{spec['name']} snapshot is not reproducible: {first} != {second}"

    # Re-analysis writes an analyze-only pack; regenerate so the artifact left
    # on disk carries the Java hashes and compiler verdict too.
    run(["generate", "--snapshot", str(snapshot), "--out", str(java), "--no-llm"])
    refreshed = read_evidence(snapshot)
    assert refreshed["java"]["compile"]["ok"]

    # Compile and execute every equivalence suite. Local pilot runs use the
    # offline Maven build; CI can use the pinned JUnit launcher instead.
    verify = ["harness", "verify", "--snapshot", str(snapshot),
              "--java", str(java), "--tests", str(java), "--engine", engine]
    if engine == "junit":
        verify.extend(["--junit-jar", str(jar)])
    run(verify)
    gate = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    assert gate["mode"] == engine, gate
    assert gate["compiled"] is True, gate
    assert gate["ok"] is True, gate["detail"]
    if engine == "maven":
        assert "mvn -o test" in gate["detail"], gate
    assert gate["tests"] == spec["tests"], gate
    assert gate["expected_tests"] == spec["tests"], gate
    assert gate["failures"] == 0 and gate["errors"] == 0, gate
    assert gate["programs_executed"] == sorted(spec["programs"]), gate
    assert gate["vector_counts"] == spec["vector_counts"], gate["vector_counts"]
    final = read_evidence(snapshot)
    assert final["java"]["compile"]["ok"] is True, final["java"]["compile"]
    assert final["java"]["junit"]["ok"] is True, final["java"]["junit"]
    assert final["java"]["junit"]["mode"] == engine, final["java"]["junit"]
    assert final["java"]["junit"]["tests"] == spec["tests"], final["java"]["junit"]
    assert final["equivalence"]["junit"]["tests"] == spec["tests"]
    assert final["equivalence"]["junit"]["passed"] == spec["tests"]
    for program, counts in spec["vector_counts"].items():
        assert final["equivalence"]["junit"]["vector_counts"][program]["passed"] == counts["passed"]
    assert final["equivalence"]["junit"]["duration_seconds"] > 0

    print(f"e2e[{spec['name']}]: ok programs={len(data['programs'])} sha256={first} "
          f"tests={gate['passed']}/{gate['tests']} suites={', '.join(gate['programs_executed'])}")
    return first


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("auto", "maven", "junit"), default="auto")
    parser.add_argument("--junit-jar", default=None)
    args = parser.parse_args(argv)

    maven_ready = find_maven() is not None and find_maven_repo() is not None
    if args.engine == "maven" and not maven_ready:
        raise SystemExit(
            "offline Maven toolchain not found. Install Maven under build/tools "
            "and seed build/tools/m2 (see docs/MVP_PLAN.md)."
        )
    engine = "maven" if (
        args.engine == "maven" or (args.engine == "auto" and maven_ready)
    ) else "junit"
    jar = None
    if engine == "junit":
        jar = find_junit_jar(args.junit_jar or os.environ.get("XRAY_JUNIT_JAR"))
        if jar is None:
            raise SystemExit(
                "JUnit console launcher not found. Pass --junit-jar, set "
                "XRAY_JUNIT_JAR, or install the offline Maven toolchain."
            )

    for spec in CORPORA:
        check_corpus(spec, engine, jar)

    print(f"e2e: ok engine={engine} corpora={len(CORPORA)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
