# Contributing to COBOL X-Ray

COBOL X-Ray parses fixed-format IBM Enterprise COBOL, replays it through a
deterministic interpreter and emits a Spring Boot Java project whose generated
JUnit suites must execute green before an evidence pack counts. Changes are
welcome, but the project is at **0.2.0** and its
guarantees are the product, so a patch that broadens COBOL coverage by weakening
one of them will be declined.

Hosted CI runs the full suite on Python 3.11–3.13. Run the checks below locally
and paste the commands and counts into your change description.

## What must stay true

- **Determinism.** The same input bytes produce the same snapshot digest, the
  same ruleset digest and byte-identical Java. Two runs are compared by the
  gates, not by inspection.
- **Offline by construction.** Nothing in the package downloads anything at
  runtime, and `xray generate` never constructs a gateway. The only socket in
  the tree is the optional loopback LLM gateway, which refuses a non-loopback
  base URL.
- **Money is `BigDecimal` only.** Generated Java must not contain `float` or
  `double`, must not use banker's rounding, must set an explicit
  `RoundingMode` on every money receiver, and must carry a `MathContext` on
  every division. `tests/codegen/test_java_contract.py` encodes these rules.
- **Unsupported is reported, never dropped.** CICS is refused with
  `CICS_OUT_OF_SCOPE` by the writers and listed by analysis; `EXEC SQL`, JCL,
  VSAM/QSAM and GDG are inventoried rather than executed.
- **Measured numbers must match the last recorded run.** If a change moves a
  count in `README.md` or `docs/AUDIT_SCORECARD.md`, update both and say which
  command produced the number.

## Setup

Requires Python 3.11–3.13 and JDK 21. Python 3.11 is the floor in
`pyproject.toml` (`requires-python = ">=3.11"`), and `javac` from JDK 21 is used
by the compile gate and by Maven.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

The `dev` extra adds `pytest`, `httpx`, `mcp` and `playwright` to the pinned
runtime dependencies.

For a hash-verified install that matches CI instead:

```bash
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps -e .
```

`requirements.lock` covers the dev extra as well as the runtime set, and carries
the `win32` markers for the Windows-only packages.

Point the gates at a JDK:

```bash
export JAVA_HOME=/path/to/jdk-21      # Windows: set JAVA_HOME=C:\path\to\jdk-21
```

Optional, only for the checks that need them:

- **GnuCOBOL 3.3+** on `PATH` (`cobc --version`) for the Tier B oracle. The
  pytest hook skips cleanly when `cobc` is absent.
- **Playwright Chromium** (`python -m playwright install chromium`, plus
  `--with-deps` on a fresh Linux host) for the browser E2E.
- **Maven 3.9.9** plus a seeded local repository for `--engine maven`. Without
  them, `--engine auto` falls back to the pinned JUnit launcher.

## Run the suite

```bash
export PYTHONPATH=src
python -m pytest -o addopts="" -q
```

`-o addopts=""` clears the `-q` configured in `pyproject.toml`, so the invocation
you report is the invocation that ran. Use this exact form when quoting a count.

Last recorded local run (10 Dec 2026, Windows, JDK 21 and GnuCOBOL 3.3-dev):
**324 passed, 11 skipped, 0 failed**. All eleven skips are symlink-privilege
tests (`tests/security/test_sec08_paths.py` ×10 and
`tests/mcp/test_malformed.py` ×1) that Windows policy denies; they are skipped,
not passed. The hosted Linux run on 11 Dec 2026 at `c8aa202` measured **330
passed and 5 skipped**; the six extra passes are the symlink-containment tests
that Windows policy denies.

One area at a time:

```bash
python -m pytest tests/codegen -q
python -m pytest tests/mcp -q
```

## Run the gates

The build gates prove more than a green unit test. Run the ones your change
touches:

```bash
export JAVA_HOME=/path/to/jdk-21
export PYTHONPATH=src

# Real offline Spring Boot gate: resolves the dependency graph from a seeded
# repository, compiles src/main and src/test, runs Surefire.
python scripts/e2e.py --engine maven

# Pinned JUnit console launcher instead of Maven.
python scripts/e2e.py --engine junit \
  --junit-jar build/tools/junit-platform-console-standalone-1.10.2.jar

# Compiler parity: cobc, the Python interpreter and the emitted Java must agree.
python scripts/tier_b_oracle.py \
  --corpus fixtures/corpus_commercial_loan --snapshot build/snap-commercial
```

The browser E2E needs a served snapshot:

```bash
xray serve --snapshot build/snap --java build/java --port 8017 &
XRAY_BROWSER=chromium XRAY_BASE_URL=http://127.0.0.1:8017 \
  python scripts/e2e_browser.py
```

`scripts/e2e.py` asserts exact vector counts — CardDemo 10/10 and the
commercial loan 26/26 — so a suite that silently drops cases fails.

## Offline rules

Nothing in the runtime downloads anything. The JDK, Maven and the JUnit launcher
are supplied by the operator and are never fetched by `xray` itself. Every Maven
invocation passes `-o` and an explicit `-Dmaven.repo.local`, so a missing
artifact fails the gate loudly instead of downloading mid-run. If your change
needs a new dependency, pin it in `pyproject.toml`, regenerate
`requirements.lock` with hashes, and add it to `sbom.json`.

A flag must not imply behaviour it does not have: the removed `--no-llm` switch
did nothing at all, so it is gone. Do not reintroduce a no-op opt-out.

## Commit messages

One line, lowercase type prefix, imperative summary, then a body that explains
why the change was needed. Types in use come straight from the log:

```
feat: prove a five-program COBOL estate against real GnuCOBOL
fix: remove the unused --no-llm flag
chore: license the project under Apache-2.0
docs: add SECURITY.md and the pre-ship gate
ci: add pinned CSO security audit job
test: skip binaries and oversized files in the credential scan
```

Keep a commit to one concern. A change that moves a published number should say
in the body which command produced the new number.

## Reporting a security issue

Do not open a public issue for a suspected vulnerability, and do not attach
customer COBOL to a report — a reduced synthetic reproducer is enough. Follow
[SECURITY.md](SECURITY.md) for the contact and the disclosure timeline.

## License

The project is Apache-2.0; see [LICENSE](LICENSE) and [NOTICE](NOTICE).
Third-party components keep their own notices, and `sbom.json` lists the
resolved components with hashes.
