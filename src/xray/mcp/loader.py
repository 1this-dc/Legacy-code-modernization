"""Contained module loading: size, encoding, extension and path policy.

Fortune-500 source arrives in two encodings. UTF-8 is usual for Git exports;
``cp037`` EBCDIC is what the mainframe still holds. Both are accepted, but
anything that decodes to neither is refused rather than replaced with U+FFFD,
because a silently mangled PIC clause becomes a wrong decimal scale downstream.
"""

from __future__ import annotations

import hashlib
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from xray.cobol.ast_nodes import Program
from xray.cobol.parser import CobolSyntaxError, parse_program
from xray.cobol.preprocess import CopybookNotFound
from xray.ir.lower import lower_program
from xray.ir.model import IrProgram
from xray.mcp.errors import XrayToolError

MAX_MODULE_BYTES = 2 * 1024 * 1024
MODULE_SUFFIXES = (".cbl", ".cob", ".cpy")
_LOG_SUFFIXES = (".csv", ".log", ".txt", ".dat", ".ebc", ".ebcdic")

_EBCDIC_HINT = re.compile(
    r"(IDENTIFICATION\s+DIVISION|PROGRAM-ID|PROCEDURE\s+DIVISION|DATA\s+DIVISION)",
    re.IGNORECASE,
)
_COPY_RE = re.compile(r"^\s*COPY\s+([A-Za-z0-9_-]+)", re.IGNORECASE)
_PRINTABLE = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 "
    ".,;:()'\"+-*/=<>_$\n\r\t@#%&!?[]{}"
)


@dataclass
class LoadedModule:
    display: str
    path: Path
    text: str
    encoding: str
    sha256: str
    copybook_dirs: list[Path]

    @property
    def source_lines(self) -> int:
        return len(self.text.splitlines())

    def copybooks(self) -> list[str]:
        names = {
            match.group(1).upper()
            for line in self.text.splitlines()
            if (match := _COPY_RE.match(line))
        }
        return sorted(names)


def resolve_input(
    root: Path,
    relative: str,
    *,
    suffixes: tuple[str, ...],
    max_bytes: int,
    kind: str = "module",
) -> Path:
    root = Path(root).expanduser()
    if not root.exists() or not root.is_dir():
        raise XrayToolError(
            "ROOT_NOT_FOUND",
            f"workspace root does not exist: {root}",
            hint="Pass --root pointing at the directory that contains the COBOL sources.",
        )
    if not isinstance(relative, str) or not relative.strip():
        raise XrayToolError(
            "INVALID_PATH",
            f"{kind} path is empty",
            hint=f"Pass a path relative to {root}",
        )
    if "\x00" in relative:
        raise XrayToolError("INVALID_PATH", f"{kind} path contains a NUL byte")

    root = root.resolve()
    candidate = Path(relative)
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        resolved = candidate.resolve()
    except OSError as exc:  # pragma: no cover - platform dependent
        raise XrayToolError("INVALID_PATH", f"cannot resolve {relative!r}: {exc}") from exc

    if resolved != root and not resolved.is_relative_to(root):
        raise XrayToolError(
            "PATH_ESCAPE",
            f"{kind} path escapes the workspace: {relative}",
            hint=f"Only paths inside {root} are readable.",
            location=str(relative),
        )
    if not resolved.exists():
        raise XrayToolError(
            "MODULE_NOT_FOUND" if kind == "module" else "LOG_NOT_FOUND",
            f"{kind} not found: {relative}",
            hint=f"Check the path relative to {root}.",
            location=str(relative),
        )
    if not resolved.is_file():
        raise XrayToolError(
            "MODULE_NOT_FOUND" if kind == "module" else "LOG_NOT_FOUND",
            f"{kind} is not a regular file: {relative}",
            location=str(relative),
        )
    if resolved.suffix.lower() not in suffixes:
        raise XrayToolError(
            "UNSUPPORTED_EXTENSION",
            f"{kind} has unsupported extension {resolved.suffix!r}",
            hint=f"Supported extensions: {', '.join(suffixes)}",
            location=str(relative),
        )
    size = resolved.stat().st_size
    if size == 0:
        raise XrayToolError(
            "EMPTY_SOURCE" if kind == "module" else "EMPTY_LOG",
            f"{kind} is empty: {relative}",
            location=str(relative),
        )
    if size > max_bytes:
        raise XrayToolError(
            "FILE_TOO_LARGE",
            f"{kind} is {size} bytes; limit is {max_bytes}",
            hint="Split the module or raise the limit deliberately for this deployment.",
            location=str(relative),
        )
    return resolved


def _decode(data: bytes, relative: str) -> tuple[str, str]:
    if b"\x00" in data:
        raise XrayToolError(
            "ENCODING_INVALID",
            "source contains NUL bytes; this is binary data, not COBOL",
            hint="Export the member as text or cp037 EBCDIC before analysis.",
            location=relative,
        )
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass

    try:
        text = data.decode("cp037")
    except UnicodeDecodeError as exc:  # pragma: no cover - cp037 accepts all bytes
        raise XrayToolError(
            "ENCODING_INVALID",
            "source is neither UTF-8 nor EBCDIC cp037",
            location=relative,
        ) from exc
    printable = sum(1 for ch in text if ch in _PRINTABLE or ch.isspace())
    plausible = printable / max(1, len(text)) > 0.85 and _EBCDIC_HINT.search(text)
    if not plausible:
        raise XrayToolError(
            "ENCODING_INVALID",
            "source is not valid UTF-8 and does not look like EBCDIC COBOL",
            hint="Expected UTF-8 text or cp037-encoded fixed-format COBOL.",
            location=relative,
        )
    return text, "cp037"


def load_module(
    root: Path,
    module_path: str,
    *,
    max_bytes: int = MAX_MODULE_BYTES,
) -> LoadedModule:
    resolved = resolve_input(
        root, module_path, suffixes=MODULE_SUFFIXES, max_bytes=max_bytes, kind="module"
    )
    data = resolved.read_bytes()
    text, encoding = _decode(data, module_path)
    if not text.strip():
        raise XrayToolError(
            "EMPTY_SOURCE", f"module has no COBOL text: {module_path}", location=module_path
        )

    dirs: list[Path] = []
    for candidate in (
        resolved.parent / "copybooks",
        resolved.parent.parent / "copybooks",
        resolved.parent,
    ):
        if candidate.is_dir() and candidate not in dirs:
            dirs.append(candidate)

    return LoadedModule(
        display=module_path.replace("\\", "/"),
        path=resolved,
        text=text,
        encoding=encoding,
        sha256=hashlib.sha256(data).hexdigest(),
        copybook_dirs=dirs,
    )


def parse_loaded(loaded: LoadedModule) -> Program:
    """Parse a loaded module, transcoding EBCDIC through a temporary UTF-8 copy."""
    try:
        if loaded.encoding == "utf-8":
            program = parse_program(loaded.path, loaded.copybook_dirs)
        else:
            with tempfile.TemporaryDirectory(prefix="xray-ebcdic-") as temp_dir:
                target = Path(temp_dir) / loaded.path.name
                target.write_text(loaded.text, encoding="utf-8", newline="")
                program = parse_program(target, loaded.copybook_dirs)
    except CopybookNotFound as exc:
        raise XrayToolError(
            "COPYBOOK_MISSING",
            str(exc),
            hint="Place the copybook beside the module, in copybooks/, or inline it.",
            location=loaded.display,
        ) from exc
    except CobolSyntaxError as exc:
        raise XrayToolError(
            "PARSE_ERROR",
            str(exc),
            hint="Fix the reported statement; nothing is skipped silently.",
            location=f"{exc.file}:{exc.line}",
        ) from exc
    except UnicodeDecodeError as exc:  # pragma: no cover - defensive
        raise XrayToolError(
            "ENCODING_INVALID",
            f"module could not be decoded: {exc}",
            location=loaded.display,
        ) from exc
    except RecursionError as exc:
        raise XrayToolError(
            "PARSE_ERROR",
            "COPY nesting deeper than 16 levels",
            hint="Flatten the copybook chain.",
            location=loaded.display,
        ) from exc
    except OSError as exc:  # pragma: no cover - filesystem dependent
        raise XrayToolError(
            "IO_ERROR", f"module could not be read: {exc}", location=loaded.display
        ) from exc

    program.file = loaded.path.name
    return program


def load_program(
    root: Path,
    module_path: str,
    *,
    max_bytes: int = MAX_MODULE_BYTES,
) -> tuple[LoadedModule, Program, IrProgram]:
    loaded = load_module(root, module_path, max_bytes=max_bytes)
    program = parse_loaded(loaded)
    if not program.paragraphs:
        raise XrayToolError(
            "NO_PROCEDURE_DIVISION",
            "module has no PROCEDURE DIVISION paragraphs",
            hint="The engine analyses batch procedures; data-only copybooks are not modules.",
            location=loaded.display,
        )
    return loaded, program, lower_program(program)


def resolve_log(root: Path, log_path: str, *, max_bytes: int = 16 * 1024 * 1024) -> Path:
    return resolve_input(
        root, log_path, suffixes=_LOG_SUFFIXES, max_bytes=max_bytes, kind="log"
    )
