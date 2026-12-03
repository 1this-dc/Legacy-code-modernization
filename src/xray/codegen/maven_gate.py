"""Real offline Maven gate for the emitted Spring Boot project.

The javac gate is deliberately cheap: it stubs ``@Service`` and compiles with
the JUnit console jar. This gate resolves the actual Spring Boot and JUnit
dependency graph from a pre-seeded local repository, compiles ``src/main`` and
``src/test`` with Maven, and lets Surefire execute the generated
``*EquivalenceTest`` classes. It never downloads: the command always carries
``-o`` and an explicit ``-Dmaven.repo.local=...``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from xray.harness.junit_gate import JunitReport, _read_reports

_ROOT = Path(__file__).resolve().parents[3]


def _search_roots() -> list[Path]:
    """Project roots in source checkouts and installed-wheel subprocesses."""
    roots = [_ROOT]
    for candidate in (Path.cwd(), *Path.cwd().parents):
        if candidate not in roots:
            roots.append(candidate)
    return roots


def find_maven() -> Path | None:
    """Locate the project-local Maven launcher, never a downloaded plugin."""
    explicit = os.environ.get("XRAY_MAVEN")
    if explicit:
        target = Path(explicit)
        return target if target.is_file() else None
    home = os.environ.get("MAVEN_HOME")
    candidates: list[Path] = []
    if home:
        candidates.extend((Path(home) / "bin" / "mvn", Path(home) / "bin" / "mvn.cmd"))
    names = ("mvn.cmd", "mvn") if os.name == "nt" else ("mvn", "mvn.cmd")
    for root in _search_roots():
        for directory in sorted((root / "build" / "tools").glob("apache-maven-*")):
            candidates.extend(directory / "bin" / name for name in names)
        for name in names:
            candidates.append(root / ".tools" / "maven" / "bin" / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    found = shutil.which("mvn")
    return Path(found) if found else None


def find_maven_repo() -> Path | None:
    """Return a non-empty local repository suitable for ``mvn -o``."""
    explicit = os.environ.get("XRAY_MAVEN_REPO")
    if explicit:
        target = Path(explicit)
        return target if target.is_dir() else None
    candidates: list[Path] = []
    for root in _search_roots():
        candidates.extend((root / "build" / "tools" / "m2", root / ".m2" / "repository"))
    candidates.append(Path.home() / ".m2" / "repository")
    for candidate in candidates:
        try:
            if candidate.is_dir() and any(candidate.iterdir()):
                return candidate
        except OSError:
            continue
    return None


def stage_project(java_dir: Path, tests_dir: Path, work: Path) -> Path:
    """Copy the emitted project into a clean Maven workspace."""
    java_dir = Path(java_dir)
    tests_dir = Path(tests_dir)
    project = Path(work) / "project"
    project.mkdir(parents=True, exist_ok=True)
    pom = java_dir / "pom.xml"
    if not pom.is_file():
        raise FileNotFoundError(f"no pom.xml in {java_dir}")
    shutil.copy2(pom, project / "pom.xml")
    for source, target in (
        (java_dir / "src" / "main" / "java", project / "src" / "main" / "java"),
        (tests_dir / "src" / "test" / "java", project / "src" / "test" / "java"),
    ):
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
    return project


def run_maven_test(project: Path, repo: str | Path | None = None,
                   timeout: int = 600) -> JunitReport:
    """Run ``mvn -o test`` and parse Surefire's measured results."""
    project = Path(project)
    maven = find_maven()
    if maven is None:
        return JunitReport(
            mode="unavailable",
            ok=False,
            detail="Maven not found; install it under build/tools or set XRAY_MAVEN",
        )
    repository = Path(repo) if repo is not None else find_maven_repo()
    if repository is None:
        return JunitReport(
            mode="unavailable",
            ok=False,
            detail="offline Maven repository not found; set XRAY_MAVEN_REPO",
        )
    if not (project / "pom.xml").is_file():
        return JunitReport(
            mode="maven",
            ok=False,
            detail=f"no pom.xml in Maven project {project}",
        )

    command = [
        str(maven),
        "-o",
        "-B",
        "-ntp",
        f"-Dmaven.repo.local={repository}",
        "test",
    ]
    env = dict(os.environ)
    if not env.get("JAVA_HOME"):
        from xray.codegen.compile_gate import javac_path

        javac = javac_path()
        if javac:
            env["JAVA_HOME"] = str(Path(javac).resolve().parents[1])
    try:
        completed = subprocess.run(
            command,
            cwd=project,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        return JunitReport(
            mode="maven",
            ok=False,
            detail=f"mvn -o test timed out after {timeout}s",
            output=str(error),
            command=command,
        )

    output = (completed.stdout or "") + (completed.stderr or "")
    reports = project / "target" / "surefire-reports"
    tests, failures, errors, skipped, suites, suite_results, duration = _read_reports(reports)
    compiled = (
        (project / "target" / "classes").is_dir()
        and (project / "target" / "test-classes").is_dir()
    )
    ok = (
        completed.returncode == 0
        and tests > 0
        and failures == 0
        and errors == 0
        and skipped == 0
    )
    return JunitReport(
        mode="maven",
        ok=ok,
        tests=tests,
        passed=tests - failures - errors - skipped,
        failures=failures,
        errors=errors,
        skipped=skipped,
        duration_seconds=duration,
        suites=suites,
        suite_results=suite_results,
        detail=(
            f"mvn -o test exited {completed.returncode}; Surefire ran {tests} "
            f"test(s) across {len(suites)} class(es) in {duration:.3f}s: "
            f"{failures} failure(s), {errors} error(s), {skipped} skipped"
        ),
        output=output[-8000:],
        compiled=compiled,
        command=command,
    )


def run_maven_project(java_dir: Path, tests_dir: Path,
                      repo: str | Path | None = None,
                      timeout: int = 600) -> JunitReport:
    """Stage the split emitter outputs and run them as one Maven project."""
    with tempfile.TemporaryDirectory(prefix="xray-maven-") as temporary:
        try:
            project = stage_project(java_dir, tests_dir, Path(temporary))
        except FileNotFoundError as error:
            return JunitReport(mode="maven", ok=False, detail=str(error))
        return run_maven_test(project, repo=repo, timeout=timeout)
