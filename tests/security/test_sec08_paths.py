"""SEC-08: adversarial containment tests for every reader."""

from __future__ import annotations

import json
import os
import stat
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xray import pipeline
from xray.api.app import create_app
from xray.cobol.preprocess import preprocess
from xray.graph.store import write_graph_db
from xray.paths import (
    PathEscape,
    extract_archive,
    resolve_within,
    safe_component,
    write_bytes_within,
)
from xray.snapshot_schema import SnapshotValidationError, load_snapshot_document

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


@pytest.mark.parametrize(
    "relative",
    [
        "../outside.txt",
        "..\\outside.txt",
        "/etc/passwd",
        "C:\\Users\\Public\\secret.txt",
        "nested/../../outside.txt",
        "nested/..\\..\\outside.txt",
        "bad\x00name",
    ],
)
def test_resolve_within_rejects_traversal_payloads(tmp_path, relative):
    root = tmp_path / "root"
    root.mkdir()
    (root / "inside.txt").write_text("ok")
    with pytest.raises(PathEscape):
        resolve_within(root, relative)


def test_resolve_within_accepts_a_real_file_and_rejects_a_symlink_escape(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "inside.txt").write_text("ok")
    (outside / "secret.txt").write_text("SECRET")
    assert resolve_within(root, "inside.txt", want_file=True).read_text() == "ok"

    link = root / "link.txt"
    try:
        link.symlink_to(outside / "secret.txt")
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    with pytest.raises(PathEscape):
        resolve_within(root, "link.txt", must_exist=True, want_file=True)


def test_safe_component_rejects_path_like_names():
    for value in ("../CBACT04C", "dir/file.cbl", "C:\\secret.cbl", "..", "A\x00B"):
        with pytest.raises(PathEscape):
            safe_component(value)


def _zip_with_member(path: Path, name: str, payload: bytes = b"SECRET") -> Path:
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr(name, payload)
    return path


@pytest.mark.parametrize(
    "member",
    ["../escaped.txt", "..\\escaped.txt", "/tmp/escaped.txt", "C:\\escaped.txt"],
)
def test_archive_extraction_rejects_path_members(tmp_path, member):
    archive = _zip_with_member(tmp_path / "evil.zip", member)
    target = tmp_path / "extract"
    with pytest.raises(PathEscape):
        extract_archive(archive, target)
    assert not (tmp_path / "escaped.txt").exists()


def test_archive_extraction_rejects_symlink_members(tmp_path):
    archive = tmp_path / "link.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        info = zipfile.ZipInfo("link")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        bundle.writestr(info, "../outside")
    with pytest.raises(PathEscape):
        extract_archive(archive, tmp_path / "extract")


def test_archive_extraction_rejects_duplicate_members(tmp_path):
    archive = tmp_path / "dupe.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("same.txt", b"one")
        bundle.writestr("./same.txt", b"two")
    with pytest.raises(PathEscape):
        extract_archive(archive, tmp_path / "extract")


def test_api_never_reads_cobol_from_a_snapshot_controlled_path(tmp_path):
    sources = tmp_path / "sources"
    import shutil

    shutil.copytree(FX, sources)
    snapshot = tmp_path / "snap"
    pipeline.analyze(sources, snapshot)

    # A hostile repository path must not be able to influence the API: the
    # snapshot carries the source and the endpoint never joins entry["file"].
    secret = tmp_path / "outside-secret.cbl"
    secret.write_text("       01 LEAKED PIC X(9).\n")
    (sources / "cobol" / "CBACT04C.cbl").write_text("       01 REPLACED PIC X(9).\n")
    client = TestClient(create_app(snapshot))
    detail = client.get("/api/programs/CBACT04C").json()
    assert "COMPUTE" in detail["cobol"]
    assert "LEAKED" not in detail["cobol"]
    assert "REPLACED" not in detail["cobol"]


def test_api_program_names_with_navigation_are_rejected(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    client = TestClient(create_app(snapshot))
    for name in ("..%2F..%2Fetc%2Fpasswd", "....//app", "%00", "..\\..\\secret"):
        assert client.get(f"/api/programs/{name}").status_code == 403


def test_api_evidence_symlink_escape_is_forbidden(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    outside = tmp_path / "outside.json"
    outside.write_text('{"secret": "SECRET"}', encoding="utf-8")
    evidence = snapshot / "evidence.json"
    evidence.unlink()
    try:
        evidence.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")

    client = TestClient(create_app(snapshot))
    response = client.get("/api/evidence")
    assert response.status_code == 403
    assert "SECRET" not in response.text


def test_snapshot_json_symlink_escape_is_rejected(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    outside = tmp_path / "outside.json"
    outside.write_text((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    (snapshot / "snapshot.json").unlink()
    try:
        (snapshot / "snapshot.json").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    with pytest.raises(SnapshotValidationError):
        load_snapshot_document(snapshot)


def test_standalone_snapshot_json_symlink_escape_is_rejected(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    outside = tmp_path / "outside.json"
    outside.write_text((snapshot / "snapshot.json").read_text(encoding="utf-8"))
    (snapshot / "snapshot.json").unlink()
    try:
        (snapshot / "snapshot.json").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    with pytest.raises(SnapshotValidationError):
        load_snapshot_document(snapshot / "snapshot.json")


def test_write_bytes_within_rejects_a_symlink_target(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("ORIGINAL", encoding="utf-8")
    target = root / "evidence.json"
    try:
        target.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    with pytest.raises(PathEscape):
        write_bytes_within(root, "evidence.json", b"REPLACED")
    assert outside.read_text(encoding="utf-8") == "ORIGINAL"


def test_signature_sidecar_symlink_escape_is_rejected(tmp_path):
    import base64
    from xray.signing import SignatureError

    keyfile = tmp_path / "key.json"
    keyfile.write_text(
        '{"algorithm":"hmac-sha256","key":"base64:'
        + base64.b64encode(b"k" * 32).decode()
        + '"}',
        encoding="utf-8",
    )
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot, signing_key=keyfile)
    outside = tmp_path / "outside.sig"
    outside.write_bytes((snapshot / "snapshot.json.sig").read_bytes())
    (snapshot / "snapshot.json.sig").unlink()
    try:
        (snapshot / "snapshot.json.sig").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    with pytest.raises(SignatureError):
        load_snapshot_document(snapshot, signing_key=keyfile)


def test_analyze_rejects_a_source_symlink_that_escapes_the_checkout(tmp_path):
    import shutil

    sources = tmp_path / "sources"
    shutil.copytree(FX, sources)
    outside = tmp_path / "outside.cbl"
    outside.write_text("       01 SECRET PIC X(9).\n", encoding="utf-8")
    target = sources / "cobol" / "CBACT04C.cbl"
    target.unlink()
    try:
        target.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")

    with pytest.raises(PathEscape):
        pipeline.analyze(sources, tmp_path / "snap")


def test_copybook_reads_cannot_follow_a_symlink_outside_the_tree(tmp_path):
    corpus = tmp_path / "corpus"
    (corpus / "cobol").mkdir(parents=True)
    (corpus / "copybooks").mkdir()
    outside = tmp_path / "outside.cpy"
    outside.write_text("       01 SECRET PIC X(9).\n", encoding="utf-8")
    try:
        (corpus / "copybooks" / "SECRET.cpy").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    source = corpus / "cobol" / "MAIN.cbl"
    source.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. MAIN.\n"
        "       DATA DIVISION.\n"
        "       COPY SECRET.\n"
        "       PROCEDURE DIVISION.\n"
        "           STOP RUN.\n",
        encoding="utf-8",
    )
    with pytest.raises(PathEscape):
        preprocess(source, [corpus / "copybooks"])


def test_graph_db_write_replaces_a_symlink_instead_of_following_it(tmp_path):
    target = tmp_path / "graph.db"
    outside = tmp_path / "outside.db"
    outside.write_bytes(b"ORIGINAL")
    try:
        target.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    snapshot = {"graph": {"nodes": [], "edges": [], "dead": []}, "programs": []}
    write_graph_db(target, snapshot, [])
    assert outside.read_bytes() == b"ORIGINAL"
    assert not target.is_symlink()
    assert target.read_bytes().startswith(b"SQLite format 3")


def test_api_does_not_serve_a_symlinked_junit_file(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    outside = tmp_path / "outside-junit.json"
    outside.write_text(json.dumps({"tests": 999, "passed": 999}))
    try:
        (snapshot / "junit.json").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")
    client = TestClient(create_app(snapshot))
    junit = client.get("/api/equivalence").json()["junit"]
    assert junit["mode"] == "not-run"
    assert junit["tests"] == 0
