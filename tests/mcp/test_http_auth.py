"""Bearer authentication for the MCP streamable HTTP transport (SEC-03)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp.types import LATEST_PROTOCOL_VERSION
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from xray.mcp.__main__ import main as mcp_main
from xray.mcp.auth import BearerAuthMiddleware
from xray.mcp.server import build_server

TOKEN = "mcp-test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
REPO = Path(__file__).resolve().parents[2]
MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": LATEST_PROTOCOL_VERSION,
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "0"},
    },
}


def make_client() -> tuple[TestClient, list[str | None]]:
    """A guarded stub app that records whether the downstream was reached."""

    reached: list[str | None] = []

    async def downstream(request):
        reached.append(request.headers.get("authorization"))
        return PlainTextResponse("ok")

    app = Starlette(routes=[Route("/mcp", downstream, methods=["GET", "POST"])])
    return TestClient(BearerAuthMiddleware(app, TOKEN)), reached


def test_missing_credentials_are_rejected():
    client, reached = make_client()
    response = client.post("/mcp")
    assert response.status_code == 401
    assert response.json() == {"detail": "authentication required"}
    assert response.headers["www-authenticate"] == 'Bearer realm="xray-mcp"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert reached == []


def test_wrong_token_is_rejected():
    client, reached = make_client()
    assert client.post("/mcp", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert reached == []


def test_malformed_authorization_is_rejected():
    client, reached = make_client()
    for value in (
        f"Basic {TOKEN}",  # wrong scheme
        TOKEN,  # no scheme at all
        f"Bearer {TOKEN} trailing",  # extra credential text
        "Bearer ",  # empty credential
        f"Bearer  {TOKEN}",  # two spaces
    ):
        assert client.post("/mcp", headers={"Authorization": value}).status_code == 401, value
    assert reached == []


def test_duplicate_authorization_headers_are_rejected():
    client, reached = make_client()
    headers = [("Authorization", f"Bearer {TOKEN}"), ("Authorization", f"Bearer {TOKEN}")]
    assert client.post("/mcp", headers=headers).status_code == 401
    assert reached == []


def test_correct_token_reaches_the_app():
    client, reached = make_client()
    response = client.post("/mcp", headers=AUTH)
    assert response.status_code == 200
    assert response.text == "ok"
    assert reached == [f"Bearer {TOKEN}"]


def test_scheme_is_case_insensitive():
    client, _ = make_client()
    assert client.post("/mcp", headers={"Authorization": f"bearer {TOKEN}"}).status_code == 200


def test_every_path_is_guarded():
    client, _ = make_client()
    assert client.get("/messages/").status_code == 401
    assert client.get("/").status_code == 401


def test_non_http_scopes_pass_through():
    seen: list[str] = []

    async def downstream(scope, receive, send):
        seen.append(scope["type"])

    async def receive():
        return {"type": "lifespan.startup"}

    async def send(message):
        return None

    asyncio.run(
        BearerAuthMiddleware(downstream, TOKEN)(
            {"type": "lifespan"}, receive, send
        )
    )
    assert seen == ["lifespan"]


def test_an_empty_token_is_refused_at_construction():
    with pytest.raises(ValueError):
        BearerAuthMiddleware(lambda scope, receive, send: None, "")


def test_the_server_returns_a_guarded_http_app():
    """The guard is part of building the app, not a step a host can forget."""

    server = build_server(root=REPO, token=TOKEN)

    assert isinstance(server.streamable_http_app(), BearerAuthMiddleware)


def test_building_the_http_app_without_a_token_is_refused():
    server = build_server(root=REPO)

    with pytest.raises(ValueError, match="bearer token"):
        server.streamable_http_app()


def test_embedded_http_app_rejects_an_unauthenticated_initialize():
    server = build_server(root=REPO, token=TOKEN)
    app = server.streamable_http_app()

    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        denied = client.post("/mcp", json=INITIALIZE, headers=MCP_HEADERS)
        assert denied.status_code == 401
        assert denied.json() == {"detail": "authentication required"}

        allowed = client.post(
            "/mcp", json=INITIALIZE, headers={**MCP_HEADERS, **AUTH}
        )
        assert allowed.status_code == 200
        assert allowed.json()["result"]["serverInfo"]["name"]
        assert TOKEN not in allowed.text


def test_http_transport_without_a_token_refuses_to_start(monkeypatch, capsys):
    monkeypatch.delenv("XRAY_MCP_TOKEN", raising=False)
    assert mcp_main(["--transport", "streamable-http"]) == 2
    error = capsys.readouterr().err
    assert "XRAY_MCP_TOKEN" in error and "--token" in error


def test_non_loopback_host_is_still_refused(monkeypatch, capsys):
    monkeypatch.setenv("XRAY_MCP_TOKEN", "t")
    assert mcp_main(["--transport", "streamable-http", "--host", "0.0.0.0"]) == 2
    assert "loopback-only" in capsys.readouterr().err


def test_stdio_still_builds_without_a_token(monkeypatch):
    monkeypatch.delenv("XRAY_MCP_TOKEN", raising=False)
    server = build_server(root=REPO)
    assert server is not None
