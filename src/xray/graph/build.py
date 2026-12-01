"""Dependency graph extraction: programs, copybooks, JCL, datasets, DB2 tables.

Node identity is namespaced by kind (``JOB:``, ``CPY:``, ``DS:``, ``TBL:``;
programs keep their bare PROGRAM-ID). COBOL estates really do reuse names across
kinds — a copybook and a program can share one — so a shared id space would
silently overwrite nodes and understate the estate.
"""

from __future__ import annotations

import re
from pathlib import Path

_COPY_RE = re.compile(r"^\s*COPY\s+([A-Za-z0-9_-]+)", re.IGNORECASE | re.MULTILINE)
_PGM_RE = re.compile(r"EXEC\s+PGM=([A-Za-z0-9_-]+)", re.IGNORECASE)
_DSN_RE = re.compile(r"DD\s+DSN=([A-Za-z0-9_.\-]+)", re.IGNORECASE)


def build_graph(root: Path, programs: list[tuple[object, object]]) -> dict:
    """Build a deterministic node/edge set from parsed programs and JCL."""
    root = Path(root)
    nodes: dict[str, dict] = {}
    edges: set[tuple[str, str, str]] = set()

    def add_node(node_id: str, kind: str, label: str | None = None, **meta) -> None:
        existing = nodes.get(node_id)
        if existing is not None:
            if existing["kind"] != kind:
                raise ValueError(
                    f"node {node_id!r} declared as both {existing['kind']!r} and {kind!r}"
                )
            if label:
                existing["label"] = label
            existing["meta"].update({k: v for k, v in meta.items() if v is not None})
            return
        nodes[node_id] = {
            "id": node_id,
            "label": label or node_id,
            "kind": kind,
            "dead": False,
            "meta": {k: v for k, v in meta.items() if v is not None},
        }

    jcl_programs: set[str] = set()
    for jcl in sorted((root / "jcl").glob("*.jcl")):
        text = jcl.read_text(encoding="utf-8", errors="replace")
        job_match = re.search(r"^//([A-Za-z0-9_]+)\s+JOB", text, re.MULTILINE)
        job_name = (job_match.group(1) if job_match else jcl.stem).upper()
        job_id = f"JOB:{job_name}"
        add_node(job_id, "jcl", label=job_name)
        for pgm in _PGM_RE.findall(text):
            pgm = pgm.upper()
            add_node(pgm, "program")
            edges.add((job_id, pgm, "EXEC"))
            jcl_programs.add(pgm)
        for dsn in _DSN_RE.findall(text):
            dsn = dsn.upper()
            add_node(f"DS:{dsn}", "dataset", label=dsn)
            edges.add((job_id, f"DS:{dsn}", "DD"))

    called: set[str] = set()
    performed: set[str] = set()
    dead_paragraphs: list[dict] = []

    for ast, ir in programs:
        add_node(ast.name, "program", file=ast.file)
        instructions = ir.instructions()

        for path in sorted((root / "cobol").glob("*.cbl")):
            if path.name != ast.file:
                continue
            for copybook in _COPY_RE.findall(path.read_text(encoding="utf-8", errors="replace")):
                copybook = copybook.upper()
                add_node(f"CPY:{copybook}", "copybook", label=copybook)
                edges.add((ast.name, f"CPY:{copybook}", "COPY"))

        for instr in instructions:
            if instr.op == "CALL":
                target = str(instr.args.get("target", "")).upper()
                if target:
                    called.add(target)
                    edges.add((ast.name, target, "CALL"))
            elif instr.op == "PERFORM":
                performed.add(str(instr.args.get("target", "")).upper())
            elif instr.op in ("READ", "WRITE"):
                dataset = str(instr.args.get("file", "")).upper()
                if dataset:
                    add_node(f"DS:{dataset}", "dataset", label=dataset)
                    edges.add((ast.name, f"DS:{dataset}", instr.op))
            elif instr.op == "EXEC_SQL":
                table = instr.args.get("table")
                if table:
                    table = str(table).upper()
                    add_node(f"TBL:{table}", "table", label=table)
                    edges.add((ast.name, f"TBL:{table}", "SQL"))

        entry = ast.paragraphs[0].name if ast.paragraphs else ""
        for paragraph in ast.paragraphs:
            if paragraph.name != entry and paragraph.name not in performed:
                dead_paragraphs.append(
                    {
                        "program": ast.name,
                        "paragraph": paragraph.name,
                        "file": ast.file,
                        "line": paragraph.line,
                        "reason": "no-performer",
                    }
                )

    for name, node in nodes.items():
        if node["kind"] != "program":
            continue
        if name not in jcl_programs and name not in called:
            node["dead"] = True
            node["meta"]["dead_reason"] = "no-jcl-step-and-no-caller"

    for finding in dead_paragraphs:
        program_node = nodes.get(finding["program"])
        if program_node:
            program_node["meta"].setdefault("dead_paragraphs", []).append(finding["paragraph"])

    return {
        "nodes": sorted(nodes.values(), key=lambda n: (n["kind"], n["id"])),
        "edges": [
            {"source": s, "target": t, "kind": k}
            for s, t, k in sorted(edges)
        ],
        "dead": dead_paragraphs,
    }
