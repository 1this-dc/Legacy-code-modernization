# Local AI security audit, 12 Dec 2026

The project has no Anthropic credential, so the hosted gstack `/cso` harness
did not run. The strongest model installed on the build machine, `qwen3.5:9b`,
audited the security surface instead. This record replaces the hosted job; it
does **not** claim a `/cso` result.

## Method

- Model: `qwen3.5:9b` (9.0B, Q4_K_M, 6.6 GB) through Ollama 0.40.22 at
  `http://127.0.0.1:11434`. The thinking pass was disabled; the 0.2.2 review
  showed it did not finish a window inside five minutes.
- Scope: 25 files and 74 windows, 130 lines each with a 15-line overlap. The
  set is the security surface from 11 Dec plus the files changed in `0.2.2`:
  API and dashboard, CLI and audit trail, COBOL parser and preprocessor, Java
  emitter, naming, compiler and JUnit gates, graph rules and store, interpreter,
  MCP server/service/loader/auth/metrics, paths, pipeline, signing, snapshot and
  schema.
- Prompt: `scripts/local_security_audit.py`, with a system prompt that limits
  findings to issues a remote or file-level attacker can use. Denial of service,
  rate limits, local-admin issues and style are out of scope. No source left the
  machine.
- Raw answers: `build/local-cso-1212/` (not shipped). The merged report is
  `build/local-cso-1212/report.json`.
- Reproduction:

```
XRAY_AUDIT_MODEL=qwen3.5:9b XRAY_AUDIT_THINK=0 \
XRAY_AUDIT_OUT=build/local-cso-1212 \
XRAY_AUDIT_TARGETS=src/xray/api/app.py,src/xray/api/static/app.js,src/xray/api/static/graph.js,src/xray/audit.py,src/xray/cli.py,src/xray/cobol/parser.py,src/xray/cobol/preprocess.py,src/xray/codegen/compile_gate.py,src/xray/codegen/java_emitter.py,src/xray/codegen/naming.py,src/xray/graph/rules.py,src/xray/graph/store.py,src/xray/harness/junit_gate.py,src/xray/harness/txnlog.py,src/xray/ir/interp.py,src/xray/mcp/auth.py,src/xray/mcp/loader.py,src/xray/mcp/metrics.py,src/xray/mcp/server.py,src/xray/mcp/service.py,src/xray/paths.py,src/xray/pipeline.py,src/xray/signing.py,src/xray/snapshot.py,src/xray/snapshot_schema.py \
  python scripts/local_security_audit.py
```

## Result

| | Count |
|---|---:|
| Critical claims | 8 |
| High claims | 40 |
| Medium claims | 6 |
| Total claims | 54 |
| Confirmed after triage | **0** |
| Confirmed High or Critical | **0** |

The model reported at least one finding in every non-empty window, so the
uniform count is a sign it forced an answer per window, not a sign of coverage.
Each claim was checked against the cited lines.

## Triage

The 54 claims fall into three groups:

- **Operator-owned inputs (10).** `snapshot_dir` at app construction, the audit
  log path, the `analyze`, `generate` and `harness` arguments, the signing
  keyfile, the JUnit jar, the graph output path, and the MCP workspace root are
  typed by the operator, not sent by a request or a COBOL file. They are
  ordinary CLI paths, not a privilege boundary.
- **Already contained or guarded (18).** The API service path, copybook reads,
  JUnit telemetry, every MCP `module_path` and `output_dir`, snapshot and
  signature files, graph writes and archive members go through
  `resolve_within`, `write_text_within`, `resolve_input` or `is_relative_to`;
  the cited lines are the guard itself. `write_target_within` re-resolves after
  `mkdir`, so a parent symlink cannot redirect a write.
- **No exploitable sink (26).** The dashboard escapes every dynamic value with
  `esc()` before an HTML sink, including source lines in `numbered()`. The
  parser records `READ`, `CALL` and `COPY` names; it never opens or executes
  them. Java names come from a token set of letters, digits and hyphens, are
  folded to alphanumerics, and reserved words get a suffix. String and decimal
  literals go through `_java_string` or a numeric regex. `exec_sql` runs against
  an in-memory row dictionary, not a SQL engine. `csv` and `json` parsing build
  values only. SHA-1 labels graph rule ids; it is not used for signatures.
  `subprocess` uses an argument list, never a shell.

Representative Critical claims:

| # | Claim | Resolution |
|---|---|---|
| 12 | A COBOL `READ` file name allows path traversal | The name is stored as text in the IR. No file is opened from it; file I/O is inventory-level by design. |
| 14 | A copybook can escape its directory | `_find_copybook` calls `resolve_within` for every hit; a symlink copybook raises `PathEscape`, covered on Linux by `test_copybooks_cannot_follow_a_symlink_outside_the_tree`. |
| 16 | `new BigDecimal(...)` is unsafe deserialization | `BigDecimal(String)` parses a decimal literal. The value must match `[+-]?\\d+(\\.\\d+)?` before it reaches the constructor. |
| 17 | A COBOL value breaks out of a Java literal | Values pass through `_java_string`, which escapes `\\` and `"`, and come from one fixed-format line, so they cannot contain a newline. |
| 31 | Hostile SQL runs in the interpreter | `exec_sql` reads rows from `self.db`, a dict built from vector JSON. No SQL driver is imported and no statement is sent to a database. |
| 48 | Snapshot JSON deserializes hostile objects | `json.loads` builds dicts, lists, strings and numbers; no class is resolved from input. |

## What changed

No claim led to a code change. The audit is a screening pass by a local model
with manual triage, not an independent audit, and `/cso` remains not run. The
release gate is now `scripts/check_audit_record.py`: a tag fails when
`docs/security/local-audit.json` is missing, untriaged, or no longer matches
the SHA-256 of every audited file.

## Outcome

- No confirmed Critical, High or Medium finding.
- No source file changed for this audit.
- Hosted `/cso` is not claimed; the Anthropic-credentialed job is gone from CI.
