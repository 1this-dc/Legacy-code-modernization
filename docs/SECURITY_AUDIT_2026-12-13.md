# Local AI security audit, 13 Dec 2026

This is the delta audit for `0.3.0`. The base record is the 25-file run of
12 Dec 2026 ([SECURITY_AUDIT_2026-12-12.md](SECURITY_AUDIT_2026-12-12.md));
this run reviews the files that changed after it. As before, the project has no
Anthropic credential, so the hosted gstack `/cso` harness did not run and no
`/cso` result is claimed.

## Scope

`0.3.0` touches three code files: the Java emitter (runnable Spring Boot app,
`/health`) and the two gates that stub the Spring types the generated app now
imports. Version-only edits to `pipeline.py` and `snapshot.py` carry no logic
change, so they only get a refreshed hash.

| File | Lines | Windows |
|---|---:|---:|
| `src/xray/codegen/java_emitter.py` | 831 | 8 |
| `src/xray/codegen/compile_gate.py` | 179 | 2 |
| `src/xray/harness/junit_gate.py` | 333 | 3 |

## Method

- Model: `qwen3.5:9b` through Ollama at `http://127.0.0.1:11434`, same system
  prompt as the 12 Dec run: remote or file-level attackers only, no denial of
  service, no rate limits, no local-admin issues, no style.
- 13 windows of 130 lines with a 15-line overlap. The thinking pass was left at
  its default. A window that parsed to no finding object was asked again once
  without chain-of-thought; the schema example echoed back by the model is
  discarded instead of counted.
- Raw answers: `build/local-audit-1213/` (not shipped). The merged report is
  `build/local-audit-1213/report.json`.
- Reproduction:

```
XRAY_AUDIT_MODEL=qwen3.5:9b XRAY_AUDIT_OUT=build/local-audit-1213 \
XRAY_AUDIT_TARGETS=src/xray/codegen/java_emitter.py,src/xray/codegen/compile_gate.py,src/xray/harness/junit_gate.py \
  python scripts/local_security_audit.py
```

## Result

| | Count |
|---|---:|
| Critical claims | 4 |
| High claims | 5 |
| Medium claims | 2 |
| Total claims this run | 11 |
| Confirmed after triage | **0** |
| Confirmed High or Critical | **0** |

## Triage

| # | Claim | Resolution |
|---|---|---|
| 1 | `_decimal_literal` regex is unsafe deserialization | The regex is anchored with `re.fullmatch`. The model calls it a validation weakness, not an exploit, and no input reaches a sink from it. Rejected. |
| 2 | Level-88 `condition_value` breaks out of `new BigDecimal("...")` | The raw interpolation at line 291 only runs after `_decimal_literal(expected)` accepts the value, so it is digits, a sign and one point. Rejected. |
| 3 | `EXEC SQL` text injects into generated Java | The text lands in a `//` line comment built from one fixed-format COBOL line, which cannot hold a newline. No statement is emitted. Rejected. |
| 4 | `CALL` target and `USING` names inject into generated Java | **Real gap, fixed.** The values were interpolated raw; see "What changed". |
| 5 | `Class.forName` loads an attacker class | The class name is `service_class(target)`, computed at generation time through `program_prefix`, which keeps only `[A-Za-z0-9_]`. The literal is compiled into the generated class; no runtime input selects it. Rejected. |
| 6 | `service_class(program.name)` escapes the output tree | Same sanitizer: `../` becomes `_`, then empty, then `Program`. No separator survives. Rejected. |
| 7 | Same path, plus `rule.target` file names | `rule.target` already goes through its own filename sanitizer; `program.name` is covered by #6. Rejected. |
| 8 | `spring_stubs(directory)` writes outside the gate directory | `directory` is the gate's own work directory, created by the caller under `build/`; the stub names are fixed. Operator-owned. Rejected. |
| 9 | `read_junit_telemetry(snapshot_dir)` path traversal | The cited lines are `resolve_within` itself, and `snapshot_dir` is the operator's `--snapshot` argument. Operator-owned. Rejected. |
| 10 | `find_junit_jar(explicit)` reads any file | `explicit` is the operator's `--junit-jar` argument to a local gate. Operator-owned. Rejected. |
| 11 | `javac` runs attacker Java | The command is an argument list with no shell, and the sources are the generated classes and tests this tool wrote. Compiling generated Java is the gate's purpose. Rejected. |

## What changed

Claim 4 was correct in one respect: a COBOL value went into a generated Java
string without quoting. Three call sites changed in `java_emitter.py`:

- a quoted literal moved to a money field: `new BigDecimal(<quoted>)`;
- a `CALL` target and its `CALL ... USING` field names: `callProgram(<quoted>,
  ...)` and `get(<quoted>)`.

`_java_string` already escaped backslashes and quotes; the three sites now use
it. The scanner drops a backslash today, so the input path cannot reach them,
but the emitter also accepts an IR loaded from a snapshot, and a string that
ends early is a wrong-artifact bug in either case. `_move` keeps the same
output for every literal that is a decimal number.

A regression test covers both sites: a value with a backslash must come out as
`\"`-escaped Java. It is in `tests/codegen/test_java_emitter.py`.

## Effect on the record

`docs/security/local-audit.json` now carries the SHA-256 of the fixed
`java_emitter.py`, of both gates, and of `pipeline.py` and `snapshot.py`. The
11 claims join the 54 of 12 Dec in the totals (65 claims, 0 confirmed). The
tag gate, `scripts/check_audit_record.py`, checks every hash in one pass.

## Outcome

- No confirmed Critical, High or Medium finding.
- One hardening change, with a test, from claim 4.
- Hosted `/cso` is still not claimed, and no source left the machine.
