"""Read-only X-Ray dashboard API over a generated snapshot."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

_HERE = Path(__file__).resolve().parent


def create_app(snapshot_dir: Path, java_dir: Path | None = None) -> FastAPI:
    snapshot_dir = Path(snapshot_dir)
    snapshot_path = snapshot_dir / "snapshot.json"
    if not snapshot_path.exists():
        raise FileNotFoundError(f"no snapshot at {snapshot_path}")
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    root = Path(snapshot["root"])
    java_root = Path(java_dir) if java_dir else snapshot_dir.parent / "java"

    app = FastAPI(
        title="COBOL X-Ray",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """The appliance serves bank source code; lock the document down."""
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        # style-src needs 'unsafe-inline' because Cytoscape sets element styles
        # through the CSSOM; scripts stay same-origin only, which is the actual
        # injection boundary.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "font-src 'self'; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        )
        return response

    app.mount("/static", StaticFiles(directory=_HERE / "static"), name="static")
    templates = Jinja2Templates(directory=str(_HERE / "templates"))

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"snapshot": snapshot},
        )

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok"}

    @app.get("/api/overview")
    def overview() -> dict:
        graph = snapshot["graph"]
        parity = snapshot["equivalence"]
        return {
            "sha256": snapshot.get("sha256")
            or (snapshot_dir / "SHA256").read_text().strip(),
            "programs": len(snapshot["programs"]),
            "nodes": len(graph["nodes"]),
            "edges": len(graph["edges"]),
            "dead_programs": [n for n in graph["nodes"] if n["dead"]],
            "dead_paragraphs": graph["dead"],
            "coverage": snapshot["coverage"],
            "parity": {
                "percent": parity["percent"],
                "passed": parity["passed"],
                "total": parity["total"],
                "junit": parity["junit"],
            },
            "rules": sum(len(p["rules"]) for p in snapshot["programs"]),
        }

    @app.get("/api/graph")
    def graph() -> dict:
        return snapshot["graph"]

    @app.get("/api/equivalence")
    def equivalence() -> dict:
        return snapshot["equivalence"]

    @app.get("/api/programs")
    def programs() -> list[dict]:
        return [
            {
                "name": p["name"],
                "file": p["file"],
                "rules": len(p["rules"]),
                "statements": p["statements"],
                "unsupported": p["unsupported"],
            }
            for p in snapshot["programs"]
        ]

    @app.get("/api/programs/{name}")
    def program(name: str) -> dict:
        entry = next((p for p in snapshot["programs"] if p["name"].upper() == name.upper()), None)
        if entry is None:
            raise HTTPException(status_code=404, detail="unknown program")
        cobol_path = root / "cobol" / entry["file"]
        service = java_root / "src/main/java/com/acme/modernized" / f"{entry['name']}Service.java"
        dead_paragraphs = [
            d for d in snapshot["graph"]["dead"] if d["program"] == entry["name"]
        ]
        return {
            "name": entry["name"],
            "file": entry["file"],
            "cobol": cobol_path.read_text(encoding="utf-8") if cobol_path.exists() else "",
            "java": service.read_text(encoding="utf-8") if service.exists() else None,
            "rules": entry["rules"],
            "paragraphs": entry["paragraphs"],
            "data_items": entry["data_items"],
            "dead_paragraphs": dead_paragraphs,
        }

    return app
