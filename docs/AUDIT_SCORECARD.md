# COBOL X-Ray — Post-Remediation Audit Scorecard

**Verification date:** 14 December 2026 (release record: 13 December 2026)

**Release:** `1.0.0`, tag `v1.0.0`, published 13 December 2026

**Scope:** parser, graph, interpreter, Java emitter, offline Maven and JUnit
execution gates, packaging, snapshot signing, spec fidelity, release engineering

**Result:** PASS — 357 passed and 11 host-limited skips locally at `1.0.0`;
`xray demo` runs analyze, generate, emit, `javac` and the suite from the
published wheel; Maven 10/10 (CardDemo) and 26/26 (commercial loan); JUnit
10/10 and 26/26; GnuCOBOL Tier B 12 cases / 26 fields; browser E2E green;
`1.0.0` publishes both artifacts and the package index serves `0.2.0` through
`1.0.0`; the container image is pushed with three tags.

> This file describes the `1.0.0` release. The `0.3.0` and `0.2.x` detail is in
> [CHANGELOG.md](../CHANGELOG.md), the dated reports under `docs/`, and git
> history. The package index and the `v1.0.0` release are the distribution
> record.

## Verification evidence

| Gate | What ran | Result |
|---|---|---|
| Full Python suite (local) | `PYTHONPATH=src python -m pytest -o addopts="" -q` with JDK 21 and GnuCOBOL 3.3 on PATH, at `1.0.0` | **357 passed, 11 skipped, 0 failed** (161.31 s) |
| Documentation tests (post-release) | `tests/site` for the sales pack | **8 passed** (the layout check needs Chromium); no product code changed, so the wheel and image stay current |
| Full Python suite (hosted) | The `v1.0.0` workflows at `2350079` | **completed successfully**: `ci`, `release`, `package-index`. The last recorded per-version counts are `0.2.2` at `3333be5`: 350 passed and 6 skipped on Python 3.11, 3.12 and 3.13. |
| `xray demo`, published wheel | Clean venv outside the checkout, installed from the index with only a JDK present | parity **3/3**, 4 Java files, `javac` ok, suite skipped with a clear reason, exit 0 |
| Local AI security audit | `scripts/local_security_audit.py` with `qwen3.5:9b`: 25 files / 74 windows on 12 Dec, 3 files / 13 windows on 13 Dec, plus three re-reviews of `demo.py` | **69 claims, 0 confirmed** (12 Critical, 46 High, 11 Medium); record and hashes in `docs/security/local-audit.json`; a tag runs `scripts/check_audit_record.py` |
| Maven discovery tests | `tests/codegen/test_maven_gate.py` | **6 passed**, including PATH-less `build/tools` resolution, the explicit override, and both corpus gates |
| Offline Maven Spring Boot gate | `scripts/e2e.py --engine maven` → `mvn -o -B -ntp test` | **BUILD SUCCESS**, Surefire **10/10** (CardDemo) and **26/26** (commercial loan), 0 failures/errors/skips |
| JUnit execution | `scripts/e2e.py --engine junit` → console launcher 1.10.2 | **10/10** (CardDemo) and **26/26** (commercial loan), 0 failures/errors |
| Tier B GnuCOBOL oracle | `scripts/tier_b_oracle.py` → `cobc -x -std=default -fstatic-call` per vector | **12 cases / 26 fields**, cobc = hand reference = Python, Maven receipt re-checked |
| Wheel and sdist | The tag workflow builds both and attaches them to the release | `cobol_xray-1.0.0-py3-none-any.whl` (380,874 B) and `cobol_xray-1.0.0.tar.gz` (370,983 B); the wheel installs into a clean venv from the index and reports `xray 1.0.0` |
| Package index | `package-index` workflow → GitHub Pages | `https://1this-dc.github.io/Legacy-code-modernization/simple/cobol-xray/` lists `0.2.0` through `1.0.0`; each link carries its SHA-256 |
| Container image | The `image` job at tag `v1.0.0` (run `49126503084`) | **built, run once, and pushed** to `ghcr.io/1this-dc/legacy-code-modernization` with tags `1.0.0`, `1.0` and `latest`; OCI index digest `sha256:01cd2bc0054712ba01766734b49c2ac632560cf7506cd4fe0796b624e33a9558`; an anonymous manifest read returns **HTTP 200** for all three tags. Built on Ubuntu; this host has no Docker, so the local pull is unverified. |
| Build provenance | `actions/attest-build-provenance` on the Python 3.12 job | **created**; the GitHub attestation API returns the bundle for the wheel digest |
| Installed CLI | `analyze` → `harness emit` → `generate` → `harness verify` → `serve` | 3 programs, 3 services, 2 suites, gate green |
| Browser E2E | 18 Playwright assertions against the served dashboard (last recorded sweep) | **17 checks pass + 1 informational note**, 0 failures, no console errors |
| Browser bearer auth | `tests/e2e/test_browser_auth.py` | **401 → token prompt → 200**, session-only token storage |
| Snapshot signatures | HMAC-SHA256 and Ed25519 sidecars | sign, verify, and tamper-reject covered |
| Lock and SBOM | CI integrity script | **765** hashed lock entries; **45** SBOM components, all hashed |
| Determinism | Maven and JUnit runs over the same analysis | CardDemo `08e7eb38…` and commercial `d5214b22…` identical across both engines |
| Snapshot portability | Embedded source and scrubbed host root | dashboard source and regeneration work without the COBOL tree |
| Runnable app (`0.3.0`) | Installed wheel: `mvn -o package`, `java -jar` on port 8091 | jar **20,065,524 B**; Tomcat started; `/health` returned the three migrated service beans |

The 11 local skips are symlink-privilege tests (`tests/security/test_sec08_paths.py`
×10, `tests/mcp/test_malformed.py` ×1) that this Windows policy denies; the
hosted jobs skip six host-specific cases. None is a product failure. No test is
skipped for Maven: the offline toolchain is present, so both real-Maven
integration tests execute.

The eight documentation tests were added after the `1.0.0` release to guard the
sales pack and the public site. They check the page, the build, the links, the
prices, the Pages wiring, and the phone and desktop layout. The layout check needs
Chromium and skips without it. No product module, version, wheel, or image
changed.

## Audit scorecard

| Dimension | Before | After | Basis for the After grade |
|---|---:|---:|---|
| **Parser** | C− | **B+** | Hand-written fixed-format parser handles `IF`/`EVALUATE` bodies, `PERFORM ... THRU`, `GO TO`, comparisons, and mainline structure. Copybook reads obey the same containment policy as every other reader. Still a deliberately scoped subset, not a general COBOL grammar. |
| **Graph** | C− | **B+** | `graph.db` is written from the same parsed IR, with programs, nodes, edges, paragraph edges, dead findings, and rules, and is replaced atomically. One fixture corpus is not an estate-scale test. |
| **Interpreter** | D | **B** | Control flow, paragraph fall-through, `PERFORM THRU`, `GO TO`, and Decimal truncation/`ROUNDED` semantics are exercised by the suite and parity vectors. `CALL` and full DB2/file runtime behavior remain bounded. |
| **Java Emitter** | D | **A−** | The emitted project resolves real Spring Boot and JUnit dependencies, both suites execute green under Surefire, and since `0.3.0` it is a runnable service: `mvn package` writes an executable jar, `java -jar` starts Tomcat, and `/health` lists the migrated beans. It has no controllers for business operations and no DB, JMS, or file runtime wiring. |
| **Packaging** | D | **A−** | The wheel contains package data including the demo corpus, both console scripts, and runtime dependencies; a fresh venv can analyze, generate, emit, verify, demo, and serve. The lock is hashed, an SBOM ships, CI attests provenance, a PEP 503 index serves the package without PyPI, and a tag builds and publishes the image. The minus is that no PyPI project exists. |
| **Spec Fidelity** | D | **B+** | Evidence pack, canonical hash, `no-store`, signed snapshots and evidence, `/api/evidence`, `/api/dead`, `/api/rules`, a dashboard that reads JUnit from signed evidence, and a browser-tested 401 → token → 200 flow. MCP authentication and the JSONL audit trail exist; operating them is opt-in. |
| **Repo Hygiene** | F | **B** | Committed baseline, a root README, a buyer guide, a commercial pack, ignore rules, and a full CI workflow that runs green on hosted Linux for Python 3.11–3.13. `v1.0.0` is published with both artifacts, served by the index, and has a public image. The security audit is a recorded local-model run with hashed source, and there is no PyPI project. |

**Overall:** `1.0.0` is a finished, shipped release. A buyer installs it by name
from the project's own index — no PyPI account — and runs `xray demo`, which
analyzes, generates, compiles, and tests a corpus that ships in the wheel. The
generated Maven project is a runnable Spring Boot service with
`@SpringBootApplication`, a repackaged jar, and a `/health` endpoint that lists
the migrated beans. Parity is exercised twice — by the Python interpreter and by
a real offline Maven build of both generated suites — and the snapshot replays
without the COBOL tree. A tag builds the image, runs it once, and publishes it to
GitHub Container Registry. The security audit runs on the operator machine with
the strongest local model (`qwen3.5:9b`) and is recorded with a hash for every
audited file; the gstack `/cso` harness needs a hosted Anthropic credential that
this project does not use, so no `/cso` result is claimed. A release tag checks
the record with `scripts/check_audit_record.py`.

## What changed in 1.0.0

- **`xray demo`.** A corpus ships inside the wheel. The command analyzes it,
  generates the Java, emits the JUnit suite, compiles with `javac`, and runs the
  suite when an offline Maven repository or a JUnit console jar is present. It
  prints each step, stops at the first failure, and reports a missing test
  toolchain as a skip, not an error.
- **Container image.** The `Dockerfile` builds a Python 3.12 image with Temurin
  JDK 21, runs as a non-root user, and uses `xray demo` as its default command.
  The `image` job builds it on every tag, runs it once, and pushes three tags.
- **Buyer guide.** `docs/BUYER_GUIDE.md` lists what 1.0 ships, the three ways to
  try it, the commands, how the tool proves its work, what it does not do, and
  the licence and support terms.
- **Stable interfaces.** The package metadata says
  `Development Status :: 5 - Production/Stable`. The command line, the snapshot
  schema, and the generated project layout are frozen for the 1.x line.
- **Post-release sales pack.** A commercial model, a pilot offer, a support
  policy, a buying review pack, a trial kit, a demo script, a case-study
  template, draft legal terms, and a public landing page. No product code
  changed, so the `1.0.0` artifacts stay current.

## Remaining limitations

1. **The audit is a local model, not `/cso`.** The audit runs on the operator
   machine with `qwen3.5:9b`; `docs/security/local-audit.json` records the model,
   the triage, and a SHA-256 for every audited file. A tag fails when the record
   is missing, untriaged, or stale. No `/cso` result is claimed.
2. **The generated service is a shell around the migrated logic.** It has an
   entry point and `/health`, but no business controllers and no database, JMS,
   or file runtime wiring.
3. **The Maven repository must be seeded online once.** The gate never
   downloads, but an air-gapped host needs a pre-populated `build/tools/m2` or
   `XRAY_MAVEN_REPO`.
4. **Two fixture corpora, not an estate.** CardDemo plus the five-program
   commercial-loan corpus exercise `CALL`, `COMP-3`, and level-88 flags. DB2,
   file I/O, and JCL stay inventory-level.
5. **`GO TO`, `CALL`, file I/O, and DB2 are bounded.** CICS is out of scope and
   reported; `EXEC SQL` is inventoried but not executed; JCL/VSAM/QSAM/GDG are
   inventory-level only.
6. **Security controls exist; operating them is the operator's job.** API bearer
   auth is opt-in, the audit trail is written only when configured, and nothing
   schedules pruning.
7. **Eleven tests are host-limited.** Windows symlink policy denies the
   privilege those tests need, so they skip rather than pass; CI runs them.
8. **The image was not pulled locally.** Docker is not installed on this host;
   the build, run, and push happened on the Ubuntu runner, and the registry
   manifest answers HTTP 200.

## Reproduction

```bash
export JAVA_HOME="$PWD/build/tools/jdk-21.0.13.1+2"
export PYTHONPATH=src
python -m pytest -o addopts="" -q
python scripts/e2e.py --engine maven
python scripts/e2e.py --engine junit \
  --junit-jar build/tools/junit-platform-console-standalone-1.10.2.jar
python -m pip wheel . --no-deps --wheel-dir dist
python scripts/build_sales_site.py --dist dist --site site --out _site
```

Latest artifacts: `build/e2e-maven.log`, the Maven-mode pack in `build/snap/`,
the preserved JUnit-mode pack in `build/snap.junit-backup/`, the `1.0.0` wheel
and sdist on the `v1.0.0` release, and the image digest above.

## Security and buying evidence

- [SECURITY.md](../SECURITY.md) — disclosure route, network boundary, and data
  handling.
- [BUYING_REVIEW_PACK.md](BUYING_REVIEW_PACK.md) — the reviewer's index.
- [SECURITY_AUDIT_2026-12-13_1.0.md](SECURITY_AUDIT_2026-12-13_1.0.md) — the
  1.0.0 audit delta.
- `docs/security/local-audit.json` — the machine-readable record and file hashes.
- `sbom.json` and `requirements.lock` — the supply chain.
