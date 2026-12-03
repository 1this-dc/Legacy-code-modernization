import hashlib
import json
from pathlib import Path

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def test_manifest_hashes_match():
    manifest = json.loads((FX / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["license"] == "Apache-2.0"
    assert manifest["files"]
    for entry in manifest["files"]:
        digest = hashlib.sha256((FX / entry["path"]).read_bytes()).hexdigest()
        assert digest == entry["sha256"], entry["path"]


def test_authoritative_parity_vectors_are_manifested():
    manifest = json.loads((FX / "manifest.json").read_text(encoding="utf-8"))
    paths = {entry["path"] for entry in manifest["files"]}
    assert "expected/parity_vectors.csv" in paths


def test_money_fixture_declares_packed_decimal_and_rounding():
    source = (FX / "cobol/CBACT04C.cbl").read_text(encoding="utf-8")
    assert "COMP-3" in source
    assert "ROUNDED" in source


def test_every_cobol_fixture_is_fixed_format():
    for path in sorted((FX / "cobol").glob("*.cbl")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert len(line) <= 80, f"{path.name}:{number} exceeds 80 columns"
