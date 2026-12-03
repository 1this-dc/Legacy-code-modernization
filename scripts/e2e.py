"""End-to-end backend check: analyze -> emit -> generate -> test execution."""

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

    build = ROOT / "build"
    snapshot = build / "snap"
    java = build / "java"

    # Generate into an empty directory: on a case-insensitive filesystem a
    # stale file keeps its original casing and javac then rejects the class.
    for stale in (snapshot, java):
        if stale.exists():
            shutil.rmtree(stale)

    run(["analyze", "fixtures/carddemo", "--out", str(snapshot)])
    run(["harness", "emit", "--snapshot", str(snapshot), "--out", str(java)])
    run(["generate", "--snapshot", str(snapshot), "--out", str(java), "--no-llm"])

    data = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    assert data["coverage"]["clean"], data["coverage"]["unsupported"]
    assert (snapshot / "SHA256").read_text().strip()
    assert (java / "pom.xml").exists()
    junit = {path.name for path in java.rglob("*EquivalenceTest.java")}
    assert {"CBACT04CEquivalenceTest.java", "CBTRN02CEquivalenceTest.java"} <= junit, junit
    assert list(java.rglob("*Service.java")), "no Java services emitted"

    assert (snapshot / "graph.db").exists(), "no graph.db written"
    evidence_path = snapshot / "evidence.json"
    evidence_digest = (snapshot / "evidence.json.sha256").read_text().strip()
    assert hashlib.sha256(evidence_path.read_bytes()).hexdigest() == evidence_digest
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert evidence["snapshot"]["sha256"] == data["sha256"]
    assert evidence["rules"] and evidence["java"]["compile"]["ok"]
    assert evidence["equivalence"]["fields_compared"] == 3
    assert evidence["equivalence"]["cases_run"] == 6
    assert str(ROOT.as_posix()) not in evidence_path.read_text(encoding="utf-8")

    first = (snapshot / "SHA256").read_text().strip()
    run(["analyze", "fixtures/carddemo", "--out", str(snapshot)])
    second = (snapshot / "SHA256").read_text().strip()
    assert first == second, f"snapshot is not reproducible: {first} != {second}"

    # Re-analysis writes an analyze-only pack; regenerate so the artifact left
    # on disk carries the Java hashes and compiler verdict too.
    run(["generate", "--snapshot", str(snapshot), "--out", str(java), "--no-llm"])
    refreshed = json.loads(evidence_path.read_text(encoding="utf-8"))
    refreshed_digest = (snapshot / "evidence.json.sha256").read_text().strip()
    assert hashlib.sha256(evidence_path.read_bytes()).hexdigest() == refreshed_digest
    assert refreshed["java"]["compile"]["ok"]

    # Compile and execute both equivalence suites. Local pilot runs use the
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
    assert gate["tests"] == 10, gate
    assert gate["expected_tests"] == 10, gate
    assert gate["failures"] == 0 and gate["errors"] == 0, gate
    assert gate["programs_executed"] == ["CBACT04C", "CBTRN02C"], gate
    assert gate["vector_counts"] == {
        "CBACT04C": {"expected": 8, "executed": 8, "passed": 8},
        "CBTRN02C": {"expected": 2, "executed": 2, "passed": 2},
    }, gate["vector_counts"]
    final = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert final["java"]["compile"]["ok"] is True, final["java"]["compile"]
    assert final["java"]["junit"]["ok"] is True, final["java"]["junit"]
    assert final["java"]["junit"]["mode"] == engine, final["java"]["junit"]
    assert final["java"]["junit"]["tests"] == 10, final["java"]["junit"]
    assert final["equivalence"]["junit"]["tests"] == 10, final["equivalence"]["junit"]
    assert final["equivalence"]["junit"]["passed"] == 10, final["equivalence"]["junit"]
    assert final["equivalence"]["junit"]["vector_counts"]["CBACT04C"]["passed"] == 8
    assert final["equivalence"]["junit"]["duration_seconds"] > 0
    final_digest = (snapshot / "evidence.json.sha256").read_text().strip()
    assert hashlib.sha256(evidence_path.read_bytes()).hexdigest() == final_digest

    print(f"e2e: ok engine={engine} programs={len(data['programs'])} sha256={first} "
          f"tests={gate['passed']}/{gate['tests']} "
          f"suites={', '.join(gate['programs_executed'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
