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

import json
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from pathlib import Path

from xray.codegen.compile_gate import javac_path, spring_stubs
from xray.paths import PathEscape, resolve_within

_JAR_GLOB = "junit-platform-console-standalone*.jar"
_NOT_RUN_DETAIL = "no JUnit execution result recorded for this snapshot"


def _int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def junit_telemetry(report: dict | None) -> dict:
    """Project a gate result into the compact shape the API and UI publish."""
    if not report:
        return {
            "mode": "not-run",
            "ok": False,
            "tests": 0,
            "passed": 0,
            "failed": 0,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "duration_seconds": 0.0,
            "suites": [],
            "programs_expected": [],
            "programs_executed": [],
            "vector_counts": {},
            "detail": _NOT_RUN_DETAIL,
        }
    failures = _int(report.get("failures"))
    errors = _int(report.get("errors"))
    return {
        "mode": str(report.get("mode", "not-run")),
        "ok": bool(report.get("ok", False)),
        "tests": _int(report.get("tests")),
        "passed": _int(report.get("passed")),
        "failed": failures + errors,
        "failures": failures,
        "errors": errors,
        "skipped": _int(report.get("skipped")),
        "duration_seconds": round(_float(report.get("duration_seconds")), 6),
        "suites": list(report.get("suites") or []),
        "programs_expected": list(report.get("programs_expected") or []),
        "programs_executed": list(report.get("programs_executed") or []),
        "vector_counts": report.get("vector_counts") or {},
        "detail": str(report.get("detail", "")),
    }


def read_junit_telemetry(snapshot_dir: Path) -> dict:
    """Read ``junit.json`` beside a snapshot; absent or invalid means not-run."""
    try:
        path = resolve_within(snapshot_dir, "junit.json", label="junit telemetry")
    except (PathEscape, OSError, ValueError):
        return junit_telemetry(None)
    if not path.is_file():
        return junit_telemetry(None)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return junit_telemetry(None)
    if not isinstance(data, dict):
        return junit_telemetry(None)
    return junit_telemetry(data)


@dataclass
class JunitReport:
    mode: str
    ok: bool
    tests: int = 0
    passed: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    duration_seconds: float = 0.0
    suites: list[str] = field(default_factory=list)
    suite_results: dict[str, dict] = field(default_factory=dict)
    detail: str = ""
    output: str = ""
    compiled: bool = False
    command: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "mode": self.mode,
            "ok": self.ok,
            "compiled": self.compiled,
            "command": list(self.command),
            "tests": self.tests,
            "passed": self.passed,
            "failures": self.failures,
            "errors": self.errors,
            "skipped": self.skipped,
            "duration_seconds": round(self.duration_seconds, 6),
            "suites": list(self.suites),
            "suite_results": {
                name: dict(values) for name, values in self.suite_results.items()
            },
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


def _read_reports(directory: Path) -> tuple[int, int, int, int, list[str], dict[str, dict], float]:
    suite_results: dict[str, dict] = {}
    duration = 0.0
    for path in sorted(directory.rglob("TEST-*.xml")):
        try:
            root = ElementTree.parse(path).getroot()
        except ElementTree.ParseError:
            continue
        duration += _float(root.get("time"))
        # The XML root is one engine ("JUnit Jupiter"); the class that actually
        # ran is on each testcase, so per-suite counts come from there.
        for case in root.iter("testcase"):
            classname = case.get("classname") or ""
            if not classname:
                continue
            name = classname.rsplit(".", 1)[-1]
            entry = suite_results.setdefault(
                name,
                {
                    "tests": 0,
                    "passed": 0,
                    "failures": 0,
                    "errors": 0,
                    "skipped": 0,
                    "duration_seconds": 0.0,
                },
            )
            entry["tests"] += 1
            entry["duration_seconds"] += _float(case.get("time"))
            if case.find("failure") is not None:
                entry["failures"] += 1
            elif case.find("error") is not None:
                entry["errors"] += 1
            elif case.find("skipped") is not None:
                entry["skipped"] += 1

    tests = sum(entry["tests"] for entry in suite_results.values())
    failures = sum(entry["failures"] for entry in suite_results.values())
    errors = sum(entry["errors"] for entry in suite_results.values())
    skipped = sum(entry["skipped"] for entry in suite_results.values())
    for entry in suite_results.values():
        entry["passed"] = entry["tests"] - entry["failures"] - entry["errors"] - entry["skipped"]
        entry["duration_seconds"] = round(entry["duration_seconds"], 6)
    return tests, failures, errors, skipped, sorted(suite_results), suite_results, round(duration, 6)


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
        stubs = spring_stubs(work)
        try:
            compiled = subprocess.run(
                [javac, "-encoding", "UTF-8", "-d", str(classes), "-cp", str(launcher),
                 *map(str, stubs), *map(str, sources)],
                capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return JunitReport(
                mode="junit",
                ok=False,
                detail=f"javac timed out after {timeout}s before any test ran",
                compiled=False,
            )
        except OSError as exc:
            return JunitReport(
                mode="junit",
                ok=False,
                detail=f"javac could not be started: {exc}",
                compiled=False,
            )
        if compiled.returncode != 0:
            return JunitReport(
                mode="junit",
                ok=False,
                detail=f"javac exited {compiled.returncode} before any test ran",
                output=(compiled.stdout or "") + (compiled.stderr or ""),
                compiled=False,
            )

        reports = work / "reports"
        try:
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
        except subprocess.TimeoutExpired:
            return JunitReport(
                mode="junit",
                ok=False,
                detail=f"JUnit timed out after {timeout}s",
                compiled=True,
            )
        except OSError as exc:
            return JunitReport(
                mode="junit",
                ok=False,
                detail=f"JUnit could not be started: {exc}",
                compiled=True,
            )
        output = (executed.stdout or "") + (executed.stderr or "")
        tests_run, failures, errors, skipped, suites, suite_results, duration = _read_reports(reports)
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
            duration_seconds=duration,
            suites=suites,
            suite_results=suite_results,
            detail=(
                f"JUnit executed {tests_run} case(s) across {len(suites)} class(es) "
                f"in {duration:.3f}s: {failures} failure(s), {errors} error(s), "
                f"{skipped} skipped"
            ),
            output=output,
            compiled=True,
        )
