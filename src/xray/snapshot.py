"""Canonical snapshot hashing.

A snapshot digest must identify the source tree, not the machine it happens to
sit on. The manifest lists sorted relative POSIX paths and the SHA-256 of each
normalised file: line endings are canonicalised to LF, a BOM is dropped, and
any occurrence of the workspace root is replaced with ``<ROOT>``. The digest is
the SHA-256 of that manifest serialised with sorted keys and no whitespace, so
copying the same repository to another directory (or another OS) yields the
same digest.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCHEMA = 1
TOOL = "cobol-xray"
VERSION = "0.1.0"

# Files that can influence the analysis. Logs and expected values are included
# because the equivalence matrix is part of the evidence.
SOURCE_SUFFIXES = {".cbl", ".cpy", ".jcl", ".csv"}


def _normalise(raw: bytes, root: Path) -> bytes:
    text = raw.decode("utf-8", errors="replace")
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    for prefix in {root.as_posix(), str(root), str(root).replace("\\", "/")}:
        if prefix:
            text = text.replace(prefix, "<ROOT>")
    return text.encode("utf-8")


def canonical_manifest(root: Path, version: str = VERSION) -> dict:
    root = Path(root)
    files: list[dict] = []
    candidates = [path for path in root.rglob("*")
                  if path.is_file() and path.suffix.lower() in SOURCE_SUFFIXES]
    for path in sorted(candidates, key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix()
        digest = hashlib.sha256(_normalise(path.read_bytes(), root)).hexdigest()
        files.append({"path": relative, "sha256": digest})
    return {"schema": SCHEMA, "tool": TOOL, "version": version, "files": files}


def manifest_digest(manifest: dict) -> str:
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
