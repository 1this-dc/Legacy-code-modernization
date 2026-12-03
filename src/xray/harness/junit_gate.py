"""Execute the emitted equivalence suites with the real JUnit 5 launcher.

The compile gate proves the generated Java parses; this gate proves it agrees
with the legacy values. It compiles the services together with their
``*EquivalenceTest`` classes, runs them through the JUnit Platform console
launcher and reads the XML the launcher writes, so a green result means the
parameterised cases actually executed.

The launcher is a single standalone jar. It is looked up from ``XRAY_JUNIT_JAR``,
``$JAVA_HOME/lib`` or ``build/tools``; when it is absent the report says
``unavailable`` instead of pretending a parse was a run.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from pathlib import Path

from xray.codegen.compile_gate import javac_path, service_stub

_JAR_GLOB = "junit-platform-console-standalone*.jar"


@dataclass
class JunitReport:
    mode: str
    ok: bool
    tests: int = 0
    passed: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    suites: list[str] = field(default_factory=list)
    detail: str = ""
    output: str = ""

    def as_dict(self) -> dict:
        return {
            "mode": self.mode,
            "ok": self.ok,
            "tests": self.tests,
            "passed": self.passed,
            "failures": self.failures,
            "errors": self.errors,
            "skipped": self.skipped,
            "suites": list(self.suites),
            "detail": self.detail,
            "output": self.output[-4000:],
        }


def find_junit_jar(explicit: str | Path | None = None) -> Path | None:
    """Locate the console launcher without downloading anything."""
    candidates: list[Path] = []
    if explicit:
        # An explicit path is a contract: never silently fall back to another jar.
        target = Path(explicit)
        return target if target.is_file() else None
    env = os.environ.get("XRAY_JUNIT_JAR")
    if env:
        candidates.append(Path(env))
    home = os.environ.get("JAVA_HOME")
    if home:
        candidates.extend(sorted((Path(home) / "lib").glob(_JAR_GLOB)))
    candidates.extend(sorted((Path.cwd() / "build" / "tools").glob(_JAR_GLOB)))
    candidates.extend(
        sorted((Path(__file__).resolve().parents[3] / "build" / "tools").glob(_JAR_GLOB))
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def java_path() -> str | None:
    home = os.environ.get("JAVA_HOME")
    if home:
        for name in ("java.exe", "java"):
            candidate = Path(home) / "bin" / name
            if candidate.is_file():
                return str(candidate)
    return shutil.which("java")


def _read_reports(directory: Path) -> tuple[int, int, int, int, list[str]]:
    tests = failures = errors = skipped = 0
    suites: list[str] = []
    for path in sorted(directory.rglob("TEST-*.xml")):
        try:
            root = ElementTree.parse(path).getroot()
        except ElementTree.ParseError:
            continue
        tests += int(root.get("tests", 0))
        failures += int(root.get("failures", 0))
        errors += int(root.get("errors", 0))
        skipped += int(root.get("skipped", 0))
        # The XML root is one engine ("JUnit Jupiter"); the class that actually
        # ran is on each testcase.
        for case in root.iter("testcase"):
            classname = case.get("classname") or ""
            if classname:
                suites.append(classname.rsplit(".", 1)[-1])
    return tests, failures, errors, skipped, sorted(set(suites))


def run_junit(services: list[Path], tests: list[Path], jar: str | Path | None = None,
              timeout: int = 300) -> JunitReport:
    """Compile and execute the suites; return measured, not assumed, results."""
    launcher = find_junit_jar(jar)
    if launcher is None:
        return JunitReport(
            mode="unavailable",
            ok=False,
            detail=f"JUnit console launcher not found ({_JAR_GLOB}); "
            "set XRAY_JUNIT_JAR to run the gate",
        )
    javac = javac_path()
    java = java_path()
    if javac is None or java is None:
        return JunitReport(
            mode="unavailable",
            ok=False,
            detail="no JDK on JAVA_HOME or PATH; cannot execute the equivalence suites",
        )
    sources = [Path(path) for path in services] + [Path(path) for path in tests]
    if not services or not tests:
        return JunitReport(
            mode="junit",
            ok=False,
            detail=f"nothing to execute: {len(services)} service file(s), "
            f"{len(tests)} test file(s)",
        )

    with tempfile.TemporaryDirectory(prefix="xray-junit-") as temporary:
        work = Path(temporary)
        classes = work / "classes"
        classes.mkdir()
        stub = service_stub(work)
        compiled = subprocess.run(
            [javac, "-encoding", "UTF-8", "-d", str(classes), "-cp", str(launcher),
             str(stub), *map(str, sources)],
            capture_output=True, text=True, timeout=timeout,
        )
        if compiled.returncode != 0:
            return JunitReport(
                mode="junit",
                ok=False,
                detail=f"javac exited {compiled.returncode} before any test ran",
                output=(compiled.stdout or "") + (compiled.stderr or ""),
            )

        reports = work / "reports"
        executed = subprocess.run(
            [java, "-jar", str(launcher), "execute",
             "--class-path", str(classes),
             "--scan-class-path",
             "--reports-dir", str(reports),
             "--disable-banner",
             "--details=summary",
             "--fail-if-no-tests"],
            capture_output=True, text=True, timeout=timeout,
        )
        output = (executed.stdout or "") + (executed.stderr or "")
        tests_run, failures, errors, skipped, suites = _read_reports(reports)
        ok = (
            executed.returncode == 0
            and tests_run > 0
            and failures == 0
            and errors == 0
        )
        return JunitReport(
            mode="junit",
            ok=ok,
            tests=tests_run,
            passed=tests_run - failures - errors - skipped,
            failures=failures,
            errors=errors,
            skipped=skipped,
            suites=suites,
            detail=(
                f"JUnit executed {tests_run} case(s) across {len(suites)} class(es): "
                f"{failures} failure(s), {errors} error(s), {skipped} skipped"
            ),
            output=output,
        )
