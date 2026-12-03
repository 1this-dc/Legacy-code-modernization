"""Canonical path containment: one policy for every file the appliance reads.

The threat is not only ``../`` in a URL. A bank archive, a snapshot directory or
a workspace can contain a symlink whose target is outside the declared root,
and Windows accepts both ``/`` and ``\\`` as separators. Every reader therefore
resolves the candidate *and* the root, then compares canonical paths.
"""

from __future__ import annotations

import re
import stat
import os
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 2000
MAX_ARCHIVE_MEMBER_BYTES = 16 * 1024 * 1024

_DRIVE = re.compile(r"^[A-Za-z]:")
_SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class PathEscape(ValueError):
    """A path is not safely contained by the canonical root."""


def canonical_root(root: str | Path) -> Path:
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise PathEscape(f"containment root is not a directory: {root}")
    return root_path


def resolve_within(
    root: str | Path,
    relative: str | Path,
    *,
    label: str = "path",
    must_exist: bool = False,
    want_file: bool = False,
) -> Path:
    """Resolve ``relative`` under ``root`` and reject every escape.

    Absolute paths, drive-qualified paths, NUL bytes, ``..`` components and
    symlinks that resolve outside the canonical root are all rejected. The
    root itself is permitted only when ``want_file`` is false.
    """

    root_path = canonical_root(root)
    if isinstance(relative, Path):
        raw = str(relative)
    elif isinstance(relative, str):
        raw = relative
    else:
        raise PathEscape(f"{label} must be a string path")

    if not raw or "\x00" in raw:
        raise PathEscape(f"{label} is empty or contains a NUL byte")

    # Backslash is a separator on Windows and is accepted by several archive
    # tools on POSIX. Normalise it before inspection so ``..\\secret`` cannot
    # slip past a POSIX-only check.
    normalised = raw.replace("\\", "/")
    if normalised.startswith("/") or _DRIVE.match(normalised) or ":" in normalised:
        raise PathEscape(f"{label} is absolute: {raw}")
    pure = PurePosixPath(normalised)
    if ".." in pure.parts:
        raise PathEscape(f"{label} contains a parent traversal: {raw}")

    candidate = root_path.joinpath(*pure.parts) if pure.parts else root_path
    try:
        resolved = candidate.resolve(strict=must_exist)
    except FileNotFoundError as exc:
        raise PathEscape(f"{label} does not exist: {raw}") from exc
    except OSError as exc:
        raise PathEscape(f"{label} cannot be resolved: {raw}") from exc

    if resolved != root_path and not resolved.is_relative_to(root_path):
        raise PathEscape(f"{label} escapes its root: {raw}")
    if want_file and not resolved.is_file():
        raise PathEscape(f"{label} is not a regular file: {raw}")
    return resolved


def safe_component(value: str, *, label: str = "name") -> str:
    """Return a single portable filename/program component or raise.

    Snapshot fields such as ``programs[].file`` are data, not trusted paths;
    they may only ever name one component.
    """

    if not isinstance(value, str) or not value:
        raise PathEscape(f"{label} is empty")
    if value in {".", ".."} or "\x00" in value or "/" in value or "\\" in value:
        raise PathEscape(f"{label} is not a single component: {value!r}")
    if not _SAFE_COMPONENT.fullmatch(value) or ".." in value:
        raise PathEscape(f"{label} contains unsafe characters: {value!r}")
    return value


def read_text_within(root: str | Path, relative: str | Path, *, label: str = "file") -> str:
    target = resolve_within(root, relative, label=label, must_exist=True, want_file=True)
    return target.read_text(encoding="utf-8")


def write_target_within(root: str | Path, relative: str | Path, *, label: str = "file") -> Path:
    """Return a safe output target, rejecting symlink and parent escapes.

    Reads were already contained; writes need the same rule because a snapshot
    directory can contain a pre-existing symlink named ``evidence.json`` or
    ``snapshot.json``. The target is resolved before writing, and its parent is
    created only after containment succeeds.
    """

    root_path = canonical_root(root)
    target = resolve_within(root_path, relative, label=label, must_exist=False,
                            want_file=False)
    raw = str(relative).replace("\\", "/")
    pure = PurePosixPath(raw)
    candidate = root_path.joinpath(*pure.parts) if pure.parts else root_path
    if candidate.is_symlink() or target.is_symlink():
        raise PathEscape(f"{label} is a symlink: {relative}")
    if target.is_dir():
        raise PathEscape(f"{label} is a directory: {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    # Re-check after mkdir: the parent could have been a symlink that was
    # resolved before it existed.
    target = resolve_within(root_path, relative, label=label, must_exist=False,
                            want_file=False)
    if target.is_symlink():
        raise PathEscape(f"{label} is a symlink: {relative}")
    return target


def write_bytes_within(
    root: str | Path,
    relative: str | Path,
    payload: bytes,
    *,
    label: str = "file",
) -> Path:
    """Atomically write bytes to a contained path, never through a symlink."""

    target = write_target_within(root, relative, label=label)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{target.name}.xray-", dir=str(target.parent)
    )
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target


def write_text_within(
    root: str | Path,
    relative: str | Path,
    text: str,
    *,
    label: str = "file",
) -> Path:
    return write_bytes_within(root, relative, text.encode("utf-8"), label=label)


def read_json_within(root: str | Path, relative: str | Path, *, label: str = "file"):
    import json

    return json.loads(read_text_within(root, relative, label=label))


def extract_archive(archive: str | Path, target: str | Path) -> Path:
    """Extract a snapshot ZIP without ever writing outside ``target``.

    Rejects absolute/drive paths, ``..`` components, symlink members, duplicate
    canonical names, encrypted members and oversized archives. The containment
    check runs before each member is written and again after its parent is made,
    so a pre-existing symlink in the destination cannot redirect the write.
    """

    archive_path = Path(archive)
    target_path = Path(target).expanduser().resolve()
    target_path.mkdir(parents=True, exist_ok=True)
    target_path = target_path.resolve()

    try:
        with zipfile.ZipFile(archive_path) as bundle:
            infos = bundle.infolist()
            if len(infos) > MAX_ARCHIVE_MEMBERS:
                raise PathEscape("archive contains too many members")
            total = 0
            seen: set[str] = set()
            for info in infos:
                name = info.filename
                if info.is_dir():
                    resolve_within(target_path, name.rstrip("/"), label="archive directory")
                    continue
                if info.flag_bits & 0x1:
                    raise PathEscape(f"archive member is encrypted: {name}")
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise PathEscape(f"archive member is a symlink: {name}")
                total += info.file_size
                if info.file_size > MAX_ARCHIVE_MEMBER_BYTES or total > MAX_ARCHIVE_BYTES:
                    raise PathEscape("archive expands beyond the safe size limit")
                destination = resolve_within(
                    target_path, name, label="archive member", want_file=False
                )
                canonical = destination.relative_to(target_path).as_posix()
                if canonical in seen:
                    raise PathEscape(f"archive contains a duplicate member: {name}")
                seen.add(canonical)
                destination.parent.mkdir(parents=True, exist_ok=True)
                # Re-resolve after mkdir: a member earlier in the archive could
                # have created a symlink parent (symlink members are rejected,
                # but this is the belt-and-braces check).
                destination = resolve_within(
                    target_path, canonical, label="archive member", want_file=False
                )
                with bundle.open(info) as source, destination.open("wb") as handle:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        handle.write(chunk)
    except zipfile.BadZipFile as exc:
        raise PathEscape(f"not a valid ZIP archive: {archive_path.name}") from exc
    return target_path


def archive_member_name(path: Path, root: Path) -> str:
    """Return a safe POSIX member name for a file already inside ``root``."""

    root_path = canonical_root(root)
    resolved = Path(path).resolve()
    if not resolved.is_relative_to(root_path):
        raise PathEscape(f"archive input escapes root: {path}")
    relative = resolved.relative_to(root_path).as_posix()
    if relative.startswith("/") or ".." in PurePosixPath(relative).parts:
        raise PathEscape(f"unsafe archive member: {relative}")
    return relative
