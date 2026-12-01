"""Malformed mainframe input must fail closed with an actionable code."""

from __future__ import annotations

from pathlib import Path

import pytest

from xray.mcp.service import analyze_module, extract_business_rules

CARD = "fixtures/carddemo/cobol"


def test_invalid_utf8_and_unrecognisable_ebcdic_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "JUNK.cbl").write_bytes(b"\xff\xfe\x00\x01IDENTIFICATION?")

    with xray_error("ENCODING_INVALID"):
        analyze_module(tmp_path, "JUNK.cbl")


def test_zero_length_module_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "EMPTY.cbl").write_bytes(b"")

    with xray_error("EMPTY_SOURCE"):
        analyze_module(tmp_path, "EMPTY.cbl")


def test_oversized_module_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "HUGE.cbl").write_text("       * filler\n" * 200_000, encoding="utf-8")

    with xray_error("FILE_TOO_LARGE"):
        analyze_module(tmp_path, "HUGE.cbl")


def test_path_traversal_is_rejected(repo_root: Path, xray_error) -> None:
    with xray_error("PATH_ESCAPE"):
        analyze_module(repo_root, "../../../Windows/win.ini")


def test_symlink_pointing_outside_workspace_is_rejected(tmp_path: Path, xray_error) -> None:
    outside = tmp_path.parent / "outside-secret.cbl"
    outside.write_text(
        "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. SECRET.\n", encoding="utf-8"
    )
    link = tmp_path / "LINK.cbl"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not permitted on this host")

    with xray_error("PATH_ESCAPE"):
        analyze_module(tmp_path, "LINK.cbl")


def test_absolute_path_outside_workspace_is_rejected(repo_root: Path, xray_error) -> None:
    with xray_error("PATH_ESCAPE"):
        analyze_module(repo_root, "/etc/passwd")


def test_missing_module_is_reported(tmp_path: Path, xray_error) -> None:
    with xray_error("MODULE_NOT_FOUND"):
        analyze_module(tmp_path, "NOPE.cbl")


def test_wrong_extension_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")

    with xray_error("UNSUPPORTED_EXTENSION"):
        analyze_module(tmp_path, "notes.txt")


def test_syntax_error_reports_the_offending_line(tmp_path: Path, cobol_module, xray_error) -> None:
    name = cobol_module("BROKEN.cbl", "           COMPUTE = 5.\n")

    with xray_error("PARSE_ERROR") as caught:
        analyze_module(tmp_path, name)

    assert caught.value.location is not None
    assert ":8" in caught.value.location


def test_missing_copybook_is_reported_with_its_name(
    tmp_path: Path, cobol_module, xray_error
) -> None:
    name = cobol_module(
        "NOCOPY.cbl", "           CONTINUE.\n", data="       COPY NOSUCHBOOK.\n"
    )

    with xray_error("COPYBOOK_MISSING") as caught:
        analyze_module(tmp_path, name)

    assert "NOSUCHBOOK" in caught.value.message


def test_module_without_procedure_division_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "DATAONLY.cbl").write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. DATAONLY.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A PIC 9(3).\n",
        encoding="utf-8",
        newline="",
    )

    with xray_error("NO_PROCEDURE_DIVISION"):
        analyze_module(tmp_path, "DATAONLY.cbl")


def test_cics_is_reported_by_analysis(repo_root: Path) -> None:
    result = analyze_module(repo_root, "tests/mcp/data/cics.cbl")

    assert result.coverage.clean is False
    assert len(result.coverage.cics) == 1
    assert result.coverage.cics[0].kind == "CICS"
    assert "LINK" in result.coverage.cics[0].detail


def test_cics_blocks_rule_extraction(repo_root: Path, xray_error) -> None:
    with xray_error("CICS_OUT_OF_SCOPE"):
        extract_business_rules(repo_root, "tests/mcp/data/cics.cbl")


def test_ebcdic_source_is_transcoded(repo_root: Path, tmp_path: Path) -> None:
    text = (Path(repo_root) / CARD / "CBACT04C.cbl").read_text(encoding="utf-8")
    (tmp_path / "EBCDIC.cbl").write_bytes(text.encode("cp037"))

    result = analyze_module(tmp_path, "EBCDIC.cbl")

    assert result.program == "CBACT04C"
    assert result.encoding == "cp037"
    assert result.complexity.statements == 9


def test_unparsable_picture_is_surfaced_not_swallowed(
    tmp_path: Path, cobol_module
) -> None:
    name = cobol_module(
        "BADPIC.cbl",
        "           MOVE 1 TO WS-BAD.\n",
        data="       01  WS-BAD PIC Z(9) COMP-3.\n",
    )

    result = analyze_module(tmp_path, name)

    assert result.coverage.unparsed_pic == ["WS-BAD"]


def test_rule_extraction_rejects_a_module_without_procedure(
    tmp_path: Path, xray_error
) -> None:
    (tmp_path / "DATAONLY.cbl").write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. DATAONLY.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A PIC 9(3).\n",
        encoding="utf-8",
        newline="",
    )

    with xray_error("NO_PROCEDURE_DIVISION"):
        extract_business_rules(tmp_path, "DATAONLY.cbl")


def test_binary_module_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "BIN.cbl").write_bytes(b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 64)

    with xray_error("ENCODING_INVALID"):
        analyze_module(tmp_path, "BIN.cbl")


def test_module_with_only_whitespace_is_rejected(tmp_path: Path, xray_error) -> None:
    (tmp_path / "BLANK.cbl").write_bytes(b"       \n" * 20)

    with xray_error("EMPTY_SOURCE"):
        analyze_module(tmp_path, "BLANK.cbl")


def test_nonexistent_root_is_rejected(tmp_path: Path, xray_error) -> None:
    with xray_error("ROOT_NOT_FOUND"):
        analyze_module(tmp_path / "does-not-exist", "A.cbl")
