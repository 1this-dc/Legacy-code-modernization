# COBOL X-Ray — Full-App Review, 11–12 Dec 2026

This review was requested after `0.2.1`. There was no Anthropic credential, so
`/cso` could not run. The strongest model installed locally, `qwen3.5:9b`
(9B), screened the source while every claim was checked by hand against the
code and the test suite.

## Scope and method

- Read the Python source under `src/xray`: CLI and pipeline, snapshot and
  signing, COBOL preprocessing and parsing, IR lowering and interpreter, graph
  rules and metrics, Java emitter and naming, compile/Maven/JUnit gates, harness
  evidence, API, MCP, audit trail, path containment, and packaging metadata.
- Read the dashboard JavaScript, HTML and CSS, including the auth, empty-state,
  graph and async boot paths.
- Ran the full suite with JDK 21 and GnuCOBOL 3.3 on PATH, then the focused
  regression tests for every change.
- Used `qwen3.5:9b` as a screening pass over source windows. The final sweep
  covered 100 windows and raised 73 findings; none survived triage. The sweep
  could not read the minified `cytoscape.min.js` (the request exceeded the
  model context), so that vendor file is excluded. Its useful output was
  triaged claim by claim.

## Confirmed bugs fixed in `0.2.2`

| Area | Symptom | Fix | Regression test |
|---|---|---|---|
| Java emitter | A program name with a hyphen (`MY-PROG`) produced `MY-PROGService`, which `javac` rejects | `codegen/naming.py` maps the program prefix to a Java-safe name; class collisions fail loudly | `test_java_emitter.py`, `test_java_contract.py` |
| CLI / pipeline | `generate --snapshot .../snapshot.json` exited with "containment root is not a directory" | `_snapshot_dir()` normalises a file or directory; evidence writes beside the file | `test_self_contained.py` |
| MCP / API | A `package` argument could contain Java keywords or path separators, and generated paths were joined unchecked | Package regex validation and `write_text_within` containment | `test_equivalence.py`, `test_junit.py` |
| API | A rejected snapshot or key leaked the extracted zip temporary directory | Cleanup on the failure path | `test_app.py` |
| Graph | Business rules inside IF, EVALUATE and READ were never extracted | `graph/rules.py` walks nested blocks | `test_rules.py` |
| Emitter | Two rules for one target collapsed to one method, dropping the second calculation | Distinct parameter lists emit as Java overloads; identical signatures are deduplicated | `test_emitter_control_flow.py` |
| Metrics | EVALUATE arms and fall-through/`PERFORM THRU` reachability were ignored | `mcp/metrics.py` walks nested blocks and mirrors graph reachability | `test_analyze.py` |
| Transaction log | Mixed-program logs replayed rows from every program | Filter by the `PROGRAM` column; `TXNLOG_PROGRAM_MISMATCH` when none match | `test_analyze.py` |
| Parser | `SUBTRACT a FROM b`, `MULTIPLY a BY b` and `DIVIDE a INTO b` read the preposition as an operand | Operands stop at TO/FROM/BY/INTO/GIVING; the receiver builds the expression | `test_parser.py` |
| Parser | `CALL ... USING BY REFERENCE a b` recorded `BY` and `REFERENCE` as fields | Skip the passing phrase | `test_parser.py` |
| Parser | `PROCEDURE DIVISION` with `USING` on the next line parsed the names as body | Header scan recognises the wrapped USING clause | `test_parser.py` |
| Parser | `VALUE ZERO` / `SPACES` reached `Decimal` as a word | Figurative constants are normalised | `test_parser.py` |
| Parser | `/` in the indicator area was treated as a comment | It is a page eject; the code is kept | parser suite |
| PIC | An unsigned zoned field accepted a negative sign | `data/pic.py` rejects the sign | `test_pic.py` |
| Compile gate | `javac` could hang forever | 120 s timeout with a failed report | `test_compile_gate.py` |
| JUnit gate | A hung JUnit process could hang the gate | Timeout and `OSError` are reported as a failed gate | `test_junit_gate.py` |
| MCP | `_rule_paragraph` missed nested rules and a warning named one fixed program | Recursive lookup and a program-neutral warning | `test_analyze.py` |
| Dashboard | An empty snapshot left the previous graph on screen | Destroy the graph before the empty check and show the empty state | `tests/e2e/test_browser_auth.py::test_browser_empty_graph_clears_the_old_one` |

## Model claims rejected after triage

The local sweep raised claims that were checked and rejected. Representative
examples:

| Claim | Why it is not a bug |
|---|---|
| Public API routes write the audit log | The condition excludes `public_api` (health and bootstrap); only authenticated routes are audited |
| A 401 response recurses forever | `authAttempts < 2` caps the retry; the second failure returns the response |
| `ast_nodes.py` has a mutable `dict` default | The field already uses `default_factory=dict` |
| The emitter uses `record` as an identifier | `_Symbols.unique` checks `JAVA_RESERVED`, so `record` becomes `recordValue` |
| Maven/JUnit missing tools fail silently | They return `mode="unavailable", ok=False` with a detail string |
| The gateway writes an unvalidated proposal | `validate(proposal)` runs before the file write |
| Column 72 truncation loses source | That is fixed-format COBOL; columns 73–80 are ignored by the language |
| The parser recovery loop swallows the file | It stops at a period or a line change and leaves the rest of the file to parse |

The sweep's findings were screening input, not a substitute for the tests. No
claim was accepted without a failing case or a code path that reproduced it.

## Verification

- Local suite: `PYTHONPATH=src python -m pytest -o addopts="" -q` with JDK 21
  and GnuCOBOL 3.3: **345 passed, 11 skipped, 0 failed**. The skips are the
  Windows symlink-privilege cases.
- Hosted workflow: run 48895520156 at `3333be5` passed on Python 3.11, 3.12
  and 3.13, each reporting **350 passed, 6 skipped, 0 failed**. The artifacts
  are attached to the `v0.2.2` release. A tag now also runs the `Local AI audit
  record` job, which checks `docs/security/local-audit.json`.
- Focused regression runs during the review: 37, 46, 52, 69 and the final
  codegen/graph/harness run, all green apart from the missing-JDK gate cases
  that require `JAVA_HOME` and pass in the full environment.

## Remaining limitations

- The security audit uses the strongest local model (`qwen3.5:9b`), not the
  hosted `/cso` harness, which needs an Anthropic credential. No `/cso` result
  is claimed; the local record and its triage are in
  `docs/SECURITY_AUDIT_2026-12-12.md`.
- No PyPI project exists; the wheel and sdist ship on the GitHub release.
- The audit is a local model with manual triage, not an independent auditor.
- The parser remains a deliberately scoped subset of COBOL; `CALL`, DB2, file
  I/O and CICS behavior stay bounded, as documented in the scorecard.
