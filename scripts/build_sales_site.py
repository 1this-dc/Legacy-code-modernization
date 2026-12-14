"""Assemble the public site: the landing page at ``/`` and the index at ``/simple/``.

GitHub Pages serves one site per repository. The package index needs
``/simple/`` and the sales page needs the root, so both are written into one
output directory by this script.

The package index logic stays in :mod:`build_simple_index`; this module adds the
static landing page and refuses a layout that would shadow the index.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_simple_index


def build(dist: Path, site: Path, out: Path) -> list[Path]:
    """Write the index and copy the landing page into ``out``."""
    dist = Path(dist)
    site = Path(site)
    out = Path(out)

    landing = site / "index.html"
    if not landing.is_file():
        raise SystemExit(f"no landing page: {landing}")
    if (site / "simple").exists():
        raise SystemExit("site/simple would shadow the package index")

    build_simple_index.build(dist, out)

    copied: list[Path] = []
    for path in sorted(site.rglob("*")):
        if not path.is_file():
            continue
        # The site notes are for the operator, not for public visitors.
        if path.name.lower() == "readme.md":
            continue
        target = out / path.relative_to(site)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied.append(target)

    if not (out / "index.html").is_file():
        raise SystemExit("landing page missing from the output")
    if not (out / "simple" / "index.html").is_file():
        raise SystemExit("package index missing from the output")
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--site", type=Path, default=Path("site"))
    parser.add_argument("--out", type=Path, default=Path("_site"))
    args = parser.parse_args()

    copied = build(args.dist, args.site, args.out)
    print(f"landing page: {args.out / 'index.html'}")
    print(f"package index: {args.out / 'simple' / 'index.html'}")
    print(f"copied: {len(copied)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
