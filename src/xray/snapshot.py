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

from xray.paths import resolve_within

SCHEMA = 1
TOOL = "cobol-xray"
VERSION = "0.2.0rc2"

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


def normalize_source(path: Path, root: Path) -> str:
    """Return the canonical text embedded in a portable snapshot.

    The snapshot carries source, not a host path. Line endings and BOM are
    canonicalised, and the analysis root is replaced with ``<ROOT>`` using the
    same routine that produced the manifest hash, so the embedded bytes can be
    checked against the manifest later.
    """
    return _normalise(Path(path).read_bytes(), Path(root).resolve()).decode("utf-8")


def canonical_manifest(root: Path, version: str = VERSION) -> dict:
    root = Path(root)
    files: list[dict] = []
    candidates = [path for path in root.rglob("*")
                  if path.is_file() and path.suffix.lower() in SOURCE_SUFFIXES]
    for path in sorted(candidates, key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix()
        # A source tree can contain a symlink to a file outside the checkout.
        # Hash the canonical, contained file, never the symlink target.
        contained = resolve_within(root, relative, label="source", must_exist=True,
                                   want_file=True)
        digest = hashlib.sha256(_normalise(contained.read_bytes(), root)).hexdigest()
        files.append({"path": relative, "sha256": digest})
    return {"schema": SCHEMA, "tool": TOOL, "version": version, "files": files}


def manifest_digest(manifest: dict) -> str:
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
