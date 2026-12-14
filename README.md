# COBOL X-Ray

COBOL X-Ray reads fixed-format IBM Enterprise COBOL batch source, builds a
program/copybook/dataset graph, runs the parsed programs against hand-authored
equivalence vectors, and emits a Spring Boot Java project whose generated JUnit
suites must execute green before an evidence pack is considered valid.

The pipeline is deterministic: no model calls are required, every generated
artifact is hashed, and the snapshot alone is enough to regenerate and re-test
the Java output after the original COBOL tree is gone.

**Release status: `1.0.0` (tag `v1.0.0`), the first stable release.** It adds
`xray demo`, a `Dockerfile`, a buyer guide and a container-ready install on top
of `0.3.0`, whose generated Maven project is a runnable Spring Boot service
with a `@SpringBootApplication` entry point and a `/health` endpoint that lists
the migrated service beans. The `0.2.2` correctness patch passed 350 tests with
6 skips on hosted CI at `3333be5` for Python 3.11, 3.12 and 3.13. Wheel and sdist ship with the release, and CI
attests their build provenance, so an artifact can be checked with `gh
attestation verify <file> --repo 1this-dc/Legacy-code-modernization`. The
security audit runs on the operator machine with the strongest local model
(`qwen3.5:9b` through Ollama); the project has no hosted audit credential. The
full run, its triage and the audited file hashes are in
[docs/SECURITY_AUDIT_2026-12-12.md](docs/SECURITY_AUDIT_2026-12-12.md), the
`0.3.0` delta is in
[docs/SECURITY_AUDIT_2026-12-13.md](docs/SECURITY_AUDIT_2026-12-13.md), the
`1.0.0` delta is in
[docs/SECURITY_AUDIT_2026-12-13_1.0.md](docs/SECURITY_AUDIT_2026-12-13_1.0.md),
and a release tag is gated by `scripts/check_audit_record.py`. The
`v0.2.2-pilot-ready` tag points at the audited commit `370d598`; it rests on
the local audit, not on a `/cso` result. The gstack `/cso` audit did not run, and no `/cso` result is
claimed. Earlier sweeps are in
[docs/SECURITY_AUDIT_2026-12-10.md](docs/SECURITY_AUDIT_2026-12-10.md) and
[docs/SECURITY_AUDIT_2026-12-11.md](docs/SECURITY_AUDIT_2026-12-11.md).
Report vulnerabilities through [SECURITY.md](SECURITY.md).

---

## Quickstart

### Prerequisites

- Python 3.11 or newer.
- JDK 21 (`javac` is used by the compile gate and by Maven).
- Optional: an offline Maven 3.9.9 installation plus a seeded local repository
  for the real Spring Boot gate. See
  [Build gates](#build-gates-engine-maven-vs-engine-junit).
- Optional: Playwright Chromium for the browser E2E.

### See it work

After the install below, one command runs the whole pipeline on a corpus that
ships inside the package: analyze, generate, emit, `javac`, and the test suite
when the offline Maven toolchain is present.

```bash
xray demo
```

Docker users can skip the install: `docker pull
ghcr.io/1this-dc/legacy-code-modernization:1.0.0` then `docker run --rm
ghcr.io/1this-dc/legacy-code-modernization:1.0.0`. `docker build -t cobol-xray .`
still works from a checkout. The buyer guide is
[docs/BUYER_GUIDE.md](docs/BUYER_GUIDE.md).

### Install

PyPI has no project for this package yet. The repository publishes its own
index on GitHub Pages, so pip installs it by name with no account:

```bash
python -m pip install \
  --index-url https://1this-dc.github.io/Legacy-code-modernization/simple/ \
  --extra-index-url https://pypi.org/simple/ cobol-xray
```

To use the short name for later installs, add the index to your pip settings
once, then install normally:

```bash
python -m pip config set global.extra-index-url https://1this-dc.github.io/Legacy-code-modernization/simple/
python -m pip install cobol-xray
```

The index serves every released version, `1.0.0` included, from the GitHub
releases. Each file link carries its SHA-256, so pip checks the download. The
`v1.0.0` release page has the same wheel and sdist for a manual download.

From a checkout instead:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install .
```

For a hash-verified install from the shipped lock instead:

```bash
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps .
```

### Analyze, generate, verify, serve

```bash
export JAVA_HOME=/path/to/jdk-21      # Windows: set JAVA_HOME=C:\path\to\jdk-21

xray analyze fixtures/carddemo --out build/snap
xray harness emit --snapshot build/snap --out build/java
xray generate --snapshot build/snap --out build/java
xray harness verify --snapshot build/snap --java build/java --tests build/java --engine auto
xray serve --snapshot build/snap --java build/java --port 8000
```

Open `http://127.0.0.1:8000/`. `analyze` prints the canonical snapshot digest;
`harness verify` exits non-zero on a compile error, a single test failure or
error, zero executed tests, or a parity program with no suite.

The generated project is a runnable Spring Boot service. It answers `/health`
with the migrated service beans:

```bash
cd build/java
mvn package
java -jar target/modernized-0.2.0.jar --server.port=8080
curl http://127.0.0.1:8080/health
```

### CLI

| Command | Purpose |
|---|---|
| `xray demo [--out <dir>]` | Analyze, generate, compile and test the bundled corpus. |
| `xray analyze <path> --out <dir>` | Parse a COBOL tree into `snapshot.json`, `graph.db`, `evidence.json`, `SHA256`. |
| `xray harness emit --snapshot <dir> --out <dir>` | Write the generated `*EquivalenceTest` suites. |
| `xray generate --snapshot <dir> --out <dir>` | Emit the runnable Spring Boot Maven project and service classes. |
| `xray harness verify --snapshot <dir> --java <dir> --tests <dir> --engine {auto,maven,junit}` | Compile and execute both suites, then refresh `java.compile` and `java.junit` in the evidence pack. |
| `xray serve --snapshot <dir> [--java <dir>] [--port 8000] [--token <token>]` | Serve the dashboard and JSON API on loopback. |
| `xray export --snapshot <dir> --out <archive>.zip` | Write a portable snapshot archive. |
| `xray audit prune --log <file> --keep-days <days>` | Apply retention to the JSONL audit trail (`--dry-run` reports without rewriting). |
| `xray --version` | Print the installed package version. |

`--signing-key` is accepted by `analyze`, `generate`, `harness verify` and
`serve`; `XRAY_SIGNING_KEY` sets it for every command. `serve` also accepts
`--token` / `XRAY_API_TOKEN` to require a bearer token on `/api/*`, and
`--audit-log` / `XRAY_AUDIT_LOG` to append one JSON line per API request.

The dashboard API pages its list endpoints at 500 rows by default
(`limit` up to 1000, `offset`), reports the full count in `X-Total-Count` and
links the next page in `Link` when rows remain, so an estate-sized snapshot
cannot produce an unbounded response.

`xray-mcp --transport streamable-http` is loopback-only and **requires** a
bearer token (`--token` / `XRAY_MCP_TOKEN`); without one it refuses to start.
The guard is applied when `build_server` builds the HTTP app, so an embedded
host cannot serve the tools unauthenticated either. The default stdio transport
needs no token, because the client already spawns the process with the
operator's own privileges. See
[docs/MCP_SERVER.md](docs/MCP_SERVER.md).

### Full end-to-end check

`scripts/e2e.py` is the single command that proves the whole pipeline:

```bash
export JAVA_HOME=/path/to/jdk-21
PYTHONPATH=src python scripts/e2e.py --engine maven
PYTHONPATH=src python scripts/e2e.py --engine junit \
  --junit-jar build/tools/junit-platform-console-standalone-1.10.2.jar
```

It analyzes twice to prove the digest is reproducible, checks the evidence
digest and the embedded-source assertions, regenerates, compiles the services,
executes both equivalence suites, and asserts exactly 10 executed vectors
(8 for `CBACT04C`, 2 for `CBTRN02C`) with zero failures, errors or skips.
`--engine auto` (the default) uses Maven when the offline toolchain is present
and falls back to the pinned JUnit launcher.

---

## Air-Gapped / Offline Verification Rules

Nothing in the runtime downloads anything. The JUnit launcher, Maven, and the
JDK are supplied by the operator and are never fetched by `xray` itself.

### 1. Locked, hashed Python dependencies

`requirements.lock` is generated with hashes for every resolved wheel and
contains 765 `--hash=sha256:` entries across the universal dependency set.

```bash
python -m pip install --require-hashes -r requirements.lock
```

On a connected staging host, build a transferable wheelhouse, including the
project wheel:

```bash
python -m pip download --require-hashes -r requirements.lock -d wheelhouse
python -m pip download --no-deps --dest wheelhouse \
  --index-url https://1this-dc.github.io/Legacy-code-modernization/simple/ \
  cobol-xray==1.0.0
```

Copy `wheelhouse/` to the air-gapped host, then install without any index
access:

```bash
python -m pip install --no-index --find-links wheelhouse \
  --require-hashes -r requirements.lock
python -m pip install --no-index --no-deps \
  wheelhouse/cobol_xray-1.0.0-py3-none-any.whl
xray --version
```

Quick integrity check (`requirements.lock`, no network):

```bash
python -c "import pathlib; t=pathlib.Path('requirements.lock').read_text(encoding='utf-8'); n=t.count('--hash=sha256:'); assert n>=765, n; print('lock ok:', n, 'hashes')"
```

### 2. SBOM

`sbom.json` is CycloneDX 1.6 with 45 components, each carrying at least one
hashed external reference. The CI gate asserts the same invariants:

```bash
python -c "import json; d=json.load(open('sbom.json')); assert d['specVersion']=='1.6'; assert len(d['components'])>=40; missing=[c['name'] for c in d['components'] if not any(r.get('hashes') for r in c.get('externalReferences',[]))]; assert not missing, missing; print('sbom ok:', len(d['components']), 'components')"
```

### 3. Detached snapshot and evidence signatures

Signatures are sidecar files (`snapshot.json.sig`, `evidence.json.sig`) that
cover the exact bytes of their target, so pretty-printing or reordering a field
invalidates them. Keys live in a local JSON keyfile, never in the snapshot.

HMAC-SHA256 keyfile (operator-managed shared secret, at least 32 bytes):

```bash
python - <<'PY'
import base64, json, secrets
key = base64.b64encode(secrets.token_bytes(32)).decode("ascii")
json.dump({"algorithm": "hmac-sha256", "key": f"base64:{key}"},
          open("signing-key.json", "w"), indent=2)
PY
```

Ed25519 keyfile (a buyer can verify with a public-key-only keyfile):

```bash
python - <<'PY'
import base64, json
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
key = Ed25519PrivateKey.generate()
raw = key.private_bytes(serialization.Encoding.Raw,
                        serialization.PrivateFormat.Raw,
                        serialization.NoEncryption())
json.dump({"algorithm": "ed25519",
           "private_key": "base64:" + base64.b64encode(raw).decode("ascii")},
          open("signing-key.json", "w"), indent=2)
PY
```

Sign during analysis, then hand the snapshot and `.sig` files to the reviewer:

```bash
xray analyze fixtures/carddemo --out build/snap --signing-key signing-key.json
xray serve --snapshot build/snap --java build/java --signing-key signing-key.json
```

Any read command verifies the sidecars when a key is configured; a missing,
malformed or mismatched signature fails closed (`serve` returns 403 for
evidence). A signature file whose resolved path escapes the snapshot directory
is rejected. If a snapshot is signed and no key is configured, verification
refuses rather than silently skipping.

### Build gates: `--engine maven` vs `--engine junit`

| Engine | What it proves | Requirements | Network |
|---|---|---|---|
| `junit` | The generated services compile with `javac` and both suites execute on the pinned JUnit console launcher. `@Service` is satisfied by the bundled annotation stub. | `junit-platform-console-standalone-1.10.2.jar` via `--junit-jar`, `XRAY_JUNIT_JAR`, or `build/tools/`. | None |
| `maven` | The emitted project resolves the real Spring Boot and JUnit dependency graph, compiles `src/main` and `src/test`, and Surefire executes both suites from a pre-seeded repository. | Maven 3.9.9 plus a seeded local repository; discovered via `XRAY_MAVEN` / `MAVEN_HOME` / `build/tools/apache-maven-*`, and `XRAY_MAVEN_REPO` / `build/tools/m2`. | None: every invocation passes `-o` and an explicit `-Dmaven.repo.local`. |
| `auto` | Maven when launcher and repository are both present, otherwise JUnit. | — | — |

Pinned artifacts:

- JUnit console launcher 1.10.2
  `https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/1.10.2/junit-platform-console-standalone-1.10.2.jar`
  SHA-256 `a1de557821293ce903c213c694165fff532cf92081bac4238b9e05b35f04f43f`
- Apache Maven 3.9.9
  `https://archive.apache.org/dist/maven/maven-3/3.9.9/binaries/apache-maven-3.9.9-bin.tar.gz`
  SHA-512 `a555254d6b53d267965a3404ecb14e53c3827c09c3b94b5678835887ab404556bfaf78dcfe03ba76fa2508649dca8531c74bca4d5846513522404d48e8c4ac8b`

To seed the offline Maven repository on a connected host, run the generated
project once without `-o` against the target cache:

```bash
mvn -B -ntp -Dmaven.repo.local="$PWD/build/tools/m2" -f build/java/pom.xml test
```

After that, `--engine maven` runs fully offline. A missing artifact fails the
gate loudly instead of being downloaded mid-run.

---

## Current Scope & Known Boundaries

### Supported

- Fixed-format IBM Enterprise COBOL V6 batch source: `IDENTIFICATION`,
  `ENVIRONMENT`, `DATA` and `PROCEDURE` divisions; level numbers `01`–`88`;
  `PIC` with `9 A X S V P`; `USAGE DISPLAY`, `COMP`, `COMP-3`, `COMP-1`,
  `COMP-2`; `OCCURS`, `REDEFINES`, `88` condition names.
- Statements: `MOVE`, `MOVE CORRESPONDING`, `COMPUTE ... [ROUNDED] [ON SIZE
  ERROR]`, `ADD`/`SUBTRACT`/`MULTIPLY`/`DIVIDE` with `GIVING` and `ROUNDED`,
  `IF`/`ELSE`, `EVALUATE`, `PERFORM [THRU]` with `TIMES` and `UNTIL`, `GO TO`,
  `CALL`, `OPEN`/`CLOSE`/`READ`/`WRITE`/`REWRITE`, `ACCEPT`/`DISPLAY`,
  `INITIALIZE`, `STRING`/`UNSTRING`, `INSPECT`, `STOP RUN`, `EXIT`.
- `COPY ... REPLACING` copybook expansion, per-program unsupported-construct
  reporting, program/copybook/dataset/DB2-table graph, dead-paragraph findings
  and cited business rules.
- Deterministic Decimal semantics with an explicit `RoundingMode` on every
  generated money receiver.
- Snapshot portability: source text is embedded and the host root is replaced
  with `<ROOT>`, so the dashboard and regeneration work from the archive alone.

### Bounded or out of scope

- **CICS is out of scope.** `EXEC CICS` blocks are captured and reported as
  unsupported constructs; they are never silently skipped.
- **DB2 / `EXEC SQL` is inventoried, not executed.** SQL blocks are recognized
  and surfaced in coverage and the graph, but there is no SQL runtime, no
  DCLGEN, and no database connection.
- **JCL, VSAM/QSAM and GDG are inventory-level.** They contribute program and
  dataset edges to the graph; the interpreter does not execute job control or
  real dataset I/O.
- **`GO TO` and `CALL` are bounded.** Fixture-style intra-program flow and the
  in-corpus subprogram call are exercised; `ALTER`, arbitrary computed `GO TO`,
  and external/dynamic `CALL` targets are not.
- **File I/O is modeled, not backed by real files.** Record reads and writes
  follow the fixture semantics; production file systems and record layouts are
  not emulated.
- **The generated service is a shell around the migrated logic.** It boots and
  answers `/health`, but it has no controllers for business operations and no
  database, JMS or file runtime wiring; callers use the generated service
  classes directly.
- **The corpus is small.** The shipped fixture is three CardDemo programs; a
  second in-repo loans corpus exercises `CALL`. Neither is estate-scale
  evidence. The Tier B oracle has run locally on GnuCOBOL 3.3-dev for Windows
  and in hosted CI on GnuCOBOL 3.2.0 (`cases=12 fields=26`).
- **Authentication is opt-in for the dashboard, mandatory for MCP HTTP.**
  Bearer auth covers `/api/*` when `--token` is set; the MCP HTTP transport
  refuses to start without `--token`. List endpoints are capped at 500 rows per
  page (`limit` up to 1000, `offset`). An audit trail exists (`--audit-log`),
  but retention is an explicit `xray audit prune` rather than a scheduled job.
- **Host-limited test skips.** Eleven tests need symlink privileges that the
  current Windows policy denies; they are skipped, not passed. The browser
  suites require Playwright Chromium.
- **Hosted CI is green; the audit is local.** Three Ubuntu jobs (Python
  3.11, 3.12 and 3.13) passed at `3333be5`: 350 tests passed, 6 skipped, plus the
  Maven gate, the JUnit gate, Tier B, the installed-wheel smoke and the browser
  suite. The security audit runs on the operator machine with `qwen3.5:9b`; a
  tag checks `docs/security/local-audit.json` with
  `scripts/check_audit_record.py`. No `/cso` result is claimed.

---

## Verification

```bash
export JAVA_HOME=/path/to/jdk-21
export PYTHONPATH=src

python -m pytest -o addopts="" -q                     # full suite
python scripts/e2e.py --engine maven                  # real offline Spring Boot gate
python scripts/e2e.py --engine junit \
  --junit-jar build/tools/junit-platform-console-standalone-1.10.2.jar

xray serve --snapshot build/snap --java build/java --port 8017 &
XRAY_BROWSER=chromium XRAY_BASE_URL=http://127.0.0.1:8017 python scripts/e2e_browser.py
```

Last recorded local run (13 Dec 2026, release `1.0.0`): **357 passed, 11
skipped** on the Python suite with JDK 21 and GnuCOBOL 3.3-dev, **10/10**
CardDemo and **26/26** commercial-loan vectors in both the Maven and JUnit
engines, Tier B **12 cases / 26 fields**, and a green browser suite. The
`v1.0.0` workflows completed successfully at `2350079`. The 11 local skips are
symlink-privilege tests that this Windows policy denies; the hosted jobs skip
six host-specific cases. None is a product failure.

---

## Buy, pilot and support

- [docs/COMMERCIAL.md](docs/COMMERCIAL.md): what is free, what is paid, and the
  price rules.
- [docs/PILOT_OFFER.md](docs/PILOT_OFFER.md): the fixed-fee, 90-day Codebase
  X-Ray Assessment.
- [SUPPORT.md](SUPPORT.md): support plans, severity levels and response targets.
- [docs/BUYING_REVIEW_PACK.md](docs/BUYING_REVIEW_PACK.md): the evidence a
  security or procurement reviewer asks for.
- [docs/TRIAL_IN_A_DAY.md](docs/TRIAL_IN_A_DAY.md): run the product on a
  read-only slice of a real tree in one day.
- [docs/pitch/DEMO_5MIN.md](docs/pitch/DEMO_5MIN.md): the five-minute demo
  recording script.
- [site/index.html](site/index.html): the landing page, with pricing, evidence,
  fit and limits.
- [docs/legal/](docs/legal/): draft pilot agreement, enterprise subscription
  agreement, order form, and mutual NDA. Starting points for a lawyer, not legal
  advice.

## License

Apache License, Version 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
Copyright 2026 Robert Hoffmann.

Third-party components keep their own copyright notices and licenses; `sbom.json`
lists the resolved components and their hashes.

Vulnerability disclosure: see [SECURITY.md](SECURITY.md).
