"""Write a PEP 503 package index for the built distributions.

GitHub Pages serves the result as a static site, so pip can install the
project by name from a URL that needs no account and no token. The layout is
the one pip expects::

    simple/index.html              project list
    simple/<project>/index.html    links to the files
    simple/<project>/<file>        the wheel and sdist

Every file link carries a ``#sha256=`` fragment, so pip checks the download.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import re
import shutil
from pathlib import Path

NORMALIZE = re.compile(r"[-_.]+")


def project_name(filename: str) -> str:
    """Return the PEP 503 name from a wheel or sdist filename."""
    if filename.endswith(".whl"):
        return NORMALIZE.sub("-", filename.split("-")[0]).lower()
    if filename.endswith(".tar.gz"):
        return NORMALIZE.sub("-", filename[: -len(".tar.gz")].rsplit("-", 1)[0]).lower()
    raise ValueError(f"not a wheel or sdist: {filename}")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def page(body: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html><head><meta charset="utf-8">'
        '<meta name="pypi:repository-version" content="1.0">'
        "</head><body>\n" + body + "</body></html>\n"
    )


def build(dist: Path, out: Path) -> list[Path]:
    files = sorted(
        path
        for path in dist.iterdir()
        if path.is_file() and (path.suffix == ".whl" or path.name.endswith(".tar.gz"))
    )
    if not files:
        raise SystemExit(f"no wheel or sdist in {dist}")

    if out.exists():
        shutil.rmtree(out)
    projects: dict[str, list[Path]] = {}
    for path in files:
        projects.setdefault(project_name(path.name), []).append(path)

    simple = out / "simple"
    simple.mkdir(parents=True)
    links = "".join(
        f'<a href="{name}/">{html.escape(name)}</a><br>\n' for name in sorted(projects)
    )
    (simple / "index.html").write_text(page(links), encoding="utf-8", newline="\n")

    written = [simple / "index.html"]
    for name, paths in sorted(projects.items()):
        folder = simple / name
        folder.mkdir()
        rows = []
        for path in paths:
            shutil.copy2(path, folder / path.name)
            rows.append(
                f'<a href="{html.escape(path.name)}#sha256={digest(path)}">'
                f"{html.escape(path.name)}</a><br>\n"
            )
        index = folder / "index.html"
        index.write_text(page("".join(rows)), encoding="utf-8", newline="\n")
        written.append(index)
        written.extend(folder / path.name for path in paths)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--out", type=Path, default=Path("_site"))
    args = parser.parse_args()

    written = build(args.dist, args.out)
    print(f"simple index: {len(written)} files under {args.out / 'simple'}")
    for path in written:
        print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
