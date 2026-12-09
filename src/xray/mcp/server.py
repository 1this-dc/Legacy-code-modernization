"""FastMCP surface: four tools, flat schemas, fail-closed errors.

Transport is deliberately separate from policy. ``build_server`` can be driven
by stdio, streamable HTTP or an in-memory test session with identical behaviour.
The HTTP app carries its bearer guard from the moment it is built, so a host
that embeds the server cannot serve the writer tools unauthenticated.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field

from xray.audit import AuditLog
from xray.mcp import service
from xray.mcp.auth import ASGIApp, BearerAuthMiddleware
from xray.mcp.errors import XrayToolError
from xray.mcp.models import (
    AnalysisResult,
    EquivalenceResult,
    FieldLayoutInput,
    RefactorResult,
    RulesResult,
)

INSTRUCTIONS = """\
Legacy Code Modernization Engine (COBOL batch -> Java 21 / Spring Boot).

Workflow: analyze_cobol_module -> extract_business_rules ->
generate_equivalence_tests -> refactor_to_spring_boot. Analysis and rule
extraction are read-only. Both writers accept an optional output_dir that must
stay inside the workspace root.

Guarantees:
- Money is BigDecimal only. COMP-3 fields are audited for picture, scale,
  digit limit and pack/unpack exactness before any Java is returned.
- Arithmetic is deterministic. The optional local model may only propose names,
  javadoc and structure; a guard rejects anything containing arithmetic.
- CICS is out of scope and is refused with CICS_OUT_OF_SCOPE, never translated
  silently.
- Every refusal is an MCP tool error whose first token is a stable code such as
  MODULE_NOT_FOUND, PARSE_ERROR, PATH_ESCAPE or COMP3_PIC_UNPARSED.
"""


class XrayMCPServer(FastMCP):
    """FastMCP whose streamable HTTP app is guarded when it is built.

    The bearer middleware is applied by the server, not by the caller, so an
    embedded host (uvicorn, a gateway, a test client) cannot serve the writer
    tools unauthenticated by forgetting the wrapper. stdio never builds an HTTP
    app, so it needs no token.
    """

    def __init__(self, *args: Any, token: str | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._http_token = token or None

    def streamable_http_app(self) -> ASGIApp:
        if not self._http_token:
            raise ValueError(
                "refusing to build the streamable HTTP app without a bearer "
                "token: pass token= to build_server (CLI: --token or "
                "XRAY_MCP_TOKEN)"
            )
        return BearerAuthMiddleware(super().streamable_http_app(), self._http_token)


def build_server(
    root: Path | str | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    token: str | None = None,
    audit_log: str | Path | None = None,
) -> XrayMCPServer:
    """Build an MCP server bound to one workspace root.

    ``token`` is the bearer credential for the streamable HTTP transport. The
    server keeps it and refuses to build the HTTP app without one, so the guard
    cannot be lost by a caller that embeds the app directly. stdio ignores it.
    """
    workspace = Path(root or os.environ.get("XRAY_MCP_ROOT") or Path.cwd()).resolve()
    audit = AuditLog(audit_log)

    def guarded(tool: str, call):
        try:
            result = call()
        except XrayToolError as exc:
            audit.emit("mcp.tool", tool=tool, outcome="refused", code=exc.code)
            raise ToolError(exc.render()) from exc
        except Exception as exc:  # noqa: BLE001 - never leak a raw traceback to a client
            audit.emit(
                "mcp.tool", tool=tool, outcome="error", error=type(exc).__name__
            )
            raise ToolError(
                f"INTERNAL_ERROR: {type(exc).__name__}: {exc}"
            ) from exc
        audit.emit("mcp.tool", tool=tool, outcome="ok")
        return result

    server = XrayMCPServer(
        "xray_mcp",
        token=token,
        instructions=INSTRUCTIONS,
        host=host,
        port=port,
        stateless_http=True,
        json_response=True,
    )

    @server.tool(
        name="analyze_cobol_module",
        annotations={
            "title": "Analyze COBOL Module",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    def analyze_cobol_module(
        module_path: Annotated[
            str,
            Field(
                description="COBOL module path relative to the workspace root, e.g. "
                "fixtures/carddemo/cobol/CBACT04C.cbl",
                min_length=1,
                max_length=512,
            ),
        ],
    ) -> AnalysisResult:
        """Measure one COBOL module without changing it.

        Parses IBM Enterprise COBOL fixed-format source (UTF-8 or EBCDIC cp037),
        lowerers it to the engine IR and reports three things a portfolio review
        needs before a conversion is funded: a reproducible complexity risk score
        with per-paragraph detail, the DB2 tables the module reads and writes, and
        the percentage of statements that are unreachable from the entry paragraph.
        Unsupported constructs, including CICS, are listed rather than dropped.

        Args:
            module_path: Path relative to the workspace root. Absolute paths and
                traversal outside the root are refused.

        Returns:
            AnalysisResult with program identity and SHA-256, complexity_score,
            complexity_grade, complexity (per-paragraph metrics and formula),
            dead_code_percent, dead_code (unreachable paragraphs and statements),
            db2_tables, db2 summary and coverage (unsupported constructs, CICS,
            unparsed numeric pictures, copybooks).
        """
        return guarded(
            "analyze_cobol_module",
            lambda: service.analyze_module(workspace, module_path),
        )

    @server.tool(
        name="extract_business_rules",
        annotations={
            "title": "Extract Business Rules",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    def extract_business_rules(
        module_path: Annotated[
            str,
            Field(
                description="COBOL module path relative to the workspace root",
                min_length=1,
                max_length=512,
            ),
        ],
        include_evidence: Annotated[
            bool,
            Field(description="Include the raw source line for each rule as evidence"),
        ] = True,
    ) -> RulesResult:
        """Extract auditable monetary business rules with line citations.

        Every COMPUTE or ADD/SUBTRACT/MULTIPLY/DIVIDE assignment becomes a
        plain-English rule: the exact expression, the receiver's decimal scale,
        whether the receiver rounds or truncates, and the physical source line.
        Rule ids and the ruleset digest are content-derived, so two runs over the
        same bytes produce identical citations for a change-review pack.

        Args:
            module_path: Path relative to the workspace root.
            include_evidence: Attach the raw COBOL line to each rule (default true).

        Returns:
            RulesResult with program, source SHA-256, rule_count, ruleset_sha256
            and rules (id, title, statement, citation file:line, target, inputs,
            scale, rounded, evidence). Raises NO_RULES when the module has no
            arithmetic, and CICS_OUT_OF_SCOPE when CICS is present.
        """
        return guarded(
            "extract_business_rules",
            lambda: service.extract_business_rules(
                workspace, module_path, include_evidence=include_evidence
            )
        )

    @server.tool(
        name="generate_equivalence_tests",
        annotations={
            "title": "Generate Equivalence Tests",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    def generate_equivalence_tests(
        module_path: Annotated[
            str,
            Field(
                description="COBOL module path relative to the workspace root",
                min_length=1,
                max_length=512,
            ),
        ],
        transaction_log_path: Annotated[
            str,
            Field(
                description="Transaction log path relative to the workspace root "
                "(.csv, .log, .txt, .dat, .ebc)",
                min_length=1,
                max_length=512,
            ),
        ],
        log_format: Annotated[
            Literal["csv", "fixed"],
            Field(description="csv for extracts, fixed for byte-oriented EBCDIC logs"),
        ] = "csv",
        layout: Annotated[
            list[FieldLayoutInput] | None,
            Field(
                description="Field layout for fixed logs: name, start, length, kind "
                "(text/zoned/comp3), scale, signed"
            ),
        ] = None,
        encoding: Annotated[
            Literal["auto", "cp037", "utf-8"],
            Field(description="Fixed-log text encoding; cp037 is the mainframe default"),
        ] = "auto",
        package: Annotated[
            str,
            Field(
                description="Java package for the generated JUnit 5 class",
                pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$",
                max_length=200,
            ),
        ] = "com.acme.modernized",
        output_dir: Annotated[
            str | None,
            Field(
                description="Optional directory inside the workspace to write the suite into",
                max_length=512,
            ),
        ] = None,
    ) -> EquivalenceResult:
        """Turn recorded mainframe transactions into a JUnit 5 equivalence suite.

        Reads a CSV extract or a fixed-width EBCDIC log, replays every transaction
        through the bit-exact IR interpreter and emits a parameterized JUnit 5 test
        that asserts exact BigDecimal equality per field. Truncated records, bad
        packed sign nibbles, non-numeric amounts and missing required fields are
        rejected with the record index rather than zero-filled.

        Args:
            module_path: COBOL module relative to the workspace root.
            transaction_log_path: Log relative to the workspace root.
            log_format: csv (header row) or fixed (byte layout supplied separately).
            layout: Required for fixed logs; offsets are zero-based byte positions.
            encoding: auto, cp037 or utf-8 (auto means cp037 for fixed, utf-8 for csv).
            package: Java package of the generated test class.
            output_dir: Optional contained directory to write the suite into.

        Returns:
            EquivalenceResult with test_class, test_case_count, suite_sha256, the
            log summary (records, digest, columns), generated files and warnings.
        """
        return guarded(
            "generate_equivalence_tests",
            lambda: service.generate_equivalence_tests(
                workspace,
                module_path,
                transaction_log_path,
                log_format=log_format,
                layout=layout,
                encoding=encoding,
                package=package,
                output_dir=output_dir,
            )
        )

    @server.tool(
        name="refactor_to_spring_boot",
        annotations={
            "title": "Refactor to Spring Boot",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    def refactor_to_spring_boot(
        module_path: Annotated[
            str,
            Field(
                description="COBOL module path relative to the workspace root",
                min_length=1,
                max_length=512,
            ),
        ],
        llm: Annotated[
            Literal["off", "local"],
            Field(
                description="off for deterministic only; local for a loopback Ollama "
                "that may name and document but never compute"
            ),
        ] = "off",
        output_dir: Annotated[
            str | None,
            Field(
                description="Optional directory inside the workspace to write sources into",
                max_length=512,
            ),
        ] = None,
    ) -> RefactorResult:
        """Translate a batch module into Spring Boot with COMP-3 safety gates.

        Runs the deterministic AST emitter and audits every packed-decimal field
        before returning source: picture parseability, the 18-digit limit, scale,
        exact pack/unpack round-trips, absence of double/float, absence of
        banker's rounding and the presence of a MathContext on every division.
        A failure returns status=refused with no Java; it never returns code that
        merely looks plausible.

        Args:
            module_path: Path relative to the workspace root.
            llm: off, or local to attach model-written names/javadoc through the
                guard. The Java arithmetic is byte-identical in both modes.
            output_dir: Optional contained directory to write pom.xml and sources.

        Returns:
            RefactorResult with status ok/refused, java_sha256, generated files,
            comp3 fields and checks, llm mode and proposal count, and a refusal
            reason naming each failed check.
        """
        return guarded(
            "refactor_to_spring_boot",
            lambda: service.refactor_module(
                workspace, module_path, llm=llm, output_dir=output_dir
            )
        )

    return server
