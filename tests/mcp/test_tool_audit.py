"""Every MCP tool call leaves one audit line (SEC-09)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session

from xray.mcp.server import build_server

REPO = Path(__file__).resolve().parents[2]
MODULE = "fixtures/carddemo/cobol/CBACT04C.cbl"


def records(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def call(server, name: str, arguments: dict):
    async def go():
        async with create_connected_server_and_client_session(server) as session:
            return await session.call_tool(name, arguments)

    return asyncio.run(go())


def test_successful_tool_call_is_audited(tmp_path: Path):
    log = tmp_path / "audit.jsonl"
    server = build_server(root=REPO, audit_log=log)

    result = call(server, "analyze_cobol_module", {"module_path": MODULE})

    assert result.isError is False
    rows = records(log)
    assert len(rows) == 1
    assert rows[0]["event"] == "mcp.tool"
    assert rows[0]["tool"] == "analyze_cobol_module"
    assert rows[0]["outcome"] == "ok"
    assert rows[0]["v"] == 1


def test_refused_tool_call_records_the_stable_code(tmp_path: Path):
    log = tmp_path / "audit.jsonl"
    server = build_server(root=REPO, audit_log=log)

    result = call(
        server,
        "analyze_cobol_module",
        {"module_path": "fixtures/carddemo/does-not-exist.cbl"},
    )

    assert result.isError is True
    rows = records(log)
    assert len(rows) == 1
    assert rows[0]["outcome"] == "refused"
    assert rows[0]["code"] == "MODULE_NOT_FOUND"
