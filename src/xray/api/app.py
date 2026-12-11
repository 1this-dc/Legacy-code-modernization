"""Read-only X-Ray dashboard API over a generated snapshot.

All source shown by the dashboard comes from the embedded snapshot. The API
never joins a user-controlled name to a filesystem path; the only disk reads are
fixed snapshot/evidence/Java paths resolved through :mod:`xray.paths`, which
rejects symlink and ``../`` escapes.
"""

from __future__ import annotations

import hmac
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from xray.audit import AuditLog, token_fingerprint
from xray.codegen.naming import service_class
from xray.harness.junit_gate import junit_telemetry
from xray.paths import PathEscape, resolve_within, safe_component
from xray.portable import materialize_snapshot
from xray.signing import (
    SignatureError,
    SigningKey,
    load_signing_key,
    load_signing_key_from_env,
)
from xray.snapshot_schema import (
    SnapshotValidationError,
    load_evidence_document,
    load_snapshot_document,
)

_HERE = Path(__file__).resolve().parent


def _unsafe_program_probe(scope: dict) -> bool:
    """Inspect the raw path before Starlette normalises encoded separators."""

    raw = scope.get("raw_path", b"").decode("latin-1").split("?", 1)[0]
    path = unquote(raw)
    prefix = "/api/programs/"
    if not path.startswith(prefix):
        return False
    name = path[len(prefix):]
    return bool(
        not name
        or any(character in name for character in ("/", "\\", "\x00"))
        or name in {".", ".."}
        or ".." in name.split(".")
    )


def create_app(
    snapshot_dir: Path,
    java_dir: Path | None = None,
    token: str | None = None,
    signing_key: str | Path | SigningKey | None = None,
    audit_log: str | Path | None = None,
) -> FastAPI:
    snapshot_dir, cleanup = materialize_snapshot(snapshot_dir)
    try:
        if signing_key is None:
            signing_key = load_signing_key_from_env()
        key = load_signing_key(signing_key)
        audit = AuditLog(audit_log)
        key_fingerprint = token_fingerprint(token)
        snapshot = load_snapshot_document(snapshot_dir, signing_key=key)
    except Exception:
        # A zip is extracted into a temporary directory; do not leak it when
        # the snapshot or its key is rejected.
        cleanup()
        raise

    java_root = Path(java_dir).resolve() if java_dir else (snapshot_dir.parent / "java")
    if not java_root.is_dir():
        java_root = None

    app = FastAPI(
        title="COBOL X-Ray",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.on_event("shutdown")(cleanup)

    public_api = {"/api/health"}

    def needs_auth(path: str) -> bool:
        return bool(token) and path.startswith("/api/") and path.rstrip("/") not in public_api

    def authorised(request: Request) -> bool:
        scheme, _, supplied = request.headers.get("authorization", "").partition(" ")
        return scheme.lower() == "bearer" and bool(supplied) and hmac.compare_digest(supplied, token or "")

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """The appliance serves bank source code; lock the document down."""
        denied = False
        if _unsafe_program_probe(request.scope):
            response = JSONResponse(
                {"detail": "invalid program name"}, status_code=403
            )
        elif needs_auth(request.url.path) and not authorised(request):
            denied = True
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
            # The trail records which surface was touched and the outcome, never
            # the source, the evidence text or the credential itself. Liveness
            # probes are excluded: they are not a security-relevant read and
            # would otherwise dominate the file.
            audit_path = request.url.path.rstrip("/")
            if audit.enabled and audit_path not in public_api:
                audit.emit(
                    "api.request",
                    method=request.method,
                    route=request.url.path,
                    status=response.status_code,
                    outcome=(
                        "denied"
                        if denied
                        else "error"
                        if response.status_code >= 400
                        else "ok"
                    ),
                    token_id=key_fingerprint,
                )
        return response

    app.mount("/static", StaticFiles(directory=_HERE / "static"), name="static")
    templates = Jinja2Templates(directory=str(_HERE / "templates"))
    evidence_digest_path = snapshot_dir / "evidence.json.sha256"

    def load_evidence() -> dict:
        try:
            return load_evidence_document(snapshot_dir, signing_key=key)
        except (SnapshotValidationError, SignatureError) as exc:
            raise HTTPException(status_code=403, detail="evidence unavailable") from exc

    def signed_junit() -> dict:
        """Use the signed evidence pack, never the mutable junit.json sidecar."""
        telemetry = load_evidence().get("java", {}).get("junit")
        return telemetry if isinstance(telemetry, dict) else junit_telemetry(None)

    def paginate(
        rows: list[dict],
        response: Response,
        path: str,
        limit: int,
        offset: int,
    ) -> list[dict]:
        """Window a list response and advertise the page in headers.

        The body stays a bare JSON array, so the dashboard is unchanged; the
        total, the window and the next link travel in headers. The cap keeps an
        estate-sized snapshot from producing an unbounded response, and a
        truncated page says so instead of looking complete.
        """
        total = len(rows)
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Offset"] = str(offset)
        response.headers["X-Limit"] = str(limit)
        if offset + limit < total:
            response.headers["Link"] = (
                f'<{path}?limit={limit}&offset={offset + limit}>; rel="next"'
            )
        return rows[offset : offset + limit]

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
            "sha256": snapshot["sha256"],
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
                "junit": signed_junit(),
            },
            "rules": sum(len(p["rules"]) for p in snapshot["programs"]),
        }

    @app.get("/api/graph")
    def graph() -> dict:
        return snapshot["graph"]

    @app.get("/api/equivalence")
    def equivalence() -> dict:
        data = dict(snapshot["equivalence"])
        # `junit.json` is diagnostics only. The signed evidence pack is the
        # authoritative source, so a writable sidecar cannot claim a green run.
        data["junit"] = signed_junit()
        return data

    @app.get("/api/evidence")
    def evidence(download: bool = False) -> JSONResponse:
        headers = {"Cache-Control": "no-store"}
        if download:
            headers["Content-Disposition"] = 'attachment; filename="evidence.json"'
        return JSONResponse(content=load_evidence(), headers=headers)

    @app.get("/api/evidence.sha256")
    def evidence_sha256() -> PlainTextResponse:
        try:
            target = resolve_within(
                snapshot_dir, evidence_digest_path.name, label="evidence digest",
                must_exist=True, want_file=True,
            )
        except PathEscape as exc:
            raise HTTPException(status_code=403, detail="evidence digest unavailable") from exc
        return PlainTextResponse(
            target.read_text(encoding="utf-8").strip(),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/dead")
    def dead(
        response: Response,
        limit: int = Query(500, ge=1, le=1000),
        offset: int = Query(0, ge=0),
    ) -> list[dict]:
        return paginate(snapshot["graph"]["dead"], response, "/api/dead", limit, offset)

    @app.get("/api/rules")
    def rules(
        response: Response,
        limit: int = Query(500, ge=1, le=1000),
        offset: int = Query(0, ge=0),
    ) -> list[dict]:
        rows = []
        for program in snapshot["programs"]:
            for rule in program["rules"]:
                rows.append({"program": program["name"], "file": program["file"], **rule})
        rows.sort(key=lambda row: (row["program"], row["citation"], row["id"]))
        return paginate(rows, response, "/api/rules", limit, offset)

    @app.get("/api/programs")
    def programs(
        response: Response,
        limit: int = Query(500, ge=1, le=1000),
        offset: int = Query(0, ge=0),
    ) -> list[dict]:
        rows = [
            {
                "name": p["name"],
                "file": p["file"],
                "rules": len(p["rules"]),
                "statements": p["statements"],
                "unsupported": p["unsupported"],
            }
            for p in snapshot["programs"]
        ]
        return paginate(rows, response, "/api/programs", limit, offset)

    @app.get("/api/programs/{name}")
    def program(name: str) -> dict:
        # Do not turn a traversal probe into a filesystem lookup. The name is
        # matched against snapshot data, but reject the shape explicitly so the
        # boundary is observable as 403 rather than an incidental 404.
        if (
            not name
            or any(character in name for character in ("/", "\\", "\x00"))
            or name in {".", ".."}
            or ".." in name.split(".")
        ):
            raise HTTPException(status_code=403, detail="invalid program name")
        entry = next((p for p in snapshot["programs"] if p["name"].upper() == name.upper()), None)
        if entry is None:
            raise HTTPException(status_code=404, detail="unknown program")
        try:
            safe_component(entry["file"], label="program file")
            safe_component(entry["name"], label="program name")
        except PathEscape as exc:
            raise HTTPException(status_code=403, detail="unsafe program metadata") from exc

        java_text = None
        if java_root is not None:
            relative = (
                f"src/main/java/com/acme/modernized/{service_class(entry['name'])}.java"
            )
            try:
                service = resolve_within(java_root, relative, label="java service")
            except PathEscape as exc:
                raise HTTPException(status_code=403, detail="unsafe java path") from exc
            if service.is_file():
                java_text = service.read_text(encoding="utf-8")

        dead_paragraphs = [
            d for d in snapshot["graph"]["dead"] if d["program"] == entry["name"]
        ]
        return {
            "name": entry["name"],
            "file": entry["file"],
            # Source is embedded: no repository checkout is required and no
            # snapshot-controlled filename is ever joined to a disk root.
            "cobol": entry.get("source", ""),
            "java": java_text,
            "rules": entry["rules"],
            "paragraphs": entry["paragraphs"],
            "data_items": entry["data_items"],
            "dead_paragraphs": dead_paragraphs,
        }

    return app
