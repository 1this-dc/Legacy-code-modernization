"""Verify the committed local-audit record against the working tree.

The release policy uses the strongest local model instead of a hosted
Anthropic key. The model runs on the operator machine through
``scripts/local_security_audit.py``; the result is triaged into
``docs/security/local-audit.json``. This script checks that the record is
complete and that every file it audited still has the same SHA-256, so a tag
cannot ship code that the recorded audit never saw.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "docs/security/local-audit.json"


def fail(message: str) -> int:
    print(f"::error::{message}")
    return 1


def main() -> int:
    if not RECORD.is_file():
        return fail(f"audit record is missing: {RECORD.relative_to(ROOT)}")
    try:
        record = json.loads(RECORD.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return fail(f"audit record is not valid JSON: {exc}")

    for key in ("model", "date", "method", "status", "findings", "sources"):
        if key not in record:
            return fail(f"audit record has no {key!r}")
    if record["status"] != "triaged":
        return fail(f"audit status is {record['status']!r}, not 'triaged'")
    if not record["sources"]:
        return fail("audit record lists no audited files")

    findings = record["findings"]
    if findings.get("confirmed_high_critical", 0):
        return fail(
            "the audit confirms "
            f"{findings['confirmed_high_critical']} High/Critical finding(s)"
        )

    changed = []
    for relative, expected in sorted(record["sources"].items()):
        path = ROOT / relative
        if not path.is_file():
            changed.append(f"{relative} (missing)")
            continue
        # Normalise line endings so a Windows checkout and a Linux checkout
        # produce the same digest for the same source.
        actual = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if actual != expected:
            changed.append(relative)
    if changed:
        return fail(
            "audited files changed since the recorded audit: " + ", ".join(changed)
        )

    print(
        f"local audit: model={record['model']} date={record['date']} "
        f"status={record['status']} files={len(record['sources'])} "
        f"findings={findings.get('total', 0)} confirmed={findings.get('confirmed', 0)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
