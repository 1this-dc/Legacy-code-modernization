# Local security sweep, 11 Dec 2026

The hosted `/cso` job still has no `ANTHROPIC_API_KEY` secret, so CI skips it.
This is the second local sweep used as an independent read on the code. It is
**screening, not an audit**, and it does not replace `/cso`.

## Method

- Model: `qwen3.5:9b` through Ollama 0.40.21 at `http://127.0.0.1:11434`. It is
  the largest model installed on the build machine (9.0B, Q4_K_M) and supports a
  thinking pass; the pass was disabled because the first window did not finish
  inside five minutes with it on. The same script can enable it with
  `XRAY_AUDIT_THINK=1`.
- Scope: 16 files and 47 windows, 130 lines each with a 15-line overlap. The
  12-file security surface from the 10 Dec sweep plus `cobol/parser.py`,
  `cobol/preprocess.py`, `pipeline.py` and `cli.py`, so the COBOL reader — the
  first thing hostile input reaches — was covered this time.
- Prompt: the same system prompt and JSON schema as the 10 Dec sweep. Only
  issues an attacker could use are in scope; denial of service, rate limits and
  local-admin issues are out of scope. No source left the machine.
- Raw per-window answers are in `build/local-cso-qwen/` (not shipped).

## Result

| | Count |
|---|---|
| Critical | 3 |
| High | 35 |
| Medium | 3 |
| Confirmed after triage | **0 new** |
| Real gaps found while triaging | **1** (fixed in `0.2.1`) |

Every claim was checked against the cited lines. The model reported at least one
finding in 41 of the 47 windows; the uniform count is a sign it forced an answer
per window rather than a sign of real coverage.

## Critical claims

| # | Cited location | Claim | Resolution |
|---|---|---|---|
| 1 | `cobol/parser.py:357-368` | `COPY ../../etc/passwd.` reads an arbitrary file | The copybook name capture is `[A-Za-z0-9_-]+`, so `.`, `/` and `\` cannot appear. The line never matches `_COPY_RE` and no file is opened. A regression test now covers it. |
| 2 | `cobol/preprocess.py:41-50` | Copybook resolution can walk outside its directory | The name has no traversal characters, but the check found a real gap: a **symlink** named `NAME.cpy` inside a copybook directory was followed when read. `0.2.1` sends every copybook hit through `resolve_within`, and a Linux test plants the symlink and requires `PathEscape`. |
| 3 | `pipeline.py:91-95` | Unsafe deserialization of `json.loads` columns | `json.loads` builds only dicts, lists, strings and numbers. Nothing is instantiated from a class path, and the values are used as transaction inputs, not executed. Not a deserialization vulnerability. |

## High and Medium claims

The 38 remaining claims fall into three groups: 7 operator-only paths, 17 that
cite a guard the cited function already has, and 14 that describe no
vulnerability.

- **Operator-only paths (7).** The snapshot directory, `--out`, the signing
  key, the audit log, the copybook directories and the signature file are
  arguments the operator types, not values from a request or a COBOL file. A
  hostile COBOL tree cannot set them.
- **Already guarded (17).** `module_path`, the transaction log, the program
  endpoint, the output directory, the signature sidecar and the archive members
  are resolved through `resolve_within`, `safe_component` or `resolve_input`;
  the cited lines call those helpers or sit next to them. The earlier sweep
  checked the same sites.
- **Not a vulnerability (14).** `json.loads` on the gateway response, the
  packaged JSON Schema, the evidence pack and the pipeline columns; CSV bytes
  read with no object construction; and a claimed temp-file write in
  `mcp/auth.py` where lines 12-30 are imports and constants. SQL text, `CALL`
  targets and `PROGRAM-ID` values are recorded in the graph and emitted as
  names; nothing executes them. Tokenization runs per 65-column line, so the
  claimed regex blow-up has no unbounded input. The remaining claims cite an
  error message that only quotes source text, a host-name extraction with no
  sink, and a packaged schema file that needs write access to the installed
  package.

The three Medium claims were the audit log path (operator), `module_path`
(guarded) and a JSON parse in `txnlog.py` that does not exist. None is open.

## What changed

`0.2.1` carries two code changes and one CI change:

1. **Copybook containment.** `_find_copybook` now calls `resolve_within` for
   every hit, so a symlink copybook cannot read outside the analyzed tree. This
   was the last reader that did not apply the containment policy stated in
   `paths.py`.
2. **Atomic `graph.db`.** The database is built in a temporary file in the
   output directory and moved with `os.replace`; a symlink at the target path is
   replaced, never followed. This closes the local-only race left open in the
   10 Dec record.
3. **Build provenance.** CI attests the wheel and sdist with
   `actions/attest-build-provenance`, so the release artifacts can be checked
   with `gh attestation verify`.

No other claim led to a code change. The analysis, generated Java and evidence
bytes for the shipped fixtures are unchanged from `0.2.0`.

## Outcome

- No confirmed Critical, High or Medium finding from the model.
- One real containment gap, found by verifying the copybook claims, is fixed in
  `0.2.1` together with the earlier `graph.db` race.
- Hosted `/cso` is still unassessed. Add `ANTHROPIC_API_KEY` under Settings →
  Secrets and variables → Actions to run it; the job fails closed on a missing,
  unfinished or unassessed report and on a supported High or Critical finding.

## Reproduce

```
XRAY_AUDIT_MODEL=qwen3.5:9b XRAY_AUDIT_THINK=0 \
XRAY_AUDIT_OUT=build/local-cso-qwen \
XRAY_AUDIT_TARGETS=src/xray/api/app.py,src/xray/signing.py,src/xray/paths.py,src/xray/mcp/server.py,src/xray/mcp/service.py,src/xray/mcp/loader.py,src/xray/mcp/auth.py,src/xray/snapshot_schema.py,src/xray/harness/txnlog.py,src/xray/harness/evidence.py,src/xray/audit.py,src/xray/llm/gateway.py,src/xray/cobol/parser.py,src/xray/cobol/preprocess.py,src/xray/pipeline.py,src/xray/cli.py \
  python scripts/local_security_audit.py
```

A different model is selected with `XRAY_AUDIT_MODEL`; the script asks Ollama
whether the model supports a thinking pass and only sends `think` when it does.
