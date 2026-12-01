#!/usr/bin/env python3
"""Deterministic traceability checks for enterprise-audit-trail.

The validator recomputes the source digest and compares every header field with
the manifest, so a plausible-looking but invented citation fails.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HEADER = re.compile(
    r"/\*\*(?P<body>.*?)\*/\s*"
    r"(?P<annotations>(?:@[A-Za-z][\w.]*(?:\([^)]*\))?\s*)*)"
    r"public\s+(?:final\s+)?class\s+(?P<cls>\w+)",
    re.S,
)
TAG = re.compile(r"@([a-z][a-z0-9-]*)\s+([^\n*]+)")
PLACEHOLDER = re.compile(r"\b(?:TBD|TODO|XXX|FIXME)\b|<[^>]+>")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def check(check_id: str, name: str, passed: bool, evidence: str) -> dict:
    return {"id": check_id, "name": name, "passed": bool(passed), "evidence": evidence}


def evaluate(java_path: Path, entry: dict, snippet_path: Path | None = None) -> list[dict]:
    source = Path(java_path).read_text(encoding="utf-8")
    header = HEADER.search(source)
    body = header.group("body") if header else ""
    tags: dict[str, str] = {}
    for match in TAG.finditer(body):
        tags.setdefault(match.group(1), match.group(2).strip())

    checks: list[dict] = []

    checks.append(
        check(
            "AT-HEADER-01",
            "Class Javadoc header present",
            header is not None,
            f"class matched={header.group('cls') if header else None}",
        )
    )
    checks.append(
        check(
            "AT-PROGRAM-02",
            "Legacy program id exact",
            tags.get("legacy-program") == entry["program"]
            and len(re.findall(r"@legacy-program\b", source)) == 1,
            f"header={tags.get('legacy-program')!r}, expected {entry['program']!r}",
        )
    )
    checks.append(
        check(
            "AT-FILE-03",
            "Legacy file exact",
            (tags.get("legacy-file") or "").split(",")[0].strip() == entry["file"],
            f"header={tags.get('legacy-file')!r}, expected {entry['file']!r}",
        )
    )

    paragraphs = [
        part.strip() for part in (tags.get("legacy-paragraph") or "").split(",")
    ]
    checks.append(
        check(
            "AT-PARAGRAPH-04",
            "Legacy paragraph exact",
            entry["paragraph"] in paragraphs,
            f"header={paragraphs}, expected {entry['paragraph']!r}",
        )
    )

    span = re.fullmatch(r"(\d+)-(\d+)", tags.get("legacy-lines") or "")
    span_ok = bool(
        span
        and int(span.group(1)) == entry["line_start"]
        and int(span.group(2)) == entry["line_end"]
        and int(span.group(1)) <= int(span.group(2))
    )
    checks.append(
        check(
            "AT-LINES-05",
            "Legacy line span exact",
            span_ok,
            f"header={tags.get('legacy-lines')!r}, expected "
            f"{entry['line_start']}-{entry['line_end']}",
        )
    )

    expected_digest = (
        hashlib.sha256(Path(snippet_path).read_bytes()).hexdigest()
        if snippet_path
        else None
    )
    digest = tags.get("legacy-source-sha256") or ""
    checks.append(
        check(
            "AT-DIGEST-06",
            "Source SHA-256 matches snippet",
            bool(expected_digest and SHA256.fullmatch(digest) and digest == expected_digest),
            f"header={digest!r}, expected {expected_digest!r}",
        )
    )

    declared = {
        part.strip()
        for part in (tags.get("modernization-rules") or "").split(",")
        if part.strip()
    }
    missing = sorted(set(entry.get("rule_ids") or []) - declared)
    checks.append(
        check(
            "AT-RULES-07",
            "Applied rule ids declared",
            not missing,
            "missing " + ", ".join(missing) if missing else "all rule ids present",
        )
    )

    checks.append(
        check(
            "AT-REVIEW-08",
            "Review status recorded",
            (tags.get("review-status") or "").lower() == "reviewed",
            f"header={tags.get('review-status')!r}, expected 'reviewed'",
        )
    )

    placeholders = PLACEHOLDER.findall(body)
    checks.append(
        check(
            "AT-NOPLACEHOLDER-09",
            "No placeholder citations",
            header is not None and not placeholders,
            (
                "found " + ", ".join(placeholders)
                if placeholders
                else ("no placeholders" if header else "no header to cite")
            ),
        )
    )

    checks.append(
        check(
            "AT-SINGLE-10",
            "Exactly one traceability header",
            bool(header)
            and header.group("cls") == entry["java_class"]
            and len(re.findall(r"@legacy-program\b", source)) == 1,
            f"class={header.group('cls') if header else None}, "
            f"program_tags={len(re.findall(r'@legacy-program\b', source))}",
        )
    )
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--entry", required=True)
    parser.add_argument("--snippet", required=True)
    args = parser.parse_args(argv)

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    entries = {item["id"]: item for item in manifest["snippets"]}
    if args.entry not in entries:
        print(f"unknown entry {args.entry!r}", file=sys.stderr)
        return 2
    checks = evaluate(Path(args.java), entries[args.entry], Path(args.snippet))
    payload = {
        "skill": "enterprise-audit-trail",
        "eval_id": args.entry,
        "passed": sum(1 for item in checks if item["passed"]),
        "total": len(checks),
        "checks": checks,
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["passed"] == payload["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
