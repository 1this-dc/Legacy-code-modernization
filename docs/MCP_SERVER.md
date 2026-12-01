# MCP server

`xray-mcp` exposes the modernization engine to MCP clients (Claude Desktop,
VS Code, Cursor, CI agents) as four tools. The transport is a thin layer over
`xray.mcp.service`; parsing, arithmetic and Java emission remain the same code
the CLI runs, so an MCP result can be diffed against a CLI run byte for byte.

## Install and run

```bash
python -m pip install -e ".[mcp]"

# stdio (default) — what desktop clients spawn
PYTHONPATH=src python -m xray.mcp --root /path/to/estate

# streamable HTTP on loopback only
PYTHONPATH=src python -m xray.mcp --transport streamable-http --host 127.0.0.1 --port 8765
```

`--root` is the only readable and writable tree. Absolute paths, `..`
traversal and symlinks that resolve outside it are refused with `PATH_ESCAPE`.
A non-loopback `--host` is refused with exit code 2: the appliance is air-gapped
by contract.

## Client configuration

```json
{
  "mcpServers": {
    "cobol-xray": {
      "command": "python",
      "args": ["-m", "xray.mcp", "--root", "/srv/cobol-estate"],
      "env": { "PYTHONPATH": "/opt/cobol-xray/src" }
    }
  }
}
```

## Tools

| Tool | Read-only | Purpose |
|---|---|---|
| `analyze_cobol_module` | yes | Complexity risk score, DB2 table dependencies, dead-code percentage, unsupported constructs |
| `extract_business_rules` | yes | Deterministic rules with `file:line` citations, scale and rounding mode |
| `generate_equivalence_tests` | no (writes only with `output_dir`) | JUnit 5 parameterized suite replayed from a CSV or fixed-width EBCDIC transaction log |
| `refactor_to_spring_boot` | no | Deterministic AST→Spring Boot translation gated by COMP-3 safety checks |

All tools take `module_path` relative to `--root`. Every result is returned as
both structured content and JSON text.

### analyze_cobol_module

Returns `complexity_score` (0–100 risk index), `complexity_grade` (A–F),
`complexity.per_paragraph`, `dead_code_percent` (statement-weighted),
`dead_code.paragraphs`, `db2_tables` (name, operations, read/write, line
numbers) and `coverage` (unsupported constructs, CICS, unparsed numeric
pictures, copybooks). The scoring formula is returned in `complexity.method`
so it can be recomputed rather than trusted.

### extract_business_rules

Each rule carries `statement`, `citation` (`CBACT04C.cbl:41`), `target`,
`computes`, `scale`, `rounded`, `reachable` and the raw `evidence` line.
`ruleset_sha256` is content-derived: two calls on identical bytes return the
same digest, which makes the ruleset reviewable in a change ticket.

### generate_equivalence_tests

CSV logs need a header row; field names are matched case- and
underscore-insensitively (`acct_curr_bal` → `ACCT-CURR-BAL`). Fixed logs need a
`layout` of `{name, start, length, kind, scale, signed}` objects, where `kind`
is `text`, `zoned` or `comp3`. The oracle is the IR interpreter executing the
same IR the Java emitter consumes; expected values are the legacy outputs for
each logged transaction, not hand-written constants.

### refactor_to_spring_boot

Returns `status: "ok"` with `pom.xml`, `...Service.java` and a COMP-3 report,
or `status: "refused"` with no Java and `refusal_reason` naming each failed
check. `llm: "local"` may only add names, javadoc and structure through the
guard; `java_sha256` is identical for `off` and `local`.

## Error contract

Failures are MCP tool errors whose first token is a stable code:

| Code | Meaning |
|---|---|
| `MODULE_NOT_FOUND`, `LOG_NOT_FOUND` | Path inside the root does not exist |
| `PATH_ESCAPE` | Absolute path, traversal or symlink outside the root |
| `ENCODING_INVALID` | Neither UTF-8 nor plausible cp037 EBCDIC COBOL |
| `EMPTY_SOURCE`, `FILE_TOO_LARGE` | Empty or above the 2 MiB module limit |
| `UNSUPPORTED_EXTENSION` | Not `.cbl`, `.cob` or `.cpy` |
| `PARSE_ERROR` | Syntax error, with `file:line` |
| `COPYBOOK_MISSING`, `NO_PROCEDURE_DIVISION` | Unresolvable COPY, or data-only member |
| `CICS_OUT_OF_SCOPE` | CICS command present; reported by analysis, refused by writers |
| `NO_RULES` | No arithmetic to extract or translate |
| `TXNLOG_*` | Bad header, truncated record, bad packed sign, bad layout/value |
| `COMP3_*` | Packed-decimal safety gate failed (see `refusal_reason`) |

## Verification

```bash
python -m pytest tests/mcp -q
```

The suite drives the server through an in-memory MCP session and through a
spawned stdio process, covering schema discovery, annotations, all four tools
and malformed mainframe input.
