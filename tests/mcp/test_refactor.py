"""refactor_to_spring_boot: deterministic translation with COMP-3 safety gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from xray.mcp.comp3 import audit_java_source
from xray.mcp.service import refactor_module
from xray.llm.gateway import Proposal

CARD = "fixtures/carddemo/cobol/CBACT04C.cbl"


class StubGateway:
    def propose(self, request: str) -> Proposal:
        return Proposal("javadoc", "docs", "Accrues interest for one account.", "stub-model")


def test_translation_emits_spring_boot_sources(repo_root: Path) -> None:
    result = refactor_module(repo_root, CARD)

    assert result.status == "ok"
    paths = {file.path for file in result.files}
    assert "pom.xml" in paths
    assert "src/main/java/com/acme/modernized/CBACT04CService.java" in paths

    java = next(f for f in result.files if f.path.endswith("CBACT04CService.java"))
    assert "class CBACT04CService" in java.content
    assert "@Service" in java.content
    assert "BigDecimal" in java.content
    assert "double" not in java.content
    assert "float" not in java.content
    assert "HALF_EVEN" not in java.content
    assert "setScale(6, RoundingMode.HALF_UP)" in java.content
    assert "setScale(2, RoundingMode.DOWN)" in java.content


def test_comp3_audit_covers_every_packed_field(repo_root: Path) -> None:
    result = refactor_module(repo_root, CARD)

    names = {field.name for field in result.comp3.fields}
    assert {
        "ACCT-CURR-BAL",
        "ACCT-CREDIT-LIMIT",
        "ACCT-CURR-CYC-CREDIT",
        "ACCT-CURR-CYC-DEBIT",
        "WS-INTEREST-RATE",
        "WS-DAILY-INT-CALC",
        "WS-TOTAL-INT",
    } <= names
    assert all(field.byte_length == (field.digits + 2) // 2 for field in result.comp3.fields)
    assert result.comp3.safe is True
    assert {check.status for check in result.comp3.checks} <= {"pass", "warn"}
    assert any(check.id == "JVM_NOT_VERIFIED" and check.status == "warn"
               for check in result.comp3.checks)


def test_llm_mode_never_changes_money_arithmetic(repo_root: Path) -> None:
    deterministic = refactor_module(repo_root, CARD, llm="off")
    assisted = refactor_module(repo_root, CARD, llm="local", gateway=StubGateway())

    assert deterministic.java_sha256 == assisted.java_sha256
    assert deterministic.files[0].content == assisted.files[0].content
    assert assisted.llm_proposals == deterministic.llm_proposals + 2
    assert any(file.path.endswith(".md") for file in assisted.files)


def test_unparsable_comp3_picture_refuses_translation(repo_root: Path, tmp_path: Path) -> None:
    source = (
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. BADMONEY.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-BAD-MONEY PIC Z(9) COMP-3.\n"
        "       01  WS-BAD-WIDE  PIC S9(30)V99 COMP-3.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           COMPUTE WS-BAD-MONEY = 1.5\n"
        "           STOP RUN.\n"
    )
    (tmp_path / "BADMONEY.cbl").write_text(source, encoding="utf-8", newline="")

    result = refactor_module(tmp_path, "BADMONEY.cbl")

    assert result.status == "refused"
    assert result.files == []
    assert result.comp3.safe is False
    failed = {check.id for check in result.comp3.checks if check.status == "fail"}
    assert {"COMP3_PIC_UNPARSED", "COMP3_DIGIT_LIMIT"} <= failed
    assert result.refusal_reason is not None


def test_cics_is_refused_not_translated(repo_root: Path, xray_error) -> None:
    with xray_error("CICS_OUT_OF_SCOPE"):
        refactor_module(repo_root, "tests/mcp/data/cics.cbl")


def test_java_source_audit_catches_binary_float_and_bankers_rounding() -> None:
    unsafe = (
        "package x;\n"
        "class S {\n"
        "  double rate = 0.0525;\n"
        "  BigDecimal total = amount.divide(days).setScale(2, RoundingMode.HALF_EVEN);\n"
        "}\n"
    )

    failed = {check.id for check in audit_java_source(unsafe) if check.status == "fail"}

    assert {"JAVA_NO_BINARY_FLOAT", "JAVA_ROUNDING_MODE", "JAVA_DIVIDE_CONTEXT"} <= failed


def test_java_source_audit_passes_exact_bigdecimal_arithmetic() -> None:
    safe = (
        "package x;\n"
        "class S {\n"
        "  BigDecimal total = amount.divide(days, MathContext.DECIMAL128)\n"
        "      .setScale(2, RoundingMode.DOWN);\n"
        "}\n"
    )

    assert all(check.status == "pass" for check in audit_java_source(safe))


def test_translation_can_write_to_a_contained_directory(tmp_path: Path, repo_root: Path) -> None:
    (tmp_path / "CBACT04C.cbl").write_bytes((Path(repo_root) / CARD).read_bytes())

    result = refactor_module(tmp_path, "CBACT04C.cbl", output_dir="generated")

    assert (tmp_path / "generated" / "pom.xml").exists()
    assert (tmp_path / "generated" / "src/main/java/com/acme/modernized/CBACT04CService.java").exists()
    assert all((tmp_path / "generated" / file.path).exists() for file in result.files)
    assert all("generated/" not in file.path for file in result.files)


def test_output_directory_cannot_escape_the_workspace(repo_root: Path, xray_error) -> None:
    with xray_error("PATH_ESCAPE"):
        refactor_module(repo_root, CARD, output_dir="../../tmp/evil")
