"""Relative links in the sales pack resolve to real files."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PACK = [
    "README.md",
    "SUPPORT.md",
    "SECURITY.md",
    "docs/COMMERCIAL.md",
    "docs/PILOT_OFFER.md",
    "docs/BUYING_REVIEW_PACK.md",
    "docs/TRIAL_IN_A_DAY.md",
    "docs/CASE_STUDY_TEMPLATE.md",
    "docs/BUYER_GUIDE.md",
    "docs/AUDIT_SCORECARD.md",
    "docs/pitch/DEMO_5MIN.md",
    "docs/legal/PILOT_AGREEMENT.md",
    "docs/legal/ENTERPRISE_LICENCE.md",
    "docs/legal/ORDER_FORM.md",
    "docs/legal/MUTUAL_NDA.md",
]

LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def test_relative_links_resolve():
    broken: list[str] = []
    for relative in PACK:
        path = ROOT / relative
        assert path.is_file(), relative
        for raw in LINK.findall(path.read_text(encoding="utf-8")):
            target = raw.strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not target:
                continue
            if not (path.parent / target).exists():
                broken.append(f"{relative} -> {target}")
    assert not broken, "broken relative links:\n" + "\n".join(broken)
