# Local security sweep, 10 Dec 2026

The hosted `/cso` job needs an `ANTHROPIC_API_KEY` secret that this repository
does not have, so CI skips it. To get an independent read on the code without
that key, the security surface was reviewed by a local DeepSeek model on the
machine that built the release.

This is **screening, not an audit**. It is recorded so a reviewer can see what
was checked and how each claim was resolved. It does not replace `/cso`.

## Method

- Model: `deepseek-r1:8b` through Ollama at `http://127.0.0.1:11434`, with the
  reasoning loop skipped by prefilling `</think>` so the answer arrives inside
  the token budget.
- Scope: 12 files that parse hostile input or guard a boundary —
  `api/app.py`, `signing.py`, `paths.py`, `mcp/{server,service,loader,auth}.py`,
  `snapshot_schema.py`, `harness/{txnlog,evidence}.py`, `audit.py`,
  `llm/gateway.py`.
- Method: 130-line windows with 15-line overlap, 32 windows in total. Each
  window was sent with the file path and real line numbers, and the model was
  asked for JSON findings with severity, CWE, evidence, attack path and fix.
  Out of scope was stated up front: denial of service, rate limits and issues
  that need local admin access.
- No source left the machine.

## Result

| | Count |
|---|---|
| Critical | 0 |
| High | 9 |
| Medium | 15 |
| Confirmed after triage | **0** |

Every High was checked against the code it cited. All nine name a guard that
the cited code already has, so all nine are false positives.

## High findings and resolutions

| # | Cited location | Claim | Resolution |
|---|---|---|---|
| 1 | `api/app.py:148-149` | Evidence path traversal | `load_evidence()` reads the constant name `evidence.json` through `resolve_within`. No request value reaches it. |
| 2 | `api/app.py:97-107` | Traversal check runs after normalisation | The probe reads `scope["raw_path"]`, percent-decodes it and rejects `/`, `\`, NUL, `.` and `..` before Starlette normalises anything. The normalized path is used only for the auth decision. |
| 3 | `audit.py:116-155` | `prune` path traversal | `path` is the operator's `--log` argument. No HTTP route calls `prune`. |
| 4 | `harness/txnlog.py:64-130` | Traversal through CSV bytes | The CSV parser reads no files; a path has nothing to attach to. Malformed records are refused by `TXNLOG_BAD_VALUE` / `TXNLOG_TRUNCATED`. |
| 5 | `mcp/auth.py:37-42` | Bearer bypass, hard-coded token | There is no hard-coded token: it comes from `--token` / `XRAY_MCP_TOKEN`, is compared with `hmac.compare_digest`, and duplicate `Authorization` headers are refused. |
| 6 | `mcp/loader.py:252-273` | Traversal in `resolve_input` | `resolve_input` resolves both sides and refuses anything outside the root via `is_relative_to`. Absolute paths inside the root are allowed on purpose. |
| 7 | `mcp/server.py:117-126` | No checks on `module_path` | The checks live in `service` and `loader`, outside that window. The route passes the string straight to `service.analyze_module`, which calls `resolve_input`. |
| 8 | `paths.py:88-100` | `safe_component` misses symlinks | The function returns a single name, not a path, and refuses separators, `..`, NUL and every character outside `[A-Za-z0-9_.-]`. Symlinks are handled by `resolve_within`. |
| 9 | `signing.py:71` | Keyfile path traversal | The keyfile path is the operator's `--signing-key` / `XRAY_SIGNING_KEY`. It is not reachable from a request. |

## Medium findings

Fifteen Medium claims were resolved the same way. Thirteen are path traversal
on a value that never comes from a request (the signing key path, the audited
root, a snapshot directory the operator passed, or an output directory that
`_prepare_output` already resolves and contains). Two are parsing claims about
record length in `txnlog.py`; the parser refuses a short or long record instead
of padding it.

One claim is worth stating precisely: `paths.py:124-127` notes that a write is
resolved and then opened, so a local attacker who can create a symlink in that
directory between the two steps could redirect the write. The window is small,
the directory is the operator's output directory, and the code re-resolves after
`mkdir`. It needs local write access to a directory the attacker would already
control, so it is not a remote issue. It was not fixed in `0.2.0`; `0.2.1`
builds `graph.db` in a temporary file and moves it into place with `os.replace`,
so the final path is replaced rather than followed.

## Outcome

- No confirmed Critical, High or Medium finding. No code change was made and no
  `0.2.1` was cut.
- `0.2.0` remains the release, with the same artifacts and hashes.
- Hosted `/cso` is still unassessed. The CI job is skipped while the secret is
  absent; add `ANTHROPIC_API_KEY` under Settings → Secrets and variables →
  Actions to run it.

## Reproduce

```
XRAY_AUDIT_MODEL=deepseek-r1:8b XRAY_AUDIT_PREFILL=1 \
XRAY_AUDIT_OUT=build/local-cso-r1 \
  python scripts/local_security_audit.py
```

The raw per-window JSON is written under `build/` and is not shipped in the
wheel or the sdist.
