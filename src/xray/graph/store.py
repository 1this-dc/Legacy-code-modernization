"""Persist the analysed estate into a single SQLite file.

``graph.db`` is the queryable copy of the snapshot: graph nodes and edges,
paragraphs and their PERFORM/GO edges, extracted rules and dead-code flags. It
is rebuilt from the already-parsed programs, so writing it costs one pass over
the IR and never re-reads the COBOL sources.
"""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

from xray.ir.model import walk_block

SCHEMA = """
CREATE TABLE programs (
    name TEXT PRIMARY KEY,
    file TEXT NOT NULL,
    paragraphs INTEGER NOT NULL,
    statements INTEGER NOT NULL,
    data_items INTEGER NOT NULL,
    clean INTEGER NOT NULL
);
CREATE TABLE nodes (
    id TEXT NOT NULL,
    kind TEXT NOT NULL,
    label TEXT NOT NULL,
    dead INTEGER NOT NULL,
    meta TEXT NOT NULL,
    PRIMARY KEY (id, kind)
);
CREATE TABLE edges (
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    kind TEXT NOT NULL,
    PRIMARY KEY (source, target, kind)
);
CREATE TABLE paragraphs (
    program TEXT NOT NULL,
    name TEXT NOT NULL,
    line INTEGER NOT NULL,
    dead INTEGER NOT NULL,
    PRIMARY KEY (program, name)
);
CREATE TABLE paragraph_edges (
    program TEXT NOT NULL,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    kind TEXT NOT NULL,
    thru TEXT NOT NULL,
    PRIMARY KEY (program, source, target, kind)
);
CREATE TABLE dead (
    program TEXT NOT NULL,
    paragraph TEXT NOT NULL,
    file TEXT NOT NULL,
    line INTEGER NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (program, paragraph)
);
CREATE TABLE rules (
    id TEXT PRIMARY KEY,
    program TEXT NOT NULL,
    target TEXT NOT NULL,
    statement TEXT NOT NULL,
    citation TEXT NOT NULL,
    confidence TEXT NOT NULL,
    rounded INTEGER NOT NULL,
    scale INTEGER NOT NULL
);
CREATE INDEX edges_source ON edges(source);
CREATE INDEX edges_target ON edges(target);
CREATE INDEX paragraphs_program ON paragraphs(program);
CREATE INDEX paragraph_edges_source ON paragraph_edges(program, source);
CREATE INDEX rules_program ON rules(program);
"""


def _paragraph_edges(programs: list[tuple[object, object]]) -> list[tuple]:
    rows: set[tuple[str, str, str, str, str]] = set()
    for ast, ir in programs:
        for paragraph, block in ir.paragraphs.items():
            for instr in walk_block(block):
                if instr.op == "PERFORM":
                    target = str(instr.args.get("target", "")).upper()
                    if target:
                        thru = str(instr.args.get("thru") or "").upper()
                        rows.add((ast.name, paragraph, target, "PERFORM", thru))
                elif instr.op == "GO":
                    label = str(instr.args.get("label", "")).upper()
                    if label:
                        rows.add((ast.name, paragraph, label, "GO", ""))
    return sorted(rows)


def write_graph_db(path: Path, snapshot: dict, programs: list[tuple[object, object]]) -> Path:
    """Write the database atomically, never through a pre-existing symlink.

    The file is built in a temporary file in the same directory and moved into
    place with ``os.replace``. A symlink planted at ``graph.db`` is replaced as
    a directory entry, never followed, so the write cannot escape the output
    directory even if the check and the open race.
    """

    path = Path(path)
    if path.is_dir():
        raise IsADirectoryError(str(path))
    graph = snapshot["graph"]
    dead_keys = {(item["program"], item["paragraph"]) for item in graph["dead"]}

    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.xray-", dir=str(path.parent)
    )
    os.close(descriptor)
    connection = sqlite3.connect(temporary)
    replaced = False
    try:
        connection.executescript(SCHEMA)
        connection.executemany(
            "INSERT INTO programs VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    program["name"],
                    program["file"],
                    program["paragraphs"],
                    program["statements"],
                    program["data_items"],
                    0 if program["unsupported"] else 1,
                )
                for program in sorted(snapshot["programs"], key=lambda item: item["name"])
            ],
        )
        connection.executemany(
            "INSERT INTO nodes VALUES (?, ?, ?, ?, ?)",
            [
                (
                    node["id"],
                    node["kind"],
                    node["label"],
                    1 if node.get("dead") else 0,
                    json.dumps(node.get("meta", {}), sort_keys=True),
                )
                for node in graph["nodes"]
            ],
        )
        connection.executemany(
            "INSERT INTO edges VALUES (?, ?, ?)",
            [(edge["source"], edge["target"], edge["kind"]) for edge in graph["edges"]],
        )

        paragraph_rows = []
        for ast, _ir in programs:
            for paragraph in ast.paragraphs:
                paragraph_rows.append(
                    (
                        ast.name,
                        paragraph.name,
                        paragraph.line,
                        1 if (ast.name, paragraph.name) in dead_keys else 0,
                    )
                )
        connection.executemany(
            "INSERT INTO paragraphs VALUES (?, ?, ?, ?)",
            sorted(paragraph_rows),
        )
        connection.executemany(
            "INSERT INTO paragraph_edges VALUES (?, ?, ?, ?, ?)",
            _paragraph_edges(programs),
        )
        connection.executemany(
            "INSERT INTO dead VALUES (?, ?, ?, ?, ?)",
            [
                (item["program"], item["paragraph"], item["file"], item["line"], item["reason"])
                for item in graph["dead"]
            ],
        )

        rule_rows = []
        for program in snapshot["programs"]:
            for rule in program["rules"]:
                rule_rows.append(
                    (
                        rule["id"],
                        program["name"],
                        rule["target"],
                        rule["statement"],
                        rule["citation"],
                        rule["confidence"],
                        1 if rule["rounded"] else 0,
                        int(rule["scale"]),
                    )
                )
        connection.executemany(
            "INSERT INTO rules VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            sorted(rule_rows),
        )
        connection.commit()
        connection.close()
        os.replace(temporary, path)
        replaced = True
    finally:
        if not replaced:
            connection.close()
            if os.path.exists(temporary):
                os.unlink(temporary)
    return path
