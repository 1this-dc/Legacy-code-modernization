"""Read-only X-Ray dashboard API over a generated snapshot."""

from __future__ import annotations

import hmac
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

_HERE = Path(__file__).resolve().parent


def create_app(
    snapshot_dir: Path,
    java_dir: Path | None = None,
    token: str | None = None,
) -> FastAPI:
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

    public_api = {"/api/health"}

    def needs_auth(path: str) -> bool:
        return bool(token) and path.startswith("/api/") and path.rstrip("/") not in public_api

    def authorised(request: Request) -> bool:
        scheme, _, supplied = request.headers.get("authorization", "").partition(" ")
        return scheme.lower() == "bearer" and bool(supplied) and hmac.compare_digest(supplied, token or "")

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """The appliance serves bank source code; lock the document down."""
        if needs_auth(request.url.path) and not authorised(request):
            response = JSONResponse(
                {"detail": "authentication required"},
                status_code=401,
                headers={"WWW-Authenticate": 'Bearer realm="xray"'},
            )
        else:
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
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.mount("/static", StaticFiles(directory=_HERE / "static"), name="static")
    templates = Jinja2Templates(directory=str(_HERE / "templates"))
    evidence_path = snapshot_dir / "evidence.json"
    evidence_digest_path = snapshot_dir / "evidence.json.sha256"

    def load_evidence() -> dict:
        if not evidence_path.exists():
            raise HTTPException(status_code=404, detail="evidence pack not generated")
        return json.loads(evidence_path.read_text(encoding="utf-8"))

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"snapshot": snapshot},
        )

    @app.get("/healthz")
    @app.get("/api/health")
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

    @app.get("/api/evidence")
    def evidence(download: bool = False) -> JSONResponse:
        headers = {"Cache-Control": "no-store"}
        if download:
            headers["Content-Disposition"] = 'attachment; filename="evidence.json"'
        return JSONResponse(content=load_evidence(), headers=headers)

    @app.get("/api/evidence.sha256")
    def evidence_sha256() -> PlainTextResponse:
        if not evidence_digest_path.exists():
            raise HTTPException(status_code=404, detail="evidence digest not generated")
        digest = evidence_digest_path.read_text(encoding="utf-8").strip()
        return PlainTextResponse(digest, headers={"Cache-Control": "no-store"})

    @app.get("/api/dead")
    def dead() -> list[dict]:
        return snapshot["graph"]["dead"]

    @app.get("/api/rules")
    def rules() -> list[dict]:
        rows = []
        for program in snapshot["programs"]:
            for rule in program["rules"]:
                rows.append({"program": program["name"], "file": program["file"], **rule})
        return sorted(rows, key=lambda row: (row["program"], row["citation"], row["id"]))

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
