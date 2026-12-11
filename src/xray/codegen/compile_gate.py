"""Compile gate for emitted Java.

Runs the real ``javac`` when a JDK is installed and falls back to a parse-level
check (javalang plus duplicate-declaration and reserved-word scans) when it is
not. The report always says which mode ran, so a caller can never mistake a
parse for a compile.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from xray.codegen.java_emitter import JAVA_RESERVED

_DECLARED = re.compile(r"BigDecimal\s+(\w+)\s*=")

_SERVICE_STUB = """package org.springframework.stereotype;

public @interface Service {}
"""


def service_stub(directory: Path) -> Path:
    """Write the Spring annotation stub the emitted services import."""
    stub = Path(directory) / "stubs" / "org" / "springframework" / "stereotype" / "Service.java"
    stub.parent.mkdir(parents=True, exist_ok=True)
    stub.write_text(_SERVICE_STUB, encoding="utf-8")
    return stub


@dataclass
class CompileReport:
    mode: str
    ok: bool
    files: list[Path] = field(default_factory=list)
    output: str = ""
    detail: str = ""


def javac_path() -> str | None:
    """Return the javac executable, honouring JAVA_HOME before PATH."""
    home = os.environ.get("JAVA_HOME")
    if home:
        for name in ("javac.exe", "javac"):
            candidate = Path(home) / "bin" / name
            if candidate.is_file():
                return str(candidate)
    return shutil.which("javac")


def _parse_fallback(files: list[Path]) -> CompileReport:
    try:
        import javalang
    except ImportError as exc:  # pragma: no cover - depends on the host
        return CompileReport(
            mode="unavailable",
            ok=False,
            files=files,
            output=str(exc),
            detail="no javac and no javalang: cannot verify the emitted Java",
        )

    errors: list[str] = []
    for path in files:
        source = path.read_text(encoding="utf-8")
        try:
            javalang.parse.parse(source)
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        declared = _DECLARED.findall(source)
        duplicates = sorted({name for name in declared if declared.count(name) > 1})
        if duplicates:
            errors.append(f"{path.name}: duplicate local declarations {duplicates}")
        reserved = sorted(set(declared) & JAVA_RESERVED)
        if reserved:
            errors.append(f"{path.name}: reserved words used as variables {reserved}")

    return CompileReport(
        mode="javalang",
        ok=not errors,
        files=files,
        output="\n".join(errors),
        detail="javac is not installed; parsed with javalang and checked declarations",
    )


def compile_java(files: list[Path], workdir: Path | None = None) -> CompileReport:
    """Compile every emitted service; the Spring annotation is stubbed."""
    paths = [Path(path) for path in files]
    javac = javac_path()
    if javac is None:
        return _parse_fallback(paths)
    if not paths:
        return CompileReport(mode="javac", ok=False, files=[], detail="no Java files to compile")

    with tempfile.TemporaryDirectory(prefix="xray-javac-") as temporary:
        root = Path(temporary)
        stub = service_stub(root)
        classes = root / "classes"
        classes.mkdir()
        command = [javac, "-encoding", "UTF-8", "-d", str(classes), str(stub), *map(str, paths)]
        try:
            completed = subprocess.run(
                command, capture_output=True, text=True, timeout=120
            )
        except subprocess.TimeoutExpired:
            return CompileReport(
                mode="javac",
                ok=False,
                files=paths,
                output="javac timed out after 120s",
                detail="javac timed out after 120s",
            )
        except OSError as exc:
            return CompileReport(
                mode="javac",
                ok=False,
                files=paths,
                output=str(exc),
                detail="javac could not be started",
            )
        output = (completed.stdout or "") + (completed.stderr or "")
        return CompileReport(
            mode="javac",
            ok=completed.returncode == 0,
            files=paths,
            output=output,
            detail="javac reported zero errors" if completed.returncode == 0
            else f"javac exited {completed.returncode}",
        )
