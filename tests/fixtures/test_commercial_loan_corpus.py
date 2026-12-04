"""The commercial-loan estate corpus must generalize beyond the small fixtures.

Five interacting programs share two copybooks and exercise EVALUATE TRUE,
PERFORM ... THRU, CALL ... USING, COMP-3 packed decimals and level-88 flags.
Every expected value is hand-computed in the CSV, so agreement is evidence
rather than an interpreter artefact.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from xray import pipeline

FX = Path(__file__).resolve().parents[2] / "fixtures/corpus_commercial_loan"
EXPECTED_PROGRAMS = {"CLMAIN", "CLRATE", "CLAMORT", "CLFEE", "CLPOST"}


def test_manifest_hashes_match_every_shipped_file():
    manifest = json.loads((FX / "manifest.json").read_text(encoding="utf-8"))
    listed = {entry["path"] for entry in manifest["files"]}
    for entry in manifest["files"]:
        digest = hashlib.sha256((FX / entry["path"]).read_bytes()).hexdigest()
        assert digest == entry["sha256"], entry["path"]
    for path in sorted(FX.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            assert path.relative_to(FX).as_posix() in listed, path


def test_corpus_shape_and_required_constructs():
    programs = sorted((FX / "cobol").glob("*.cbl"))
    copybooks = sorted((FX / "copybooks").glob("*.cpy"))
    assert len(programs) == 5, [path.name for path in programs]
    assert len(copybooks) >= 2, [path.name for path in copybooks]

    source = "\n".join(
        path.read_text(encoding="utf-8") for path in programs + copybooks
    ).upper()
    for construct in (
        "EVALUATE TRUE",
        "PERFORM",
        "THRU",
        'CALL "CL',
        "USING",
        "COMP-3",
        "88 ",
    ):
        assert construct in source, construct
    assert source.count("CALL ") >= 4, "the driver must call every subprogram"


def test_analyze_executes_all_programs_and_matches_every_vector(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    data = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))

    assert data["coverage"]["clean"], data["coverage"]["unsupported"]
    assert {program["name"] for program in data["programs"]} == EXPECTED_PROGRAMS
    assert data["equivalence"]["cases_run"] == 12, data["equivalence"]["cases_run"]
    assert data["equivalence"]["total"] == 26, data["equivalence"]["total"]
    assert data["equivalence"]["passed"] == 26, [
        row for row in data["equivalence"]["rows"] if row["status"] != "pass"
    ]
    assert data["equivalence"]["fields_compared"] == 5, data["equivalence"]["fields"]

    per_program: dict[str, int] = {}
    for row in data["equivalence"]["rows"]:
        per_program[row["program"]] = per_program.get(row["program"], 0) + 1
    assert per_program == {
        "CLAMORT": 2,
        "CLFEE": 3,
        "CLMAIN": 15,
        "CLPOST": 4,
        "CLRATE": 2,
    }, per_program


def test_corpus_is_deterministic(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    pipeline.analyze(FX, first)
    pipeline.analyze(FX, second)
    assert (first / "snapshot.json").read_bytes() == (second / "snapshot.json").read_bytes()
