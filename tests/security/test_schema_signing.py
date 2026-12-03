"""P1-2/P1-3: strict schema, signatures, embedded source and host scrubbing."""

from __future__ import annotations

import base64
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from xray import pipeline
from xray.api.app import create_app
from xray.harness.evidence import build_evidence
from xray.portable import export_archive
from xray.sanitize import host_paths_in
from xray.signing import SignatureError, load_signing_key
from xray.snapshot_schema import (
    SnapshotValidationError,
    load_evidence_document,
    load_snapshot_document,
    validate_snapshot,
)

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _hmac_keyfile(path: Path, *, byte: bytes = b"k") -> Path:
    key = byte * 32
    path.write_text(
        json.dumps(
            {"algorithm": "hmac-sha256", "key": "base64:" + base64.b64encode(key).decode()}
        ),
        encoding="utf-8",
    )
    return path


def _ed25519_keyfile(path: Path) -> Path:
    private = Ed25519PrivateKey.generate()
    raw = private.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    path.write_text(
        json.dumps(
            {
                "algorithm": "ed25519",
                "private_key": "base64:" + base64.b64encode(raw).decode(),
            }
        ),
        encoding="utf-8",
    )
    return path


def _ed25519_public_keyfile(private_keyfile: Path, path: Path) -> Path:
    data = json.loads(private_keyfile.read_text(encoding="utf-8"))
    raw = base64.b64decode(data["private_key"].split(":", 1)[1])
    private = Ed25519PrivateKey.from_private_bytes(raw)
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    path.write_text(
        json.dumps(
            {
                "algorithm": "ed25519",
                "public_key": "base64:" + base64.b64encode(public).decode(),
            }
        ),
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("kind", ["hmac", "ed25519"])
def test_signed_snapshot_and_evidence_verify_then_reject_tampering(tmp_path, kind):
    keyfile = _hmac_keyfile(tmp_path / "hmac.json") if kind == "hmac" else _ed25519_keyfile(
        tmp_path / "ed.json"
    )
    key = load_signing_key(keyfile)
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot, signing_key=keyfile)

    assert (snapshot / "snapshot.json.sig").is_file()
    assert (snapshot / "evidence.json.sig").is_file()
    assert load_snapshot_document(snapshot, signing_key=key)["programs"]
    assert load_evidence_document(snapshot, signing_key=key)["snapshot"]["sha256"]

    original = (snapshot / "snapshot.json").read_bytes()
    (snapshot / "snapshot.json").write_bytes(original + b"\n")
    with pytest.raises(SignatureError):
        load_snapshot_document(snapshot, signing_key=key)
    (snapshot / "snapshot.json").write_bytes(original)

    evidence = (snapshot / "evidence.json").read_bytes()
    (snapshot / "evidence.json").write_bytes(evidence.replace(b'"schema": 1', b'"schema": 2', 1))
    with pytest.raises(SignatureError):
        load_evidence_document(snapshot, signing_key=key)


def test_a_signed_snapshot_cannot_be_loaded_without_a_key(tmp_path):
    keyfile = _hmac_keyfile(tmp_path / "key.json")
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot, signing_key=keyfile)
    with pytest.raises(SignatureError):
        load_snapshot_document(snapshot)


def test_a_configured_key_requires_a_signature(tmp_path):
    keyfile = _hmac_keyfile(tmp_path / "key.json")
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    with pytest.raises(SignatureError):
        load_snapshot_document(snapshot, signing_key=keyfile)


def test_a_different_key_is_rejected(tmp_path):
    first = _hmac_keyfile(tmp_path / "first.json", byte=b"a")
    second = _hmac_keyfile(tmp_path / "second.json", byte=b"b")
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot, signing_key=first)
    with pytest.raises(SignatureError):
        load_snapshot_document(snapshot, signing_key=second)


def test_ed25519_public_key_can_verify_without_the_private_key(tmp_path):
    private_keyfile = _ed25519_keyfile(tmp_path / "private.json")
    public_keyfile = _ed25519_public_keyfile(private_keyfile, tmp_path / "public.json")
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot, signing_key=private_keyfile)
    assert load_snapshot_document(snapshot, signing_key=public_keyfile)["programs"]
    assert load_evidence_document(snapshot, signing_key=public_keyfile)["programs"]


def test_generate_re_signs_evidence_against_the_signed_snapshot(tmp_path):
    keyfile = _hmac_keyfile(tmp_path / "key.json")
    snapshot = tmp_path / "snap"
    java = tmp_path / "java"
    pipeline.analyze(FX, snapshot, signing_key=keyfile)
    pipeline.generate(snapshot, java, signing_key=keyfile)
    evidence = load_evidence_document(snapshot, signing_key=keyfile)
    assert evidence["java"]["files"]
    assert evidence["snapshot"]["sha256"]


def test_schema_rejects_unknown_fields_and_malformed_ir(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    document = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))

    unknown = dict(document)
    unknown["unexpected_build_data"] = {"root": "C:/Users/secret"}
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(unknown)

    missing_ir = dict(document)
    missing_ir.pop("ir")
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(missing_ir)

    path_like = json.loads(json.dumps(document))
    path_like["programs"][0]["file"] = "../outside.cbl"
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(path_like)

    ir_path = json.loads(json.dumps(document))
    ir_path["ir"][ir_path["programs"][0]["name"]]["file"] = "../../secret.cbl"
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(ir_path)

    bad_source = json.loads(json.dumps(document))
    bad_source["programs"][0]["source"] = "edited after signing"
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(bad_source)

    bad_instruction = json.loads(json.dumps(document))
    first = next(iter(bad_instruction["ir"].values()))
    first["paragraphs"][0]["instructions"][0] = {"$instr": {"op": "COMPUTE"}}
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(bad_instruction)

    manifest_escape = json.loads(json.dumps(document))
    manifest_escape["manifest"]["files"][0]["path"] = "../outside.cbl"
    with pytest.raises(SnapshotValidationError):
        validate_snapshot(manifest_escape)


def test_snapshot_has_no_absolute_root_or_host_paths(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    document = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    evidence = json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))

    assert "root" not in document
    assert str(FX.resolve().as_posix()) not in json.dumps(document)
    assert str(FX.resolve().as_posix()) not in json.dumps(evidence)
    assert not host_paths_in(document), host_paths_in(document)
    assert not host_paths_in(evidence), host_paths_in(evidence)
    assert "C:/Users/" not in json.dumps(document)
    assert "C:\\Users\\" not in json.dumps(document)
    assert "/home/" not in json.dumps(evidence)


def test_evidence_projects_maven_telemetry_without_command_or_temp_paths(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    document = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    report = {
        "mode": "maven",
        "ok": True,
        "compiled": True,
        "tests": 10,
        "passed": 10,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "duration_seconds": 0.2,
        "suites": ["CBACT04CEquivalenceTest"],
        "programs_expected": ["CBACT04C"],
        "programs_executed": ["CBACT04C"],
        "vector_counts": {"CBACT04C": {"expected": 8, "executed": 8, "passed": 8}},
        "detail": "mvn -o test exited 0",
        "command": [r"C:\Users\builder\.config\xray\mvn.cmd", "-o", "test"],
        "output": r"[INFO] skip non existing resourceDirectory C:\Users\builder\AppData\Local\Temp\xray-maven-1\project",
    }
    evidence = build_evidence(None, document, junit=report)
    text = json.dumps(evidence)
    assert "C:/Users/" not in text and "C:\\Users\\" not in text
    assert "xray-maven-1" not in text
    assert evidence["java"]["junit"]["tests"] == 10
    assert "command" not in evidence["java"]["junit"]
    assert "output" not in evidence["java"]["junit"]


def test_recorded_junit_telemetry_strips_command_and_host_paths(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    document = load_snapshot_document(snapshot)
    java = tmp_path / "java"
    java.mkdir()
    report = {
        "mode": "maven",
        "ok": True,
        "compiled": True,
        "tests": 10,
        "passed": 10,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "duration_seconds": 0.2,
        "suites": ["CBACT04CEquivalenceTest"],
        "programs_expected": ["CBACT04C"],
        "programs_executed": ["CBACT04C"],
        "vector_counts": {"CBACT04C": {"expected": 8, "executed": 8, "passed": 8}},
        "detail": "mvn -o test exited 0",
        "command": [r"C:\Users\builder\.config\xray\mvn.cmd", "-o", "test"],
        "output": r"[INFO] temp C:\Users\builder\AppData\Local\Temp\xray-maven-1",
    }
    pipeline._record_gate(snapshot, document, java, report)
    persisted = json.loads((snapshot / "junit.json").read_text(encoding="utf-8"))
    text = json.dumps(persisted)
    assert "command" not in persisted
    assert "output" not in persisted
    assert "C:/Users/" not in text and "C:\\Users\\" not in text
    assert persisted["tests"] == 10


def test_source_is_embedded_and_served_after_the_repository_is_deleted(tmp_path):
    sources = tmp_path / "sources"
    shutil.copytree(FX, sources)
    snapshot = tmp_path / "snap"
    pipeline.analyze(sources, snapshot)
    original = (snapshot / "snapshot.json").read_text(encoding="utf-8")
    assert "COMPUTE" in original
    shutil.rmtree(sources)

    client = TestClient(create_app(snapshot))
    detail = client.get("/api/programs/CBACT04C")
    assert detail.status_code == 200
    assert "COMPUTE" in detail.json()["cobol"]
    assert "WS-TOTAL-INT" in detail.json()["cobol"]


def test_portable_zip_serves_source_and_evidence_without_the_checkout(tmp_path):
    sources = tmp_path / "sources"
    shutil.copytree(FX, sources)
    keyfile = _hmac_keyfile(tmp_path / "key.json")
    snapshot = tmp_path / "snap"
    pipeline.analyze(sources, snapshot, signing_key=keyfile)
    archive = export_archive(snapshot, tmp_path / "portable.zip")
    shutil.rmtree(sources)
    shutil.rmtree(snapshot)

    client = TestClient(create_app(archive, signing_key=keyfile))
    assert client.get("/api/programs/CBACT04C").json()["cobol"].count("COMPUTE") >= 1
    assert client.get("/api/evidence").status_code == 200


def test_standalone_snapshot_json_serves_source_and_evidence(tmp_path):
    sources = tmp_path / "sources"
    shutil.copytree(FX, sources)
    snapshot = tmp_path / "snap"
    pipeline.analyze(sources, snapshot)
    shutil.rmtree(sources)

    # A buyer can ship the JSON artifact plus its sidecars without the whole
    # snapshot directory; the loader stages it safely in a temp directory.
    client = TestClient(create_app(snapshot / "snapshot.json"))
    assert "COMPUTE" in client.get("/api/programs/CBACT04C").json()["cobol"]
    assert client.get("/api/evidence").status_code == 200


def test_export_archive_is_deterministic(tmp_path):
    keyfile = _hmac_keyfile(tmp_path / "key.json")
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot, signing_key=keyfile)
    first = export_archive(snapshot, tmp_path / "one.zip")
    second = export_archive(snapshot, tmp_path / "two.zip")
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as bundle:
        assert "snapshot.json" in bundle.namelist()
        assert "evidence.json.sig" in bundle.namelist()
