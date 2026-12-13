# COBOL X-Ray — Post-Remediation Audit Scorecard

**Verification date:** 13 Dec 2026

**Release:** `0.3.0`, tag `v0.3.0`, published 13 Dec 2026

**Scope:** parser, graph, interpreter, Java emitter, offline Maven and JUnit execution gates, packaging, snapshot signing, spec fidelity, release engineering

**Result:** PASS — 353 passed and 11 host-limited skips locally at `0.3.0`; the `0.2.2` hosted run passed 350 with 6 skipped on Python 3.11–3.13 at `3333be5`; Maven 10/10 (CardDemo) and 26/26 (commercial loan); JUnit 10/10 and 26/26; GnuCOBOL Tier B 12 cases / 26 fields; browser E2E green; `0.2.2` published with both artifacts and a GitHub-signed build-provenance attestation; `0.3.0` adds the runnable Spring Boot output

> Supersedes the interim short audit. The older short report's **133 passed / 1 failed / 1 skipped** result and its grades describe the **Before** state.

## Verification evidence

| Gate | What ran | Result |
|---|---|---|
| Full Python suite (local) | `PYTHONPATH=src python -m pytest -o addopts="" -q` with JDK 21 and GnuCOBOL 3.3 on PATH, at `0.3.0` | **353 passed, 11 skipped, 0 failed** (249.49 s) |
| Full Python suite (hosted) | Three Ubuntu jobs at `3333be5`, Python 3.11, 3.12 and 3.13 | **350 passed, 6 skipped, 0 failed** on each version |
| Local AI security audit | `scripts/local_security_audit.py` with `qwen3.5:9b`: 25 files and 74 windows on 12 Dec, plus 3 changed files and 13 windows on 13 Dec | **65 claims, 0 confirmed** (12 Critical, 45 High, 8 Medium); one hardening change with a test; the record and file hashes are in `docs/security/local-audit.json`; a tag runs `scripts/check_audit_record.py` |
| Maven discovery tests | `tests/codegen/test_maven_gate.py` | **6 passed**, including PATH-less `build/tools` resolution, the explicit override and both corpus gates |
| Offline Maven Spring Boot gate | `scripts/e2e.py --engine maven` → `mvn -o -B -ntp test` | **BUILD SUCCESS**, Surefire **10/10** (CardDemo) and **26/26** (commercial loan), 0 failures/errors/skips |
| JUnit execution | `scripts/e2e.py --engine junit` → console launcher 1.10.2 | **10/10** (CardDemo) and **26/26** (commercial loan), 0 failures/errors |
| Tier B GnuCOBOL oracle | `scripts/tier_b_oracle.py` → `cobc -x -std=default -fstatic-call` per vector | **12 cases / 26 fields**, cobc = hand reference = Python, Maven receipt re-checked |
| Wheel and sdist | `python -m build --outdir dist` in CI | `cobol_xray-0.2.2-py3-none-any.whl` and `cobol_xray-0.2.2.tar.gz`, each carrying `LICENSE` and `NOTICE`; both install into clean venvs, report `xray 0.2.2`, and pass `twine check`. Sizes and SHA-256 are on the `v0.2.2` release. |
| Build provenance | `actions/attest-build-provenance` on the Python 3.12 job | **created**; the GitHub attestation API returns the bundle for the wheel digest |
| Installed CLI | `analyze` → `harness emit` → `generate` → `harness verify` → `serve` | 3 programs, 3 services, 2 suites, gate green |
| Browser E2E | 18 Playwright assertions against the served dashboard | **17 checks pass + 1 informational note**, 0 failures, no console errors; the CI step is green |
| Browser bearer auth | `tests/e2e/test_browser_auth.py` | **401 → token prompt → 200**, session-only token storage |
| Snapshot signatures | HMAC-SHA256 and Ed25519 sidecars | sign, verify and tamper-reject covered |
| Lock and SBOM | CI integrity script | **765** hashed lock entries; **45** SBOM components, all hashed |
| Determinism | Maven and JUnit runs over the same analysis | CardDemo `08e7eb38…` and commercial `d5214b22…` identical across both engines |
| Snapshot portability | Embedded source and scrubbed host root | dashboard source and regeneration work without the COBOL tree |
| Copybook containment | `tests/security/test_sec08_paths.py::test_copybook_reads_cannot_follow_a_symlink_outside_the_tree` | passes on Linux; a symlinked copybook raises `PathEscape` |
| Atomic graph write | `tests/security/test_sec08_paths.py::test_graph_db_write_replaces_a_symlink_instead_of_following_it` | passes on Linux; the symlink is replaced and the outside file is unchanged |

The 11 local skips are all symlink-privilege tests (`tests/security/test_sec08_paths.py` ×10, `tests/mcp/test_malformed.py` ×1) that this Windows policy denies; the six hosted skips are the remaining host-specific cases. None is a product failure. No test is skipped for Maven: the offline toolchain is present, so both real-Maven integration tests execute.

## Audit Scorecard

| Dimension | Before | After | Basis for the After grade |
|---|---:|---:|---|
| **Parser** | C− | **B+** | Hand-written fixed-format parser handles `IF`/`EVALUATE` bodies, `PERFORM ... THRU`, `GO TO`, comparisons and mainline structure. Copybook reads now obey the same containment policy as every other reader. Still a deliberately scoped subset, not a general COBOL grammar. |
| **Graph** | C− | **B+** | `graph.db` is written from the same parsed IR, with programs, nodes, edges, paragraph edges, dead findings and rules, and is now replaced atomically. One fixture corpus is not an estate-scale test. |
| **Interpreter** | D | **B** | Control flow, paragraph fall-through, `PERFORM THRU`, `GO TO` and Decimal truncation/`ROUNDED` semantics are exercised by the suite and parity vectors. `CALL` and full DB2/file runtime behavior remain bounded. |
| **Java Emitter** | D | **A−** | The emitted project resolves real Spring Boot and JUnit dependencies, both suites execute green under Surefire (`mvn -o test`, 10/10), and since `0.3.0` it is a runnable service: `mvn package` writes an executable jar, `java -jar` starts Tomcat, and `/health` lists the migrated service beans. It has no controllers for business operations and no DB, JMS or file runtime wiring, and `CALL`, file I/O and DB2 targets remain bounded. |
| **Packaging** | D | **A−** | Wheel contains package data, both console scripts and runtime dependencies; a fresh venv can analyze, generate, emit, verify and serve. The lock is hashed, an SBOM ships, and CI attests build provenance for the wheel and sdist. Since `0.3.0` a PEP 503 index on GitHub Pages serves the package, so `pip install` works without a PyPI account. The minus is no PyPI project and no container image. |
| **Spec Fidelity** | D | **B+** | Evidence pack, canonical hash, `no-store`, signed snapshots and evidence, `/api/evidence`, `/api/dead`, `/api/rules`, a dashboard that reads JUnit from signed evidence, and a browser-tested 401 → token → 200 flow. MCP authentication and the JSONL audit trail exist; operating them is opt-in. |
| **Repo Hygiene** | F | **B** | Committed baseline, a root README, ignore rules and a full CI workflow that runs green on hosted Linux for Python 3.11–3.13. `v0.2.2` is published with both artifacts, attested by CI. The security audit is a recorded local-model run with hashed source, and there is no PyPI project. |

**Overall:** `0.2.2` is a finished, shipped correctness patch. Parity is exercised twice — by the Python interpreter and by a real offline Maven build of both generated suites — and the snapshot replays without the COBOL tree. Copybook reads and the `graph.db` write now follow the containment rule. The security audit runs on the operator machine with the strongest local model (`qwen3.5:9b`) and is recorded with a hash for every audited file; the gstack `/cso` harness needs a hosted Anthropic credential that this project does not use, so no `/cso` result is claimed. A release tag checks the record with `scripts/check_audit_record.py`.

## What changed in this pass

### `0.2.2` (12 Dec 2026)

A correctness patch from a full-app review. The snapshot format is unchanged;
Java output is regenerated with valid class names and contained paths.

- **Java-safe program names.** A COBOL name such as `MY-PROG` used to produce
  `MY-PROGService`, which `javac` rejects. `codegen/naming.py` now maps the
  prefix deterministically and fails loudly on a collision.
- **Snapshot file paths are accepted.** `generate` and `harness verify` take
  `.../snapshot.json` as well as the directory and write evidence beside it.
- **Arithmetic operands are read in the right order.** `SUBTRACT ... FROM`,
  `MULTIPLY ... BY`, `DIVIDE ... INTO` and `DIVIDE ... BY` no longer treat the
  preposition as an operand.
- **Parser edge cases.** `CALL ... USING BY REFERENCE` skips the passing
  phrase, a wrapped `PROCEDURE DIVISION USING` stays a header, `VALUE ZERO` and
  `VALUE SPACES` are normalised, and `/` in the indicator area is a page eject.
- **Nested business rules.** Rules inside IF, EVALUATE and READ are extracted;
  a target with several rules emits Java overloads instead of dropping all but
  the first.
- **Metrics.** The dead-code metric walks EVALUATE arms and follows fall-through
  and `PERFORM THRU` reachability.
- **Transaction log.** Replay filters rows by the `PROGRAM` column and reports
  `TXNLOG_PROGRAM_MISMATCH` when no row matches.
- **Gates and containment.** `javac` and the JUnit gate have timeouts; MCP
  `package` is validated and writes stay inside the output directory; the HTTP
  API removes a rejected snapshot's temporary directory; the dashboard clears
  the previous graph for an empty snapshot.

### `0.2.1` (11 Dec 2026)

- **Copybook reads are contained.** `_find_copybook` resolves every hit through `resolve_within`; a symlink named `NAME.cpy` can no longer read outside the analyzed tree. This was the last reader that skipped the policy in `paths.py`.
- **`graph.db` is written atomically.** The database is built in a temporary file in the output directory and moved into place with `os.replace`; a symlink at the target path is replaced, never followed. This closes the local-only race left open in the 10 Dec sweep.
- **CI attests build provenance.** The Python 3.12 job runs `actions/attest-build-provenance` for the wheel and sdist. `gh attestation verify` and the attestation API both resolve the bundle.
- **Docs stop claiming old gaps.** The scorecard no longer says `CHANGELOG`/`CONTRIBUTING` are absent, Tier B on Linux is unproven, or MCP authentication is open.

### `0.2.0` (10 Dec 2026)

- **The Spring build is real and offline.** `--engine maven` resolves the actual dependency graph from a seeded repository, compiles `src/main` and `src/test`, and lets Surefire execute both suites with `-o`; the run reports `BUILD SUCCESS` and 10/10 vectors.
- **Maven discovery is deterministic.** `build/tools/apache-maven-*` and `build/tools/m2` win over PATH and `~/.m2`, and a regression test exercises that layout without PATH or `MAVEN_HOME`.
- **CI runs the whole pipeline.** Pinned Maven and JUnit, a seeded offline repository, the full pytest suite, the JUnit gate, the Maven gate, the wheel install and the browser E2E are all steps in `.github/workflows/ci.yml`.
- **Supply chain is pinned.** `requirements.lock` carries 765 hashes and `sbom.json` has 45 hashed components; CI verifies both before running anything.
- **Snapshots and evidence are signed.** HMAC-SHA256 and Ed25519 detached sidecars are verified on read and fail closed; the dashboard serves source from the embedded snapshot, not from the build host.
- **The gate counts vectors.** Both engines must execute exactly 8 + 2 vectors, and a suite that drops cases now fails instead of staying green.
- **Browser auth is exercised.** A dedicated Playwright test (`tests/e2e/test_browser_auth.py`) drives the real 401 → token prompt → 200 lifecycle and asserts session-only token storage; the dashboard E2E adds 18 assertions with zero failures.
- **Release mechanics exist.** README, quickstart, offline rules, the relative-path evidence fix and the annotated `v0.2.0-rc.1` tag are in the repository.

## Remaining limitations

1. ~~**The workflow has never run on a hosted runner.**~~ Resolved 10 Dec 2026: three Ubuntu jobs passed at `ca9bb91` with 328 passed and 5 skipped, and the `v0.2.0-rc.2` pre-release carries both artifacts.
2. **The audit is a local model, not `/cso`.** The hosted `/cso` harness needs an Anthropic credential and is not used; no `/cso` result is claimed. The audit runs on the operator machine through `scripts/local_security_audit.py` with `qwen3.5:9b`, and `docs/security/local-audit.json` records the model, the triage and a SHA-256 for every audited file. A tag fails when the record is missing, untriaged or stale.
3. **The generated service is a shell around the migrated logic.** Since `0.3.0` it carries `@SpringBootApplication`, a repackaged executable jar and a `/health` endpoint that lists the migrated beans. It has no controllers for business operations and no database, JMS or file runtime wiring; callers use the generated service classes directly.
4. **The Maven repository must be seeded online once.** The gate itself never downloads, but an air-gapped host needs a pre-populated `build/tools/m2` (or `XRAY_MAVEN_REPO`).
5. **Two fixture corpora, not an estate.** CardDemo plus the five-program commercial-loan corpus exercise `CALL`, `COMP-3` and level-88 flags, and the Tier B oracle runs wherever `cobc` is installed; DB2, file I/O and JCL stay inventory-level, so there is still no estate-scale evidence.
6. **`GO TO`, `CALL`, file I/O and DB2 are bounded.** CICS is out of scope and reported; `EXEC SQL` is inventoried but not executed; JCL/VSAM/QSAM/GDG are inventory-level only.
7. **Security controls exist; operating them is still the operator's job.** MCP `streamable-http` refuses to start without a bearer token, API and MCP calls can append a structured JSONL trail (token fingerprint only), `xray audit prune` applies retention atomically, and list endpoints cap at 1000 rows with `Link` pagination. What remains is policy: dashboard bearer auth is opt-in, the trail is written only when `--audit-log` is configured, and nothing schedules pruning.
8. **Eleven tests are host-limited.** Windows symlink policy denies the privilege those tests need, so they skip rather than pass; the two containment tests run in CI, where the hosted jobs skip six.

## Reproduction

```bash
export JAVA_HOME="$PWD/build/tools/jdk-21.0.13.1+2"
export PYTHONPATH=src
python -m pytest -o addopts="" -q
python scripts/e2e.py --engine maven
python scripts/e2e.py --engine junit \
  --junit-jar build/tools/junit-platform-console-standalone-1.10.2.jar
python -m pip wheel . --no-deps --wheel-dir dist
```

Latest artifacts: `build/e2e-maven.log`, the Maven-mode pack in `build/snap/`, the preserved JUnit-mode pack in `build/snap.junit-backup/`, and the `0.2.2` wheel and sdist attached to the `v0.2.2` release.

## Recommended upgrades

**Release verdict:** the `0.2.2` release is technically credible: the build, test, provenance and signature claims are measured rather than asserted. Three local sweeps raised 24, 41 and 73 claims respectively; triage confirmed none, and verifying them found real defects that `0.2.1` and `0.2.2` fix. The audit result is a local-model run with manual triage, recorded with hashed source; `/cso` was not run, so no `/cso` result is claimed.

| Priority | Upgrade | Why it matters | Effort |
|---|---|---|---|
| ✅ | ~~Run the full workflow on a hosted Linux runner~~ — **done 10 Dec 2026** | Three Ubuntu jobs passed at `ca9bb91`: 328 passed, 5 skipped, Maven 10/10, JUnit 26/26, Tier B 12 cases / 26 fields, wheel and sdist smoke, browser E2E. | — |
| ✅ | ~~Run the full workflow at `0.2.1`~~ — **done 11 Dec 2026** | Three Ubuntu jobs at `c8aa202`: 330 passed, 5 skipped, Maven and JUnit green, Tier B 12/26, wheel and sdist smoke, provenance attestation created. | — |
| ✅ | ~~Run the full workflow at `0.2.2`~~ — **done 12 Dec 2026** | Three Ubuntu jobs at `3333be5`: 350 passed, 6 skipped, Maven and JUnit green, Tier B 12/26, wheel and sdist smoke, provenance attestation created. | — |
| ✅ | ~~Assess the release with a security audit~~ — **local run, 12 Dec 2026** | `/cso` needs an Anthropic credential; the audit now runs on the operator machine with `qwen3.5:9b` and is gated at tag time by `scripts/check_audit_record.py`. | — |
| P1 | ~~Add an estate corpus or the GnuCOBOL Tier B oracle~~ — **done (Recommendation 7)** | Five-program commercial corpus (12 cases / 26 fields), exact-count gates in `scripts/e2e.py`, and a `cobc` parity oracle wired into CI. | — |
| P1 | ~~Authenticate MCP and add audit/retention controls~~ — **done 8 Dec 2026** | MCP `streamable-http` requires `--token`/`XRAY_MCP_TOKEN`; API and MCP calls can write a JSONL audit trail; `xray audit prune` applies retention atomically; list caps and pagination are in place. | — |
| ✅ | ~~Add signed wheel or container provenance~~ — **done 11 Dec 2026** | CI attests the wheel and sdist with `actions/attest-build-provenance`; the attestation API returns the bundle for the wheel digest. A container image and PyPI publication are still absent. | — |
| P2 | Publish to PyPI | Users must install from the GitHub release today. Needs an account and a trusted-publisher setup. | S |
| P2 | ~~Add response caps and pagination to the API~~ — **done (SEC-10)** | List endpoints default to 500 rows, cap at 1000, report `X-Total-Count` and link the next page. | — |
| P2 | Split `MVP_PLAN.md` into spec/architecture vs historical roadmap | A 1,334-line mixed document is hard to review and easy to cite incorrectly. | S |

### Keep as-is

The deterministic no-LLM path, explicit `RoundingMode` on every receiver, hand-authored Tier A vectors, the hashed evidence pack and loopback-only binding are the product's differentiators. Do not trade them for broader COBOL coverage or UI features.

### Suggested release gates

- **v0.2.0-rc.1 (tag at `2230b53`):** release candidate only. Maven and JUnit gates green, browser E2E 18 assertions with 0 failures, hashed lock and SBOM, signed snapshots. No pilot claim.
- **v0.2.0-rc.2 / `0.2.0rc2` (8 Dec 2026):** the rc.1 candidate plus NOTICE packaging, a PEP 440 pre-release version, `xray --version`, MCP HTTP authentication, the JSONL audit trail with `xray audit prune`, capped and paged list endpoints, 324 passing tests and a rebuilt wheel and sdist. No hosted CI or CSO evidence at that date; the hosted run followed on 10 Dec 2026.
- **v0.2.0 (10 Dec 2026):** first public release. Same code as `v0.2.0-rc.2` plus the fixture portability fix; hosted CI green on Python 3.11–3.13 (328 passed, 5 skipped); wheel and sdist attached to the release. `/cso` still unassessed.
- **Local sweep (10 Dec 2026):** `deepseek-r1:8b` reviewed 32 windows over the 12 security-relevant files. 9 High and 15 Medium claims, 0 confirmed after triage; no code change, so `0.2.0` kept its artifacts.
- **Local sweep (11 Dec 2026):** `qwen3.5:9b` reviewed 47 windows over 16 files, including the COBOL parser and preprocessor. 3 Critical, 35 High and 3 Medium claims, 0 confirmed; one real copybook-symlink gap found during triage and fixed in `0.2.1`.
- **v0.2.1 (11 Dec 2026):** security-hardening patch. Copybook containment, atomic `graph.db`, CI build provenance, aligned docs. Hosted CI green on Python 3.11–3.13 (330 passed, 5 skipped); both artifacts attached and attested. `/cso` still unassessed.
- **v0.2.2 (12 Dec 2026):** correctness patch from the full-app review. Java-safe program names, arithmetic operand order, nested business rules, parser edge cases, transaction-log filtering, gate timeouts and write containment. Hosted CI green on Python 3.11–3.13 (350 passed, 6 skipped); both artifacts attached and attested. `/cso` still unassessed.
- **v0.2.2-pilot-ready (12 Dec 2026, tag at `370d598`):** the recorded local audit matches the tagged tree (`scripts/check_audit_record.py` passed on Linux) and no finding was confirmed. It rests on the local audit, not on a `/cso` result.
- **v0.3.0 (13 Dec 2026):** runnable Spring Boot output (`@SpringBootApplication`, `repackage`, `/health`), Spring type stubs in the javac and JUnit gates, a PEP 503 index on GitHub Pages so `pip install cobol-xray` needs no PyPI account, and the tag-time PyPI job held behind the `PYPI_PUBLISH` variable. Still absent: an estate corpus, scheduled audit retention, a container image (Docker is not installed on the build host), and PyPI publication.
- **Estate proof (partially delivered):** the commercial-loan corpus covers `CALL` across five programs; DB2 and file I/O paths are still required before any claim beyond the shipped fixtures.

## Recommendation 7 — estate proof (complete)

Verified 4 Dec 2026 with GnuCOBOL 3.3-dev (user-scope Windows install) and the offline Maven toolchain.

- **Second corpus.** `fixtures/corpus_commercial_loan/` ships five interacting programs (`CLMAIN` orchestrator, `CLRATE`, `CLAMORT`, `CLFEE`, `CLPOST`), two shared copybooks, `EVALUATE TRUE`, `PERFORM ... THRU`, four `CALL ... USING` sites, `COMP-3` decimals and level-88 flags, with 12 cases and 26 hand-computed field vectors.
- **Exact-count gates.** `scripts/e2e.py --engine maven` runs both estates from clean snapshots: CardDemo must pass 10/10 and the commercial corpus 26/26 with per-program vector counts. The commercial snapshot is reproducible at `d5214b2230653550aaa2b84b42a3920001a5d13d16d5642560f27434e609a1f1` (moved from `92ce37ef…` when the tool version was stamped into the manifest).
- **Tier B oracle.** `scripts/tier_b_oracle.py` generates a fixed-format driver per vector, compiles it with the corpus via `cobc`, runs it and requires the displayed value to equal both the hand reference and the Python interpreter; it then re-checks the Maven receipt. Result: `cases=12 fields=26 python=ok java=ok`.
- **Defect the compiler found.** The copybooks originally nested `USING` parameters at level 05, which GnuCOBOL rejects (`not level 01 or 77`); every parameter is now a standard level-01 item. The parser also stopped leaking wrapped `USING` headers into procedure bodies, and the pipeline now emits services for called programs that only have vectors.
- **CI.** The Ubuntu job installs `gnucobol` and runs Tier B after the Maven gate, while the pytest hook skips cleanly where `cobc` is absent. Hosted Linux (GnuCOBOL 3.2.0) reports `cases=12 fields=26`; locally the oracle runs on GnuCOBOL 3.3-dev for Windows.

## Pre-ship gate — closed 12 Dec 2026

Re-checked against `HEAD` after the 11–12 Dec review. Packaging, versioning, CLI, security and docs look like a release, and the hosted CI run is green. The local audit record is the security gate for a tag; it replaces the hosted `/cso` job.

| # | Blocker | Evidence | Action |
|---|---|---|---|
| ✅ | **Hosted CI — resolved 11 Dec 2026** | Three Ubuntu jobs at `3333be5` (Python 3.11, 3.12, 3.13) passed: 350 passed / 6 skipped, Maven and JUnit green, Tier B `cases=12 fields=26`, wheel and sdist install smoke, browser E2E, provenance attestation. | None. The tag-time `Local AI audit record` job runs `scripts/check_audit_record.py` and fails closed on a missing, untriaged or stale record. |
| ⚠️ | **Local security sweeps — 10 and 11 Dec 2026** | `deepseek-r1:8b` raised 9 High and 15 Medium claims; `qwen3.5:9b` raised 3 Critical, 35 High and 3 Medium, the full-app sweep raised 73 findings over 100 windows, and the 12 Dec audit raised 54 claims over 74 windows. Manual triage confirmed no model finding, but it found real defects: a symlink gap fixed in `0.2.1`, and the 0.2.2 correctness bugs. Records: `docs/SECURITY_AUDIT_2026-12-10.md`, `docs/SECURITY_AUDIT_2026-12-11.md`, `docs/SECURITY_AUDIT_2026-12-12.md`. | Screening by a local model, not `/cso`. The tag-time record check requires hashes for every audited file and no confirmed High/Critical finding. |
| ✅ | **License — resolved 5 Dec 2026** | `LICENSE` (Apache-2.0, 11,358 bytes) and `NOTICE` are in the tree; `pyproject.toml` sets `license = "Apache-2.0"` and `license-files = ["LICENSE", "NOTICE"]`. The wheel ships `dist-info/licenses/LICENSE` and `dist-info/licenses/NOTICE`, the sdist carries both at its root, and the metadata reports `License-Expression: Apache-2.0`, `Author: Robert Hoffmann` and `Version: 0.2.2`. | None. Keep `license-files` in sync if the license ever changes. |
| ✅ | **Version — released 12 Dec 2026** | `pyproject.toml`, `pipeline.VERSION`, `snapshot.VERSION` and the SBOM root all say `0.2.2`; a guard test keeps them equal. The installed wheel reports `xray 0.2.2`. | The `v0.2.2` tag is published. Bump all four copies and the changelog together for the next release. |
| ✅ | **Distribution — published 12 Dec 2026** | `dist/` holds `cobol_xray-0.2.2-py3-none-any.whl` and `cobol_xray-0.2.2.tar.gz`, built by CI from the release commit, smoke-installed, checked with `twine check`, attested with build provenance and attached to the `v0.2.2` release. | Rebuild and re-attest for the next version. |

### Recommended before shipping

- **Package URLs are now published.** `[project.urls]` points at `github.com/1this-dc/Legacy-code-modernization` (homepage, repository, issues, changelog); the wheel metadata carries them.
- **`xray --version` now reports the installed distribution** (with a `0.0.0+unknown` fallback for a bare source checkout), covered by `tests/cli/test_version.py`.
- **CI runs Python 3.11, 3.12 and 3.13.** All three matrix jobs passed at `3333be5`, so `requires-python = ">=3.11"` is measured rather than claimed.
- **The wheel and the sdist are both built and smoke-installed in CI**, and the build is attested.
- **`SECURITY.md`, `CHANGELOG.md` and `CONTRIBUTING.md` all exist.** The earlier note that the last two were absent is obsolete.
- **The network boundary is documented** in `SECURITY.md`. `xray generate` is offline by construction, and the only gateway constructor is the MCP `refactor_module` tool with `llm="local"`, whose endpoint must be loopback.
- **Tier B on Linux is proven.** CI runs GnuCOBOL 3.2.0 and reports `cases=12 fields=26`; the local oracle runs on GnuCOBOL 3.3-dev for Windows.
- **PyPI is still absent.** Installing from the GitHub release works, but `pip install cobol-xray` does not resolve yet.

**Ship checklist:** license and NOTICE shipped in the wheel and sdist (done) → version set to `0.2.2` with runtime constants and SBOM in sync (done) → distribution built by CI and smoke-installed (done) → `twine check` passed (done) → `verify` green on Linux at `3333be5` (done 12 Dec 2026) → build provenance attested (done) → `v0.2.2` tagged and published with both artifacts (done) → the local audit record covers the release tree (done 12 Dec 2026) and `/cso` remains not run. Everything else on this page is post-0.2.2 work.
