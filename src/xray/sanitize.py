"""Remove build-host paths from buyer-facing documents.

Snapshots are produced on an engineer's workstation and shipped to a bank; a
Windows home directory in a graph node or a Maven temp directory in the JUnit
log is an information leak. This module replaces the analysis root and common
absolute host-path shapes deterministically with stable markers.
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = "<ROOT>"
_HOST_PATH = "<PATH>"

# Drive-qualified paths (C:/..., C:\...) and POSIX host paths. The character
# class stops at whitespace and common JSON/log delimiters so we do not swallow
# a whole COBOL statement or a JSON field.
_WINDOWS_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s\"'<>|,;\)\]\}]*")
_UNC_PATH = re.compile(r"\\\\[A-Za-z0-9._-]+\\[^\s\"'<>|,;\)\]\}]*")
_POSIX_HOST_PATH = re.compile(
    r"(?<![A-Za-z0-9])/(?:[A-Za-z0-9._-]+/)+[A-Za-z0-9._-]+"
)


def scrub_text(text: str, roots: tuple[str, ...] = ()) -> str:
    if not isinstance(text, str):
        return text
    for root in roots:
        for variant in {
            root,
            str(root).replace("\\", "/"),
            Path(root).as_posix(),
        }:
            if variant and variant not in {"/", "."}:
                text = text.replace(variant, _ROOT)
    text = _WINDOWS_PATH.sub(_HOST_PATH, text)
    text = _UNC_PATH.sub(_HOST_PATH, text)
    text = _POSIX_HOST_PATH.sub(_HOST_PATH, text)
    return text


def scrub(value, roots: tuple[str, ...] = (), *, skip_keys: frozenset[str] = frozenset()):
    """Return a deep copy with host paths scrubbed from every string."""

    if isinstance(value, str):
        return scrub_text(value, roots)
    if isinstance(value, list):
        return [scrub(item, roots, skip_keys=skip_keys) for item in value]
    if isinstance(value, tuple):
        return tuple(scrub(item, roots, skip_keys=skip_keys) for item in value)
    if isinstance(value, dict):
        return {
            key: (
                item
                if key in skip_keys and isinstance(item, str)
                else scrub(item, roots, skip_keys=skip_keys)
            )
            for key, item in value.items()
        }
    return value


def scrub_snapshot(document: dict, root: str | Path | None = None) -> dict:
    roots = (str(Path(root).resolve()),) if root is not None else ()
    # Source text was normalised against the root when it was embedded. Do not
    # run the generic host-path regex over it, or a COBOL literal could change
    # and stop matching the manifest digest.
    return scrub(document, roots, skip_keys=frozenset({"source"}))


def host_paths_in(value) -> list[str]:
    """Test helper: every absolute host path still present in a document."""

    found: list[str] = []
    if isinstance(value, str):
        found.extend(_WINDOWS_PATH.findall(value))
        found.extend(_UNC_PATH.findall(value))
        found.extend(_POSIX_HOST_PATH.findall(value))
    elif isinstance(value, list):
        for item in value:
            found.extend(host_paths_in(item))
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(host_paths_in(item))
    return found
