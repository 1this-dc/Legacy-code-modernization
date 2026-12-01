"""Shared fixtures for the MCP server tests.

The protocol tests drive a real in-memory MCP session rather than calling the
Python functions directly, so schema generation, argument validation and the
``isError`` contract are all exercised the way a client sees them.
"""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from pathlib import Path

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "fixtures/carddemo"


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def fixtures() -> Path:
    return FIXTURES


@pytest.fixture
def mcp_server(repo_root: Path):
    from xray.mcp.server import build_server

    return build_server(root=repo_root)


@pytest.fixture
def call(mcp_server):
    """Invoke a tool through a real MCP client session."""

    def _call(name: str, arguments: dict):
        async def _go():
            async with create_connected_server_and_client_session(mcp_server) as session:
                return await session.call_tool(name, arguments)

        return asyncio.run(_go())

    return _call


@pytest.fixture
def tools(mcp_server):
    def _tools():
        async def _go():
            async with create_connected_server_and_client_session(mcp_server) as session:
                return await session.list_tools()

        return asyncio.run(_go()).tools

    return _tools


@contextmanager
def raises_xray(code: str):
    """Assert an XrayToolError with a specific machine-readable code."""
    from xray.mcp.errors import XrayToolError

    with pytest.raises(XrayToolError) as caught:
        yield caught
    assert caught.value.code == code, f"expected {code}, got {caught.value.code}: {caught.value}"


@pytest.fixture
def xray_error():
    return raises_xray


@pytest.fixture
def cobol_module(tmp_path: Path):
    """Write a syntactically valid module and return its name."""

    def _write(name: str, body: str, data: str = "       01  WS-COUNTER PIC 9(3).\n") -> str:
        source = (
            "       IDENTIFICATION DIVISION.\n"
            "       PROGRAM-ID. TESTPROG.\n"
            "       DATA DIVISION.\n"
            "       WORKING-STORAGE SECTION.\n"
            f"{data}"
            "       PROCEDURE DIVISION.\n"
            "       MAIN-PARA.\n"
            f"{body}"
            "           STOP RUN.\n"
        )
        (tmp_path / name).write_text(source, encoding="utf-8", newline="")
        return name

    return _write
