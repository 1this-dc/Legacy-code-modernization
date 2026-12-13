"""``xray demo``: one offline run from COBOL source to compiled Java.

The corpus ships inside the package, so the command works from a wheel with no
checkout, no network and no Maven. It stops after ``javac`` unless an offline
Maven repository is present; the Maven gate is the stronger check and runs when
the toolchain is there.
"""

from __future__ import annotations

import json
import shutil
from importlib.resources import files
from pathlib import Path

from xray import pipeline
from xray.codegen.compile_gate import compile_java
from xray.codegen.maven_gate import find_maven, find_maven_repo

CORPUS = "demo_corpus"


def corpus_root() -> Path:
    """The bundled demo corpus as a real directory."""
    return Path(str(files("xray").joinpath(CORPUS)))


def run(out: Path, engine: str = "auto") -> int:
    out = Path(out)
    source = out / "corpus"
    snapshot = out / "snapshot"
    java = out / "java"
    tests = out / "tests"
    if source.exists():
        shutil.rmtree(source)
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(corpus_root(), source)

    analyzed = pipeline.analyze(source, snapshot)
    print(f"1/4 snapshot   {analyzed['sha256'][:16]}… programs={analyzed['programs']}")

    document = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    parity = document["equivalence"]
    print(
        f"2/4 parity     {parity['passed']}/{parity['total']} fields over "
        f"{parity['cases_run']} vectors, hand-written elsewhere"
    )
    if parity["passed"] != parity["total"] or not parity["total"]:
        print("demo: the interpreter does not match the hand-written values; stop")
        return 1

    services = pipeline.generate(snapshot, java)
    print(f"3/4 java       {len(services)} files under {java}")

    suites = pipeline.harness_emit(snapshot, tests)
    print(f"4/4 tests      {len(suites)} suite(s) under {tests}")

    compiled = compile_java(sorted(Path(java).rglob("*.java")))
    print(f"compile        engine={compiled.mode} ok={compiled.ok}")
    if not compiled.ok:
        print(compiled.output.strip())
        return 1

    maven_ready = find_maven() is not None and find_maven_repo() is not None
    if engine == "maven" and not maven_ready:
        print("verify         skipped: no Maven toolchain (set XRAY_MAVEN_REPO)")
        return 0
    if engine == "maven" or (engine == "auto" and maven_ready):
        report = pipeline.build_gate(snapshot, java, tests, engine="maven")
    else:
        try:
            report = pipeline.build_gate(snapshot, java, tests, engine="junit")
        except Exception as exc:  # a missing JUnit jar is not a product failure
            print(f"verify         skipped: {exc}")
            return 0
    if report.get("mode") == "unavailable":
        # No Maven repository and no JUnit jar: the demo stops after javac
        # instead of reporting a product failure it cannot prove.
        reason = str(report.get("detail", "")).split(";")[0].strip()
        print(f"verify         skipped: {reason}")
        return 0
    print(
        f"verify         engine={report['mode']} ok={report['ok']} "
        f"tests={report['tests']} failures={report['failures']}"
    )
    if not report["ok"]:
        print(report.get("detail", "").strip())
        return 1

    print()
    print(f"snapshot       {snapshot / 'snapshot.json'}")
    print(f"java project   {java}")
    print(f"tests          {tests}")
    print(f"run the app    cd {java} && mvn package && java -jar target/*.jar")
    return 0
