"""Strict snapshot validation and signed loading.

The schema is packaged with the wheel. Validation goes beyond JSON Schema:
the manifest digest must equal ``sha256``, every embedded source must hash to
its manifest entry, and the IR map must match the program list exactly.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from xray.paths import PathEscape, read_text_within, resolve_within, safe_component
from xray.signing import SigningKey, load_signing_key, verify_if_present
from xray.snapshot import manifest_digest

_SCHEMA_PATH = Path(__file__).with_name("snapshot.schema.json")


class SnapshotValidationError(ValueError):
    """The snapshot is structurally invalid or internally inconsistent."""


@lru_cache(maxsize=1)
def snapshot_schema() -> dict:
    try:
        return json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:  # pragma: no cover - packaging failure
        raise SnapshotValidationError(f"snapshot schema is unavailable: {exc}") from exc


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    schema = snapshot_schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _format_error(error: ValidationError) -> str:
    location = "/".join(str(part) for part in error.absolute_path) or "<root>"
    return f"{location}: {error.message}"


def _safe_file(value: str, label: str) -> str:
    try:
        return safe_component(value, label=label)
    except PathEscape as exc:
        raise SnapshotValidationError(str(exc)) from exc


def validate_snapshot(document: Any) -> dict:
    """Validate structure and cross-field invariants; return the document."""

    if not isinstance(document, dict):
        raise SnapshotValidationError("snapshot must be a JSON object")
    errors = sorted(_validator().iter_errors(document), key=lambda item: list(item.absolute_path))
    if errors:
        detail = "; ".join(_format_error(error) for error in errors[:5])
        raise SnapshotValidationError(f"snapshot schema validation failed: {detail}")

    # JSON Schema cannot express these relationships.
    try:
        digest = manifest_digest(document["manifest"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SnapshotValidationError(f"invalid manifest: {exc}") from exc
    if digest != document["sha256"]:
        raise SnapshotValidationError("manifest digest does not match snapshot.sha256")
    if document["manifest"]["version"] != document["version"]:
        raise SnapshotValidationError("manifest version does not match the snapshot version")

    programs = document["programs"]
    ir = document["ir"]
    by_name: dict[str, dict] = {}
    for program in programs:
        name = _safe_file(program["name"], "program name")
        file_name = _safe_file(program["file"], "program file")
        if name in by_name:
            raise SnapshotValidationError(f"duplicate program: {name}")
        by_name[name] = program
        if file_name in {".", ".."}:
            raise SnapshotValidationError(f"unsafe program file: {file_name}")
    if set(ir) != set(by_name):
        raise SnapshotValidationError("IR keys do not match the program list")

    manifest_hashes: dict[str, str] = {}
    for entry in document["manifest"]["files"]:
        path = PurePosixPath(entry["path"])
        if path.is_absolute() or ".." in path.parts or "\\" in entry["path"]:
            raise SnapshotValidationError(f"unsafe manifest path: {entry['path']}")
        if entry["path"] in manifest_hashes:
            raise SnapshotValidationError(f"duplicate manifest path: {entry['path']}")
        manifest_hashes[entry["path"]] = entry["sha256"]

    for name, program in by_name.items():
        encoded_ir = ir[name]
        if encoded_ir["name"] != name:
            raise SnapshotValidationError(f"IR name mismatch for {name}")
        if encoded_ir["file"] != program["file"]:
            raise SnapshotValidationError(f"IR file mismatch for {name}")
        source = program["source"]
        if "\r" in source:
            raise SnapshotValidationError(f"source is not LF-normalised: {program['file']}")
        source_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
        expected = manifest_hashes.get(f"cobol/{program['file']}")
        if expected is None:
            raise SnapshotValidationError(
                f"manifest has no source entry for {program['file']}"
            )
        if source_hash != expected:
            raise SnapshotValidationError(
                f"embedded source hash does not match the manifest: {program['file']}"
            )
        for unsupported in program.get("unsupported", []):
            _safe_file(unsupported["file"], "unsupported file")
    for dead in document["graph"]["dead"]:
        _safe_file(dead["file"], "dead-code file")
        if dead["program"] not in by_name:
            raise SnapshotValidationError(
                f"dead-code record names an unknown program: {dead['program']}"
            )
    return document


def _signature_policy(path: Path, signing_key: str | Path | SigningKey | None) -> None:
    key = load_signing_key(signing_key)
    verify_if_present(path, key)


def load_snapshot_document(
    snapshot_path: str | Path,
    *,
    signing_key: str | Path | SigningKey | None = None,
) -> dict:
    """Read, verify, parse and validate a snapshot directory or JSON file."""

    supplied = Path(snapshot_path).expanduser()
    if supplied.is_dir():
        try:
            target = resolve_within(supplied, "snapshot.json", label="snapshot",
                                    must_exist=True, want_file=True)
        except PathEscape as exc:
            raise SnapshotValidationError(str(exc)) from exc
    elif supplied.is_file() and supplied.name == "snapshot.json":
        try:
            target = resolve_within(supplied.parent, supplied.name, label="snapshot",
                                    must_exist=True, want_file=True)
        except PathEscape as exc:
            raise SnapshotValidationError(str(exc)) from exc
    else:
        raise FileNotFoundError(f"no snapshot.json at {supplied}")

    _signature_policy(target, signing_key)
    try:
        raw = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SnapshotValidationError(f"cannot read snapshot.json: {exc}") from exc
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SnapshotValidationError(f"snapshot.json is not valid JSON: {exc}") from exc
    return validate_snapshot(document)


def load_evidence_document(
    snapshot_dir: str | Path,
    *,
    signing_key: str | Path | SigningKey | None = None,
) -> dict:
    """Read and signature-check ``evidence.json`` from a snapshot directory."""

    directory = Path(snapshot_dir).expanduser()
    if directory.is_file():
        directory = directory.parent
    try:
        target = resolve_within(directory, "evidence.json", label="evidence",
                                must_exist=True, want_file=True)
    except PathEscape as exc:
        raise SnapshotValidationError(str(exc)) from exc
    _signature_policy(target, signing_key)
    try:
        return json.loads(read_text_within(directory, "evidence.json", label="evidence"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SnapshotValidationError(f"cannot read evidence.json: {exc}") from exc


def validate_ir_paths(programs: dict) -> None:
    """Reject path-like program/file fields before the IR is deserialised."""

    for name, data in programs.items():
        _safe_file(name, "IR program name")
        _safe_file(data.get("name", ""), "IR program name")
        _safe_file(data.get("file", ""), "IR program file")
