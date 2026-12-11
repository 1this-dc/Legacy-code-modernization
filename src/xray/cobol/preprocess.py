"""Fixed-format COBOL preprocessor: columns, comments, COPY ... REPLACING.

IBM Enterprise COBOL source is column-sensitive: 1-6 sequence area, 7
indicator, 8-72 program text, 73-80 identification area. Code that spills past
column 72 is silently ignored by the compiler, which is the single most common
way a naive reader loses statements.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from xray.paths import resolve_within

_COPY_RE = re.compile(
    r"^COPY\s+([A-Za-z0-9_-]+)(?:\s+REPLACING\s+(.*?))?\.?$", re.IGNORECASE
)
_PAIR_RE = re.compile(r"==(.+?)==\s+BY\s+==(.+?)==", re.IGNORECASE | re.DOTALL)
_EXTENSIONS = (".cpy", ".CPY", ".cbl", ".CBL")


class CopybookNotFound(FileNotFoundError):
    pass


@dataclass
class CopyExpansion:
    copybook: str
    replacing: dict[str, str]
    at_line: int


@dataclass
class PreprocessedSource:
    text: str
    line_map: dict[int, tuple[str, int]] = field(default_factory=dict)
    copy_expansions: list[CopyExpansion] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _find_copybook(name: str, dirs: list[Path]) -> Path:
    """Return the copybook file, contained by the directory that holds it.

    ``name`` is already restricted to identifier characters by ``_COPY_RE``,
    but a pre-existing symlink named ``NAME.cpy`` could still point outside the
    analyzed tree. Resolve every hit through ``resolve_within`` so a copybook
    read follows the same containment rule as every other reader.
    """

    for directory in dirs:
        if not directory.is_dir():
            continue
        for ext in _EXTENSIONS:
            for stem in (name, name.upper()):
                candidate = directory / f"{stem}{ext}"
                if not candidate.exists():
                    continue
                return resolve_within(
                    directory, candidate.name, label="copybook",
                    must_exist=True, want_file=True,
                )
    raise CopybookNotFound(f"copybook not found: {name} (searched {[str(d) for d in dirs]})")


def preprocess(path: Path, copybook_dirs: list[Path] | None = None) -> PreprocessedSource:
    path = Path(path)
    return _preprocess(path, [Path(p) for p in (copybook_dirs or [])], depth=0)


def _preprocess(path: Path, dirs: list[Path], depth: int) -> PreprocessedSource:
    if depth > 16:
        raise RecursionError("COPY nesting deeper than 16 levels")

    raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out: list[str] = []
    line_map: dict[int, tuple[str, int]] = {}
    expansions: list[CopyExpansion] = []
    warnings: list[str] = []

    for number, raw in enumerate(raw_lines, start=1):
        line = raw.expandtabs(8)
        if len(line) < 7:
            line = line.ljust(7)
        indicator = line[6]
        code = line[7:72].rstrip()

        if indicator == "*" and code.strip():
            # '*' is a comment; '/' is a page eject and its code is still source.
            continue
        if not code.strip():
            continue
        if indicator == "-" and out:
            out[-1] = out[-1] + code.strip()
            continue
        if indicator in "Dd":
            warnings.append(f"{path.name}:{number}: debug line retained")

        match = _COPY_RE.match(code.strip())
        if match:
            name = match.group(1)
            clause = match.group(2) or ""
            replacing = {a: b for a, b in _PAIR_RE.findall(clause)}
            nested = _preprocess(_find_copybook(name, dirs), dirs, depth + 1)
            for offset, text in enumerate(nested.text.splitlines(), start=1):
                for old, new in replacing.items():
                    text = text.replace(old, new)
                out.append(text)
                line_map[len(out)] = nested.line_map.get(offset, (name, offset))
            expansions.append(CopyExpansion(name, replacing, number))
            expansions.extend(nested.copy_expansions)
            continue

        out.append(code)
        line_map[len(out)] = (path.name, number)

    return PreprocessedSource("\n".join(out), line_map, expansions, warnings)
