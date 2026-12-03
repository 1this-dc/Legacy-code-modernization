"""End-to-end backend check: analyze -> emit -> generate -> JUnit execution."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xray.harness.junit_gate import find_junit_jar  # noqa: E402

JUNIT_URL = (
    "https://repo1.maven.org/maven2/org/junit/platform/"
    "junit-platform-console-standalone/1.10.2/"
    "junit-platform-console-standalone-1.10.2.jar"
)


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


def junit_launcher() -> Path:
    """A repo-level e2e must execute the suites, not skip them."""
    launcher = find_junit_jar()
    if launcher is None:
        raise SystemExit(
            "JUnit console launcher not found. Download it once with:\n"
            f"  curl -fL -o junit-platform-console-standalone-1.10.2.jar {JUNIT_URL}\n"
            "then set XRAY_JUNIT_JAR to that file (see docs/MVP_PLAN.md)."
        )
    return launcher


def main() -> int:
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

    # Compile and execute both equivalence suites through the real launcher.
    # This runs last so the evidence left on disk carries the measured verdict.
    launcher = junit_launcher()
    run(["harness", "verify", "--snapshot", str(snapshot),
         "--java", str(java), "--tests", str(java),
         "--junit-jar", str(launcher)])
    gate = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    assert gate["mode"] == "junit", gate
    assert gate["ok"] is True, gate["detail"]
    assert gate["tests"] == 10, gate
    assert gate["failures"] == 0 and gate["errors"] == 0, gate
    assert gate["programs_executed"] == ["CBACT04C", "CBTRN02C"], gate
    final = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert final["java"]["junit"]["ok"] is True, final["java"]["junit"]
    assert final["java"]["junit"]["tests"] == 10, final["java"]["junit"]
    final_digest = (snapshot / "evidence.json.sha256").read_text().strip()
    assert hashlib.sha256(evidence_path.read_bytes()).hexdigest() == final_digest

    print(f"e2e: ok programs={len(data['programs'])} sha256={first} "
          f"junit={gate['passed']}/{gate['tests']} "
          f"suites={', '.join(gate['programs_executed'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
