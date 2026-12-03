"""graph.db: one SQLite file holding nodes, edges, paragraphs, rules and dead code."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

from xray import pipeline
from xray.cobol.parser import parse_program
from xray.graph.build import build_graph
from xray.ir.lower import lower_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"
TABLES = {"programs", "nodes", "edges", "dead", "rules", "paragraphs", "paragraph_edges"}


def _table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in rows}


def _analyze(tmp_path: Path) -> tuple[dict, sqlite3.Connection]:
    out = tmp_path / "snap"
    pipeline.analyze(FX, out)
    snapshot = json.loads((out / "snapshot.json").read_text(encoding="utf-8"))
    assert (out / "graph.db").exists()
    return snapshot, sqlite3.connect(out / "graph.db")


def test_analyze_writes_every_graph_table(tmp_path):
    _, connection = _analyze(tmp_path)
    assert TABLES <= _table_names(connection)


def test_graph_db_counts_match_the_snapshot(tmp_path):
    snapshot, connection = _analyze(tmp_path)
    graph = snapshot["graph"]

    nodes = connection.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    edges = connection.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
    dead = connection.execute("SELECT COUNT(*) FROM dead").fetchone()[0]
    rules = connection.execute("SELECT COUNT(*) FROM rules").fetchone()[0]

    assert nodes == len(graph["nodes"])
    assert edges == len(graph["edges"])
    assert dead == len(graph["dead"])
    assert rules == sum(len(program["rules"]) for program in snapshot["programs"])


def test_graph_db_carries_paragraphs_and_their_edges(tmp_path):
    snapshot, connection = _analyze(tmp_path)

    paragraphs = connection.execute(
        "SELECT program, name, line FROM paragraphs ORDER BY program, name"
    ).fetchall()
    assert paragraphs
    assert {(row[0], row[1]) for row in paragraphs} >= {
        ("CBACT04C", "MAIN-PARA"),
        ("CBACT04C", "1000-PROCESS-ACCOUNTS"),
        ("CBACT04C", "2000-CALC-INTEREST"),
    }

    performs = connection.execute(
        "SELECT program, source, target FROM paragraph_edges WHERE kind='PERFORM'"
    ).fetchall()
    assert ("CBACT04C", "MAIN-PARA", "1000-PROCESS-ACCOUNTS") in performs


def test_graph_db_marks_the_planted_dead_paragraph(tmp_path):
    _, connection = _analyze(tmp_path)
    rows = connection.execute(
        "SELECT program, paragraph FROM dead ORDER BY program, paragraph"
    ).fetchall()
    assert ("CBACT01C", "9000-LEGACY-ADJUSTMENT") in rows


def test_build_graph_scans_the_cobol_directory_once(tmp_path, monkeypatch):
    programs = []
    for path in sorted((FX / "cobol").glob("*.cbl")):
        ast = parse_program(path, [FX / "copybooks"])
        programs.append((ast, lower_program(ast)))

    calls: Counter[str] = Counter()
    original = Path.glob

    def counting(self, pattern):
        calls[pattern] += 1
        return original(self, pattern)

    monkeypatch.setattr(Path, "glob", counting)
    build_graph(FX, programs)
    assert calls["*.cbl"] == 1
