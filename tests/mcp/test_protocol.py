"""The MCP surface itself: discovery, schemas, annotations and error contract."""

from __future__ import annotations

import asyncio
import os
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

CARD = "fixtures/carddemo/cobol"
LOG = "fixtures/carddemo/logs/cbact04c_txnlog.csv"
EXPECTED_TOOLS = {
    "analyze_cobol_module",
    "extract_business_rules",
    "generate_equivalence_tests",
    "refactor_to_spring_boot",
}


def test_exactly_the_four_contracted_tools_are_exposed(tools) -> None:
    assert {tool.name for tool in tools()} == EXPECTED_TOOLS


def test_every_tool_documents_inputs_and_outputs(tools) -> None:
    for tool in tools():
        assert tool.description and len(tool.description) > 120
        assert "module_path" in tool.inputSchema["properties"]
        assert "module_path" in tool.inputSchema["required"]
        assert tool.outputSchema is not None
        assert tool.outputSchema.get("type") == "object"


def test_annotations_describe_side_effects(tools) -> None:
    by_name = {tool.name: tool for tool in tools()}

    assert by_name["analyze_cobol_module"].annotations.readOnlyHint is True
    assert by_name["extract_business_rules"].annotations.readOnlyHint is True
    assert by_name["generate_equivalence_tests"].annotations.readOnlyHint is False
    assert by_name["generate_equivalence_tests"].annotations.idempotentHint is True
    assert by_name["refactor_to_spring_boot"].annotations.readOnlyHint is False
    assert by_name["refactor_to_spring_boot"].annotations.destructiveHint is False
    assert all(tool.annotations.openWorldHint is False for tool in tools())


def test_analyze_over_the_wire(call) -> None:
    result = call("analyze_cobol_module", {"module_path": f"{CARD}/CBACT04C.cbl"})

    assert result.isError is False
    payload = result.structuredContent
    assert payload["program"] == "CBACT04C"
    assert payload["complexity_score"] == pytest.approx(11.4)
    assert payload["dead_code_percent"] == 0.0
    assert payload["db2_tables"] == []
    assert "COMPUTE" in result.content[0].text or "complexity" in result.content[0].text


def test_db2_dependencies_over_the_wire(call) -> None:
    result = call("analyze_cobol_module", {"module_path": f"{CARD}/CBTRN02C.cbl"})

    assert result.isError is False
    assert result.structuredContent["db2_tables"][0]["name"] == "ACCT"


def test_rules_over_the_wire(call) -> None:
    result = call("extract_business_rules", {"module_path": f"{CARD}/CBACT04C.cbl"})

    assert result.isError is False
    rules = result.structuredContent["rules"]
    assert [rule["citation"] for rule in rules] == ["CBACT04C.cbl:41", "CBACT04C.cbl:43"]
    assert result.structuredContent["rule_count"] == 2


def test_equivalence_tests_over_the_wire(call) -> None:
    result = call(
        "generate_equivalence_tests",
        {"module_path": f"{CARD}/CBACT04C.cbl", "transaction_log_path": LOG},
    )

    assert result.isError is False
    payload = result.structuredContent
    assert payload["test_case_count"] == 2
    assert "CBACT04CEquivalenceTest" in payload["test_class"]
    assert payload["files"][0]["content"].count("@ParameterizedTest") == 1


def test_refactor_over_the_wire(call) -> None:
    result = call("refactor_to_spring_boot", {"module_path": f"{CARD}/CBACT04C.cbl"})

    assert result.isError is False
    payload = result.structuredContent
    assert payload["status"] == "ok"
    assert payload["comp3"]["safe"] is True
    assert any(file["path"].endswith("CBACT04CService.java") for file in payload["files"])


def test_missing_module_is_an_mcp_error(call) -> None:
    result = call("analyze_cobol_module", {"module_path": "fixtures/nope.cbl"})

    assert result.isError is True
    assert "MODULE_NOT_FOUND" in result.content[0].text
    assert "fixtures/nope.cbl" in result.content[0].text


def test_malformed_module_is_an_mcp_error_with_a_line(call) -> None:
    result = call("extract_business_rules", {"module_path": "tests/mcp/data/broken.cbl"})

    assert result.isError is True
    assert "PARSE_ERROR" in result.content[0].text
    assert "broken.cbl:8" in result.content[0].text


def test_cics_module_reports_coverage_instead_of_silence(call) -> None:
    result = call("analyze_cobol_module", {"module_path": "tests/mcp/data/cics.cbl"})

    assert result.isError is False
    assert result.structuredContent["coverage"]["cics"][0]["kind"] == "CICS"


def test_cics_refactor_is_an_mcp_error(call) -> None:
    result = call("refactor_to_spring_boot", {"module_path": "tests/mcp/data/cics.cbl"})

    assert result.isError is True
    assert "CICS_OUT_OF_SCOPE" in result.content[0].text


def test_bad_log_is_an_mcp_error(call) -> None:
    result = call(
        "generate_equivalence_tests",
        {"module_path": f"{CARD}/CBACT04C.cbl", "transaction_log_path": "nope.csv"},
    )

    assert result.isError is True
    assert "LOG_NOT_FOUND" in result.content[0].text


def test_stdio_transport_serves_the_same_four_tools(repo_root) -> None:
    """Spawn the real entry point and drive it as a client would."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "xray.mcp", "--root", str(repo_root)],
        env={**os.environ, "PYTHONPATH": str(repo_root / "src")},
    )

    async def _go():
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                result = await session.call_tool(
                    "analyze_cobol_module",
                    {"module_path": f"{CARD}/CBACT04C.cbl"},
                )
                return listed, result

    listed, result = asyncio.run(_go())

    assert {tool.name for tool in listed.tools} == EXPECTED_TOOLS
    assert result.isError is False
    assert result.structuredContent["program"] == "CBACT04C"


def test_invalid_enum_value_is_rejected_by_the_schema(call) -> None:
    result = call(
        "refactor_to_spring_boot",
        {"module_path": f"{CARD}/CBACT04C.cbl", "llm": "cloud"},
    )

    assert result.isError is True
