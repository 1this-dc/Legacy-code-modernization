"""`xray demo` runs the packaged corpus end to end."""

from __future__ import annotations

import json
from pathlib import Path

from xray.demo import run


def test_demo_runs_the_whole_pipeline(tmp_path, capsys):
    out = tmp_path / "demo"
    code = run(out, engine="junit")

    assert code == 0
    printed = capsys.readouterr().out
    assert "parity     3/3 fields over 3 vectors" in printed
    assert "compile        engine=" in printed

    snapshot = json.loads((out / "snapshot" / "snapshot.json").read_text(encoding="utf-8"))
    assert snapshot["version"] == "1.0.0"
    assert snapshot["equivalence"]["passed"] == 3
    assert snapshot["coverage"]["clean"] is True

    assert (out / "java" / "pom.xml").is_file()
    assert list((out / "java").rglob("INTERESTService.java"))
    assert list((out / "tests").rglob("INTERESTEquivalenceTest.java"))


def test_demo_reruns_into_the_same_directory(tmp_path):
    out = tmp_path / "demo"
    assert run(out, engine="junit") == 0
    assert run(out, engine="junit") == 0
    assert (out / "corpus" / "cobol" / "INTEREST.cbl").is_file()


def test_the_demo_corpus_ships_with_the_package(tmp_path):
    from xray.demo import corpus_root

    root = corpus_root()
    assert (root / "cobol" / "INTEREST.cbl").is_file()
    assert (root / "expected" / "parity_vectors.csv").is_file()


def test_demo_reports_a_missing_test_toolchain_as_a_skip(tmp_path, monkeypatch, capsys):
    import xray.demo as demo

    monkeypatch.setattr(demo, "find_maven", lambda: None)
    monkeypatch.setattr(demo, "find_maven_repo", lambda: None)
    monkeypatch.setattr(
        demo.pipeline,
        "build_gate",
        lambda *args, **kwargs: {
            "mode": "unavailable",
            "ok": False,
            "detail": "no launcher; more text after the semicolon",
            "tests": 0,
            "failures": 0,
        },
    )

    assert demo.run(tmp_path / "demo", engine="auto") == 0
    printed = capsys.readouterr().out
    assert "verify         skipped: no launcher" in printed
    assert "more text after the semicolon" not in printed
