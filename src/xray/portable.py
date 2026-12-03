"""Portable snapshot archives.

A buyer receives one ``.zip`` containing the self-contained snapshot, evidence,
signatures and the queryable graph. Export is deterministic; import uses the
SEC-08 extractor and never trusts member names.
"""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path

from xray.paths import archive_member_name, canonical_root, extract_archive, resolve_within

ARCHIVE_MEMBERS = (
    "snapshot.json",
    "snapshot.json.sig",
    "SHA256",
    "evidence.json",
    "evidence.json.sig",
    "evidence.json.sha256",
    "junit.json",
    "graph.db",
)


def export_archive(snapshot_dir: str | Path, target: str | Path) -> Path:
    """Write the portable members from a snapshot directory, sorted and stable."""

    root = canonical_root(snapshot_dir)
    target_path = Path(target).expanduser()
    if target_path.suffix.lower() != ".zip":
        raise ValueError("snapshot archive must end in .zip")
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(target_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name in ARCHIVE_MEMBERS:
            try:
                source = resolve_within(root, name, label="archive source", must_exist=True,
                                        want_file=True)
            except ValueError:
                if name in {"snapshot.json", "evidence.json"}:
                    raise
                continue
            member = archive_member_name(source, root)
            info = zipfile.ZipInfo(member, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            with source.open("rb") as handle:
                bundle.writestr(info, handle.read())
    return target_path


def materialize_snapshot(path: str | Path) -> tuple[Path, callable]:
    """Return a directory containing a snapshot plus a cleanup callback.

    A directory is used in place. A ``.zip`` is extracted with the secure
    extractor. A standalone ``snapshot.json`` is staged with its sidecars so the
    dashboard can serve a single-file JSON export. The caller owns cleanup.
    """

    supplied = Path(path).expanduser()
    if supplied.is_dir():
        return supplied.resolve(), lambda: None
    if supplied.is_file() and supplied.suffix.lower() == ".zip":
        temporary = tempfile.TemporaryDirectory(prefix="xray-archive-")
        target = Path(temporary.name)
        extract_archive(supplied, target)
        return target, temporary.cleanup
    if supplied.is_file() and supplied.name == "snapshot.json":
        parent = supplied.parent.resolve()
        temporary = tempfile.TemporaryDirectory(prefix="xray-json-")
        target = Path(temporary.name)
        source = resolve_within(parent, "snapshot.json", label="snapshot",
                                must_exist=True, want_file=True)
        shutil.copy2(source, target / "snapshot.json")
        for name in ("snapshot.json.sig", "SHA256", "evidence.json", "evidence.json.sig",
                     "evidence.json.sha256", "junit.json", "graph.db"):
            try:
                sidecar = resolve_within(parent, name, label="sidecar", must_exist=True,
                                         want_file=True)
            except ValueError:
                continue
            shutil.copy2(sidecar, target / name)
        return target, temporary.cleanup
    raise FileNotFoundError(f"snapshot path is neither a directory, .zip, nor snapshot.json: {path}")
