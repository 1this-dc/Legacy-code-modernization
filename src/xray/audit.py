"""Append-only structured audit events and age-based retention.

The appliance handles bank source, so every authenticated surface can leave a
trail an auditor can read without a query engine: JSON Lines, one object per
line, UTC timestamps, no source text and never a credential. What identifies a
caller is a short SHA-256 fingerprint of the bearer token, which is stable for
one token, useless for recovering it, and comparable across API and MCP events.

Retention is deliberately a separate, explicit operation (``prune``) rather than
a background job: an air-gapped host has no scheduler, and destroying audit
records should be a decision someone made, with a count they can log.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

#: Bumped when the record shape changes in a way a reader must notice.
AUDIT_EVENT_VERSION = 1

#: Field names that must never reach the trail.
_CREDENTIAL_FIELDS = frozenset({"token", "authorization", "password", "secret"})

_STAMP_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


def token_fingerprint(token: str | None) -> str | None:
    """Return a stable, non-reversible identifier for a bearer token."""

    if not token:
        return None
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:12]}"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(_STAMP_FORMAT)


def _parse_stamp(raw: str) -> datetime:
    return datetime.strptime(raw, _STAMP_FORMAT).replace(tzinfo=timezone.utc)


class AuditLog:
    """A JSONL trail bound to one file, or a disabled log when path is None.

    A disabled log still validates and shapes records, so callers can build
    events unconditionally and tests can assert the shape without a file.
    Write failures are not swallowed: an audit trail that silently stops
    recording is worse than a request that fails loudly.
    """

    def __init__(self, path: str | Path | None):
        self.path = Path(path) if path else None

    @property
    def enabled(self) -> bool:
        return self.path is not None

    def emit(self, event: str, /, **fields: object) -> dict:
        if not isinstance(event, str) or not event.strip():
            raise ValueError("event must be a non-empty string")
        record: dict[str, object] = {
            "v": AUDIT_EVENT_VERSION,
            "ts": _stamp(_utc_now()),
            "event": event,
        }
        for key, value in fields.items():
            if key in _CREDENTIAL_FIELDS:
                raise ValueError(f"refusing to record a credential field: {key}")
            if value is None:
                continue
            record[key] = value
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        return record


def _rewrite(target: Path, lines: list[str]) -> None:
    """Replace the trail atomically so a crash cannot truncate it."""

    temp = target.with_name(target.name + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as handle:
        for line in lines:
            handle.write(line + "\n")
    os.replace(temp, target)


def prune(
    path: str | Path,
    *,
    keep_days: int,
    now: datetime | None = None,
    dry_run: bool = False,
) -> dict:
    """Drop events older than ``keep_days`` and report exactly what happened.

    Unparsable lines are preserved and counted: refusing to destroy records we
    do not understand is the conservative failure mode for an audit trail.
    """

    if keep_days < 0:
        raise ValueError("keep_days must be zero or positive")
    moment = (now or _utc_now()).astimezone(timezone.utc)
    cutoff = moment - timedelta(days=keep_days)
    target = Path(path)
    result: dict[str, object] = {
        "path": str(target),
        "kept": 0,
        "removed": 0,
        "unparsed": 0,
        "cutoff": _stamp(cutoff),
        "dry_run": dry_run,
    }
    if not target.exists():
        return result

    kept: list[str] = []
    kept_records = 0
    removed = 0
    unparsed = 0
    with target.open("r", encoding="utf-8", newline="") as handle:
        for raw_line in handle:
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
                stamp = _parse_stamp(record["ts"])
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                unparsed += 1
                kept.append(stripped)
                continue
            if stamp < cutoff:
                removed += 1
            else:
                kept_records += 1
                kept.append(stripped)

    result["kept"] = kept_records
    result["removed"] = removed
    result["unparsed"] = unparsed
    if not dry_run:
        _rewrite(target, kept)
    return result
