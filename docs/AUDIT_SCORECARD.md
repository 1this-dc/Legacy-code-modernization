# COBOL X-Ray — Post-Remediation Audit Scorecard

**Verification date:** 10 Dec 2026

**Release:** `0.2.0`, tag `v0.2.0`, published 10 Dec 2026

**Scope:** parser, graph, interpreter, Java emitter, offline Maven and JUnit execution gates, packaging, snapshot signing, spec fidelity, release engineering

**Result:** PASS — 324 passed and 9 host-limited skips locally, 328 passed and 5 skipped on hosted Linux; Maven and JUnit gates 10/10 (CardDemo) and 26/26 (commercial loan); GnuCOBOL Tier B 26/26; browser E2E 18 assertions, 0 failures; `0.2.0` published with both artifacts

> Supersedes the interim short audit. The older short report's **133 passed / 1 failed / 1 skipped** result and its grades describe the **Before** state.

## Verification evidence

| Gate | What ran | Result |
|---|---|---|
| Full Python suite | `PYTHONPATH=src python -m pytest -o addopts="" -q` with JDK 21 and GnuCOBOL 3.3 on PATH | **324 passed, 9 skipped, 0 failed** (103.80 s) |
| Maven discovery tests | `tests/codegen/test_maven_gate.py` | **6 passed**, including PATH-less `build/tools` resolution, the explicit override and both corpus gates |
| Offline Maven Spring Boot gate | `scripts/e2e.py --engine maven` → `mvn -o -B -ntp test` | **BUILD SUCCESS**, Surefire **10/10** (CardDemo) and **26/26** (commercial loan), 0 failures/errors/skips |
| JUnit execution | `scripts/e2e.py --engine junit` → console launcher 1.10.2 | **10/10** (CardDemo) and **26/26** (commercial loan), 0 failures/errors |
| Tier B GnuCOBOL oracle | `scripts/tier_b_oracle.py` → `cobc -x -std=default -fstatic-call` per vector | **12 cases / 26 fields**, cobc = hand reference = Python, Maven receipt re-checked |
| Wheel and sdist | `python -m build --outdir dist` | `cobol_xray-0.2.0-py3-none-any.whl` (372,384 B) and `cobol_xray-0.2.0.tar.gz` (362,421 B), each carrying `LICENSE` and `NOTICE`; both install into clean venvs, report `xray 0.2.0`, pass `twine check` and are attached to the `v0.2.0` release |
| Installed CLI | `analyze` → `harness emit` → `generate` → `harness verify` → `serve` | 3 programs, 3 services, 2 suites, gate green |
| Browser E2E | 18 Playwright assertions against the served dashboard | **17 checks pass + 1 informational note**, 0 failures, no console errors |
| Browser bearer auth | `tests/e2e/test_browser_auth.py` | **401 → token prompt → 200**, session-only token storage |
| Snapshot signatures | HMAC-SHA256 and Ed25519 sidecars | sign, verify and tamper-reject covered |
| Lock and SBOM | CI integrity script | **765** hashed lock entries; **45** SBOM components, all hashed |
| Determinism | Maven and JUnit runs over the same analysis | CardDemo `08e7eb38…` and commercial `d5214b22…` identical across both engines |
| Snapshot portability | Embedded source and scrubbed host root | dashboard source and regeneration work without the COBOL tree |

The 9 skips are all symlink-privilege tests (`tests/security/test_sec08_paths.py` ×8, `tests/mcp/test_malformed.py` ×1) that this Windows policy denies; none is a product failure. No test is skipped for Maven: the offline toolchain is present, so both real-Maven integration tests execute.

## Audit Scorecard

| Dimension | Before | After | Basis for the After grade |
|---|---:|---:|---|
| **Parser** | C− | **B+** | Hand-written fixed-format parser handles `IF`/`EVALUATE` bodies, `PERFORM ... THRU`, `GO TO`, comparisons and mainline structure. Still a deliberately scoped subset, not a general COBOL grammar. |
| **Graph** | C− | **B+** | `graph.db` is written from the same parsed IR, with programs, nodes, edges, paragraph edges, dead findings and rules. One fixture corpus is not an estate-scale test. |
| **Interpreter** | D | **B** | Control flow, paragraph fall-through, `PERFORM THRU`, `GO TO` and Decimal truncation/`ROUNDED` semantics are exercised by the suite and parity vectors. `CALL` and full DB2/file runtime behavior remain bounded. |
| **Java Emitter** | D | **B+** | The emitted project now resolves real Spring Boot and JUnit dependencies and both suites execute green under Surefire (`mvn -o test`, 10/10). It is still not a bootable application, and `CALL`, file I/O and DB2 targets remain bounded. |
| **Packaging** | D | **A−** | Wheel contains package data, both console scripts and runtime dependencies; a fresh venv can analyze, generate, emit, verify and serve. The lock is hashed and an SBOM ships. The minus is no signed wheel or container provenance. |
| **Spec Fidelity** | D | **B+** | Evidence pack, canonical hash, `no-store`, signed snapshots and evidence, `/api/evidence`, `/api/dead`, `/api/rules`, a dashboard that reads JUnit from signed evidence, and a browser-tested 401 → token → 200 flow. MCP authentication and audit events remain open. |
| **Repo Hygiene** | F | **B** | Committed baseline, a root README, ignore rules and a full CI workflow that runs green on hosted Linux for Python 3.11–3.13. `v0.2.0` is published with both artifacts. The CSO audit is skipped while no credential exists, so it is unassessed, and there is no PyPI project and no signed artifact. |

**Overall:** `0.2.0` is a finished, shipped release. Parity is exercised twice — by the Python interpreter and by a real offline Maven build of both generated suites — and the snapshot replays without the COBOL tree. The one gap is an independent `/cso` assessment: the job needs an Anthropic credential that the repository does not have, so CI skips it and no result is claimed. That gap does not block the `0.2.0` release; it does block a `v0.2.0-pilot-ready` tag, by policy.

## What changed in this pass

- **The Spring build is real and offline.** `--engine maven` resolves the actual dependency graph from a seeded repository, compiles `src/main` and `src/test`, and lets Surefire execute both suites with `-o`; the run reports `BUILD SUCCESS` and 10/10 vectors.
- **Maven discovery is deterministic.** `build/tools/apache-maven-*` and `build/tools/m2` win over PATH and `~/.m2`, and a regression test exercises that layout without PATH or `MAVEN_HOME`.
- **CI runs the whole pipeline.** Pinned Maven and JUnit, a seeded offline repository, the full pytest suite, the JUnit gate, the Maven gate, the wheel install and the browser E2E are all steps in `.github/workflows/ci.yml`.
- **Supply chain is pinned.** `requirements.lock` carries 765 hashes and `sbom.json` has 45 hashed components; CI verifies both before running anything.
- **Snapshots and evidence are signed.** HMAC-SHA256 and Ed25519 detached sidecars are verified on read and fail closed; the dashboard serves source from the embedded snapshot, not from the build host.
- **The gate counts vectors.** Both engines must execute exactly 8 + 2 vectors, and a suite that drops cases now fails instead of staying green.
- **Browser auth is exercised.** A dedicated Playwright test (`tests/e2e/test_browser_auth.py`) drives the real 401 → token prompt → 200 lifecycle and asserts session-only token storage; the dashboard E2E adds 18 assertions with zero failures.
- **Release mechanics exist.** README, quickstart, offline rules, the relative-path evidence fix and the annotated `v0.2.0-rc.1` tag are in the repository.

## Remaining limitations

1. ~~**The workflow has never run on a hosted runner.**~~ Resolved 10 Dec 2026: three Ubuntu jobs (Python 3.11, 3.12 and 3.13) passed at `ca9bb91` with 328 passed and 5 skipped, and the `v0.2.0-rc.2` pre-release carries both artifacts.
2. **CSO is not assessed.** The job runs in CI when `ANTHROPIC_API_KEY` exists and is skipped when it does not; no `/cso` result is claimed. Before a `-pilot-ready` tag, add the secret and triage the real report.
3. **The Java output is not a bootable Spring Boot application.** It compiles and tests against real dependencies, but it emits service classes and a Maven project, not `@SpringBootApplication`, controllers or runtime wiring.
4. **The Maven repository must be seeded online once.** The gate itself never downloads, but an air-gapped host needs a pre-populated `build/tools/m2` (or `XRAY_MAVEN_REPO`).
5. **Two fixture corpora, not an estate.** CardDemo plus the five-program commercial-loan corpus exercise `CALL`, `COMP-3` and level-88 flags, and the Tier B oracle runs wherever `cobc` is installed; DB2, file I/O and JCL stay inventory-level, so there is still no estate-scale evidence.
6. **`GO TO`, `CALL`, file I/O and DB2 are bounded.** CICS is out of scope and reported; `EXEC SQL` is inventoried but not executed; JCL/VSAM/QSAM/GDG are inventory-level only.
7. **Security controls exist; operating them is still the operator's job.** The code-level gaps are closed: MCP `streamable-http` refuses to start without a bearer token and rejects unauthenticated requests, API and MCP calls can append a structured JSONL trail (token fingerprint only, never source or credential), `xray audit prune` applies retention atomically, and list endpoints cap at 1000 rows with `Link` pagination. What remains is policy: dashboard bearer auth is opt-in, the trail is written only when `--audit-log` is configured, and nothing schedules pruning.
8. **Nine tests are host-limited.** Windows symlink policy denies the privilege those tests need, so they skip rather than pass.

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

Latest artifacts: `build/e2e-maven.log`, the Maven-mode pack in `build/snap/`, the preserved JUnit-mode pack in `build/snap.junit-backup/`, and the `0.2.0` wheel and sdist in `dist/`.

## Recommended upgrades

**Release verdict:** the `0.2.0` release is technically credible: the build, test and signature claims are measured rather than asserted. A local DeepSeek sweep of the security surface on 10 Dec 2026 raised 9 High and 15 Medium claims; all 24 were triaged to false positives, and the record is `docs/SECURITY_AUDIT_2026-12-10.md`. Independent `/cso` assessment is still outstanding: the job is skipped without the repository secret, so no audit result is claimed. That is the only open item, and it is optional for `0.2.0`.

| Priority | Upgrade | Why it matters | Effort |
|---|---|---|---|
| ✅ | ~~Run the full workflow on a hosted Linux runner~~ — **done 10 Dec 2026** | Three Ubuntu jobs passed at `ca9bb91`: 328 passed, 5 skipped, Maven 10/10, JUnit 26/26, Tier B 12 cases / 26 fields, wheel and sdist smoke, browser E2E. | — |
| P1 | Assess `/cso` against the release commit | Optional for `0.2.0`; an unassessed security review blocks any pilot tag, by policy. | M |
| P1 | ~~Add an estate corpus or the GnuCOBOL Tier B oracle~~ — **done (Recommendation 7)** | Five-program commercial corpus (12 cases / 26 fields), exact-count gates in `scripts/e2e.py`, and a `cobc` parity oracle wired into CI. | — |
| P1 | ~~Authenticate MCP and add audit/retention controls~~ — **done 8 Dec 2026** | MCP `streamable-http` now requires `--token`/`XRAY_MCP_TOKEN` and fails closed without it; API and MCP calls can write a JSONL audit trail; `xray audit prune` applies retention atomically; SEC-10 list caps and pagination are in place. | — |
| P2 | Add signed wheel or container provenance | The wheel is reproducible but not signed and has no OCI artifact. | M |
| P2 | Add response caps and pagination to the API | SEC-10; matters more as estates grow. | S–M |
| P2 | Split `MVP_PLAN.md` into spec/architecture vs historical roadmap | A 1,334-line mixed document is hard to review and easy to cite incorrectly. | S |

### Keep as-is

The deterministic no-LLM path, explicit `RoundingMode` on every receiver, hand-authored Tier A vectors, the hashed evidence pack and loopback-only binding are the product's differentiators. Do not trade them for broader COBOL coverage or UI features.

### Suggested release gates

- **v0.2.0-rc.1 (tag at `2230b53`):** release candidate only. Maven and JUnit gates green, browser E2E 18 assertions with 0 failures, hashed lock and SBOM, signed snapshots. No pilot claim.
- **v0.2.0-rc.2 / `0.2.0rc2` (8 Dec 2026):** the rc.1 candidate plus NOTICE packaging, a PEP 440 pre-release version, `xray --version`, MCP HTTP authentication, the JSONL audit trail with `xray audit prune`, capped and paged list endpoints, 324 passing tests and a rebuilt wheel and sdist. No hosted CI or CSO evidence at that date; the hosted run followed on 10 Dec 2026.
- **v0.2.0 (10 Dec 2026):** first public release. Same code as `v0.2.0-rc.2` plus the fixture portability fix; hosted CI green on Python 3.11–3.13 (328 passed, 5 skipped); wheel and sdist attached to the release. `/cso` still unassessed.
- **Local sweep (10 Dec 2026):** `deepseek-r1:8b` reviewed 32 windows over the 12 security-relevant files. 9 High and 15 Medium claims, 0 confirmed after triage; no code change, so `0.2.0` keeps its artifacts.
- **v0.2.0-pilot-ready is blocked.** The hosted CI condition is met. Recreate the tag only after a `/cso` audit against the release commit completes with findings triaged. The earlier `-pilot-ready` tag was deleted for exactly this reason; do not recreate it early.
- **v0.3.0 (production-candidate):** estate corpus, scheduled audit retention, signed artifacts and container provenance, and bootable Spring Boot output.
- **Estate proof (partially delivered):** the commercial-loan corpus covers `CALL` across five programs; DB2 and file I/O paths are still required before any claim beyond the shipped fixtures.

## Recommendation 7 — estate proof (complete)

Verified 4 Dec 2026 with GnuCOBOL 3.3-dev (user-scope Windows install) and the offline Maven toolchain.

- **Second corpus.** `fixtures/corpus_commercial_loan/` ships five interacting programs (`CLMAIN` orchestrator, `CLRATE`, `CLAMORT`, `CLFEE`, `CLPOST`), two shared copybooks, `EVALUATE TRUE`, `PERFORM ... THRU`, four `CALL ... USING` sites, `COMP-3` decimals and level-88 flags, with 12 cases and 26 hand-computed field vectors.
- **Exact-count gates.** `scripts/e2e.py --engine maven` runs both estates from clean snapshots: CardDemo must pass 10/10 and the commercial corpus 26/26 with per-program vector counts. The commercial snapshot is reproducible at `d5214b2230653550aaa2b84b42a3920001a5d13d16d5642560f27434e609a1f1` (moved from `92ce37ef…` when the tool version was stamped into the manifest).
- **Tier B oracle.** `scripts/tier_b_oracle.py` generates a fixed-format driver per vector, compiles it with the corpus via `cobc`, runs it and requires the displayed value to equal both the hand reference and the Python interpreter; it then re-checks the Maven receipt. Result: `cases=12 fields=26 python=ok java=ok`.
- **Defect the compiler found.** The copybooks originally nested `USING` parameters at level 05, which GnuCOBOL rejects (`not level 01 or 77`); every parameter is now a standard level-01 item. The parser also stopped leaking wrapped `USING` headers into procedure bodies, and the pipeline now emits services for called programs that only have vectors.
- **CI.** The Ubuntu job installs `gnucobol` and runs Tier B after the Maven gate, while the pytest hook skips cleanly where `cobc` is absent. The hosted run is the first Linux execution (GnuCOBOL 3.2.0, `cases=12 fields=26`); locally the oracle ran on GnuCOBOL 3.3-dev for Windows.

## Pre-ship gate — closed 10 Dec 2026

Re-checked against `HEAD` after the 8 Dec security pass and closed with the 10 Dec release. Packaging, versioning, CLI, security and docs look like a release, and the hosted CI run is green. The CSO audit is the one open item; it is optional for `0.2.0` and required before a pilot tag.

| # | Blocker | Evidence | Action |
|---|---|---|---|
| ✅ | **Hosted CI — resolved 10 Dec 2026** | Three Ubuntu jobs at `ca9bb91` (Python 3.11, 3.12, 3.13) passed: 328 passed / 5 skipped, Maven 10/10, JUnit 26/26, Tier B `cases=12 fields=26` on GnuCOBOL 3.2.0, wheel and sdist install smoke, browser E2E. The `v0.2.0` release carries both artifacts. | None. The `CSO static security audit` job is skipped while `ANTHROPIC_API_KEY` is absent; it runs and fails closed when the secret exists. |
| ⚠️ | **Local security sweep — 10 Dec 2026** | `deepseek-r1:8b` reviewed 32 windows over 12 security files and raised 9 High and 15 Medium claims. Manual triage confirmed none: each High cites a guard the cited function already has. Record: `docs/SECURITY_AUDIT_2026-12-10.md`. | Screening only. `/cso` remains unassessed until `ANTHROPIC_API_KEY` exists; the CI job is skipped, not passed, until then. |
| ✅ | **License — resolved 5 Dec 2026** | `LICENSE` (Apache-2.0, 11,358 bytes) and `NOTICE` are in the tree; `pyproject.toml` sets `license = "Apache-2.0"` and `license-files = ["LICENSE", "NOTICE"]`. The wheel ships `dist-info/licenses/LICENSE` and `dist-info/licenses/NOTICE`, the sdist carries both at its root, and the metadata reports `License-Expression: Apache-2.0`, `Author: Robert Hoffmann` and `Version: 0.2.0`. | None. Keep `license-files` in sync if the license ever changes. |
| ✅ | **Version — released 10 Dec 2026** | `pyproject.toml`, `pipeline.VERSION`, `snapshot.VERSION` and the SBOM root all say `0.2.0`; a guard test keeps them equal. The installed wheel reports `xray 0.2.0`. | The `v0.2.0` tag is published. Bump all four copies and the changelog together for the next release. |
| ✅ | **Distribution — published 10 Dec 2026** | `dist/` holds `cobol_xray-0.2.0-py3-none-any.whl` and `cobol_xray-0.2.0.tar.gz`, built from `92814e2` with `python -m build`, checked with `twine check`, installed into clean venvs and attached to the `v0.2.0` release. | Rebuild and re-hash for the next version. |

### Recommended before shipping

- **Package URLs are now published.** `[project.urls]` points at `github.com/1this-dc/Legacy-code-modernization` (homepage, repository, issues, changelog); rebuild the wheel so the metadata carries them.
- **`xray --version` now reports the installed distribution** (with a `0.0.0+unknown` fallback for a bare source checkout), covered by `tests/cli/test_version.py`.
- **CI runs Python 3.11, 3.12 and 3.13.** All three matrix jobs passed at `ca9bb91`, so `requires-python = ">=3.11"` is measured rather than claimed.
- **The wheel and the sdist are both built and smoke-installed in CI**, so the sdist is no longer untested.
- **`SECURITY.md` is linked from the README** (disclosure contact, supported versions, the loopback-only network boundary and data handling). `CHANGELOG` and `CONTRIBUTING` are still absent.
- **The network boundary is now documented** in `SECURITY.md`, and writing it turned up a dead switch: the CLI passed `gateway=None` unconditionally, so `--no-llm` did nothing. The flag is gone; `xray generate` is offline by construction, and the only gateway constructor is the MCP `refactor_module` tool with `llm="local"`, whose endpoint must be loopback.
- **Tier B on Linux remains unproven.** A local WSL2 attempt on 4 Dec found `Microsoft-Windows-Subsystem-Linux`, `VirtualMachinePlatform`, `HypervisorPlatform` and `Hyper-V` all disabled (`InstallState = 2`); enabling them needs elevation plus a restart, and the elevation request was declined, so no system change was made. CI is the fastest route to Linux evidence.

**Ship checklist:** license and NOTICE shipped in the wheel and sdist (done) → version set to `0.2.0` with runtime constants and SBOM in sync (done) → distribution rebuilt from `92814e2`, checked with `twine check` and smoke-installed (done) → remote added (done) → `verify` green on Linux (done 10 Dec 2026) → `v0.2.0-rc.2` tagged at `ca9bb91` and published with both artifacts (done) → `0.2.0` published as the latest release on 10 Dec 2026 (done) → CSO job skips without a credential and runs with one (done 10 Dec 2026; still unassessed). Everything else on this page is post-0.2.0 work.
