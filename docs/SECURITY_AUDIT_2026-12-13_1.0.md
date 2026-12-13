# Local AI security audit — 1.0 delta, 13 Dec 2026

This is the delta audit for `1.0.0`. The base is the 25-file run of 12 Dec and
the `0.3.0` delta of 13 Dec. Only two Python files changed for 1.0: the CLI
gained the `demo` subcommand, and `demo.py` is new. The two version-only edits
in `pipeline.py` and `snapshot.py` carry no logic change and only get a
refreshed hash.

## Scope

| File | Lines | Windows |
|---|---:|---:|
| `src/xray/cli.py` | 191 | 2 |
| `src/xray/demo.py` | 89 | 1 |

The bundled demo corpus (`src/xray/demo_corpus/`) is COBOL, CSV and an empty
copybook directory. It is data that the demo analyzes, not code the package
runs, so it is outside the reviewed set.

## Method

Same as `0.3.0`: `qwen3.5:9b` through Ollama, the same system prompt, 130-line
windows with a 15-line overlap, and the thinking pass at its default. Raw
answers are in `build/local-audit-110/`, which is not shipped.

```
XRAY_AUDIT_MODEL=qwen3.5:9b XRAY_AUDIT_OUT=build/local-audit-110 \
XRAY_AUDIT_TARGETS=src/xray/cli.py,src/xray/demo.py \
  python scripts/local_security_audit.py
```

## Result

| | Count |
|---|---:|
| Critical | 0 |
| High | 1 |
| Medium | 1 |
| Total this run | 2 |
| Confirmed after triage | **0** |

## Triage

A second pass over the final `demo.py` reviewed 1 window after the toolchain-skip fix
and raised 1 Medium claim: `json.loads` reads `snapshot.json`. The file is written by
the preceding `analyze` call in the same process, not by an attacker, and `json`
resolves no class from input. Rejected.

| # | Claim | Resolution |
|---|---|---|
| 1 | `--out` on `analyze` and `export` allows path traversal | `--out` is the operator's own destination on the command line, not a request field. The tool writes where its user tells it to; earlier sweeps already triaged the same class as operator-owned. Rejected. |
| 2 | `demo` copies the corpus to an unvalidated destination | The destination is `out / "corpus"`, derived from the operator's `--out`, and `copytree` creates it under that directory. The source is the package's own data. Rejected. |

No claim led to a code change.

## Record

`docs/security/local-audit.json` now carries the SHA-256 of `cli.py`, `demo.py`,
`pipeline.py` and `snapshot.py`. The two claims join the 65 earlier ones in the
totals (67 claims, 0 confirmed). `scripts/check_audit_record.py` still gates a
tag in one pass, and `/cso` is still not claimed.
