"""End-to-end backend check: analyze -> equivalence tests -> Java services."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
    assert list(java.rglob("*EquivalenceTest.java")), "no JUnit tests emitted"
    assert list(java.rglob("*Service.java")), "no Java services emitted"

    first = (snapshot / "SHA256").read_text().strip()
    run(["analyze", "fixtures/carddemo", "--out", str(snapshot)])
    second = (snapshot / "SHA256").read_text().strip()
    assert first == second, f"snapshot is not reproducible: {first} != {second}"

    print(f"e2e: ok programs={len(data['programs'])} sha256={first}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
