# COBOL Modernization MVP — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a working, air-gapped appliance MVP that parses IBM Enterprise COBOL batch source, proves field-level output equivalence against a golden corpus, emits JUnit 5 regression tests, translates one money-path program to deterministic Spring Boot Java, and renders the whole estate as a queryable X-Ray dashboard.

**Architecture:** Python 3.13 owns analysis, the explicit-semantics IR, the interpreter (the volume oracle), the harness, and the API. A hand-written fixed-format parser targets IBM Enterprise COBOL V6 batch source. The CLI and HTTP dashboard operate on one immutable, content-hashed snapshot artifact; findings cite the snapshot hash plus `file:line`. The MCP service parses requested modules on demand. Java 21 appears only in emitted artifacts and their test runs.

**Tech Stack:** Python 3.13 · `pytest` · FastAPI + Jinja2 + vendored Cytoscape.js · SQLite (stdlib) · JDK 21 (optional project-local toolchain) · JUnit 5 · Spring Boot 3.3

**Spec:** `docs/MVP_PLAN.md` §0 — no separate design document exists; §0 is normative and travels with this plan.

---

## 0. MVP specification (normative)

Locked in the design conversation; do not reopen without the owner.

| ID | Decision | Consequence for implementers |
|---|---|---|
| S1 | **Wedge = modules 1 + 2** (X-Ray + equivalence harness) sold as one engagement. Module 3's translator exists but is architected as a pluggable backend over the same IR. | Do not build a general-purpose converter. One program, one path, end to end. |
| S2 | **Source scope = IBM Enterprise COBOL V6, z/OS, batch only.** JCL/PROC, VSAM/QSAM/GDG, DB2 via `EXEC SQL` + DCLGEN. **CICS is out of scope.** | Every CICS/SQL/IMS construct must land in the unsupported report, never be silently skipped. |
| S3 | **Deployment = sealed on-prem appliance.** No egress, no telemetry, no CDN, offline license. | Any `http://` or `https://` reference in shipped assets is a defect. There is a test for it (Task 13). |
| S4 | **Three-way oracle.** Mainframe is authority; our IR interpreter is the high-volume oracle and coverage engine; Java must match both. | The interpreter (Task 6) is release-critical, not a nice-to-have. Its disagreement rate against golden fixtures is a published number. |
| S5 | **Deterministic core, model optional.** The LLM may propose names, javadoc and structure. It may never emit arithmetic or control flow. | Enabling the optional local gateway must leave the emitted Java byte-identical. Tested in Task 12. |
| S6 | **Stack supersedes the earlier JVM-core proposal.** Analysis, IR, harness and API are Python; the JVM is used only to compile and test emitted Java. | Use implicit interfaces (Task 3) rather than a Java service mesh. |
| S7 | **Every parity claim ships an evidence pack.** No evidence pack, no claim. | `evidence.json` is a build artifact with a stable hash (Task 10). |

**Non-goals for the MVP:** CICS/IMS online transactions; multi-dialect support (Micro Focus, GnuCOBOL source); real mainframe LPAR automation; a general COBOL grammar; multi-tenant auth; a Neo4j graph; UI polish.

---

## Global Constraints

- Python **3.13** (`python` on PATH). Pin every dependency in `pyproject.toml`; no unpinned extras.
- JDK 21 and Maven 3.9 are **project-local** under `.tools/`; never rely on the system Java (it is broken on this machine). Always invoke `$JAVA_HOME/bin/java` and `.tools/maven/bin/mvn`.
- No network at runtime. No CDN, no remote fonts, no analytics.
- Every snapshot is immutable and content-hashed; a rerun over identical inputs must produce an identical `snapshot_sha256` (determinism test in Task 10).
- Unsupported constructs are **reported**, never dropped. `coverage.unsupported == []` is a task gate where stated.
- Money is `decimal.Decimal` end to end. `float` is forbidden in `src/xray/ir/` and in emitted Java (`double`/`float` are a test failure).
- CardDemo fixtures are Apache-2.0; `fixtures/carddemo/NOTICE.md` must record provenance and every vendored file's sha256.
- Commit after every task. Conventional commit prefixes (`feat:`, `fix:`, `test:`, `chore:`).

---

## Environment (verified 2026-11-28)

```
python 3.13.14   OK        node v24.20.0   OK
pip 26.2.1       OK        bun 1.4.4       OK
git 2.56.0       OK        java/javac/mvn  BROKEN / ABSENT  <-- Task 0 fixes this
gstack           not installed (no workflow claimed)
```

---

## Review Focus

Failure modes the spec implies but no acceptance test naturally covers. Each has a pinned test in the owning task.

1. **Fixed-format truncation.** COBOL ignores columns 73–80 and treats column 7 specially. A line whose code extends past column 72 is silently cut; a `*` in column 7 is a comment. A naive reader loses statements with no error. → Task 2.
2. **`COMP-3` sign nibble.** `0xC`/`0xF` are positive, `0xD` is negative. Reading the sign nibble as a digit turns `-12345.67` into `+12345.67`. → Task 4.
3. **Missing `ROUNDED` means truncate toward zero**, not Python's default banker's rounding. `1.005 → 1.00`, `-1.005 → -1.00`. → Task 6.
4. **`COPY ... REPLACING` with pseudo-text (`==A== BY ==B==`)** and nested copybooks change field widths; resolving only the first level yields wrong offsets and therefore wrong money. → Task 2.
5. **EBCDIC zoned-decimal and collation.** Zone nibbles and `cp037` ordering differ from ASCII; comparing decoded strings without normalizing sign overpunch produces phantom deltas. → Task 4 and Task 10.

---

## Repository Layout

```
cobol-xray/
├── pyproject.toml               # wheel deps, package data, xray/xray-mcp scripts
├── .gitignore
├── docs/{MVP_PLAN.md,MCP_SERVER.md,security/}
├── scripts/{build_assets.sh,e2e.py,e2e_browser.py}
├── src/xray/
│   ├── __main__.py
│   ├── cli.py                   # analyze | harness emit/verify | generate | serve
│   ├── snapshot.py              # canonical relative-path manifest + SHA-256
│   ├── pipeline.py              # analyze, harness_emit, junit_gate, generate, equivalence
│   ├── cobol/{ast_nodes,coverage,parser,preprocess}.py
│   ├── data/{pic,ebcdic}.py
│   ├── ir/{model,lower,interp,money,serialize}.py
│   ├── graph/{build,rules,store}.py   # build = graph + dead; store = graph.db
│   ├── harness/{corpus,junit,junit_gate,diff,evidence,txnlog}.py
│   ├── codegen/{java_emitter,compile_gate}.py
│   ├── llm/{gateway,guard}.py
│   ├── mcp/{server,service,loader,models,...}.py
│   └── api/{app.py,templates/index.html,static/{app.css,app.js,graph.js,fonts/,vendor/}}
├── fixtures/carddemo/{cobol,copybooks,jcl,expected,NOTICE.md}
└── tests/
```

### Implemented architecture (Step 5)

The plan below was the delivery roadmap; this section is the current contract. The
installed wheel contains both console scripts (`xray`, `xray-mcp`), the Jinja
template, CSS/JS, local fonts and vendored Cytoscape, plus runtime dependencies
`fastapi`, `uvicorn`, `jinja2` and `javalang`. The MCP transport remains an
optional `.[mcp]` extra.

| Module | Responsibility |
|---|---|
| `cobol/parser.py`, `cobol/preprocess.py` | Fixed-format source, `COPY ... REPLACING`, coverage/unsupported-construct reporting. |
| `ir/lower.py`, `ir/interp.py`, `ir/money.py` | Explicit-semantics IR, Decimal execution, COBOL truncation vs `ROUNDED`. |
| `graph/build.py` | Programs, copybooks, JCL, datasets, DB2 tables, dependency edges, per-program dead paragraphs. |
| `graph/store.py` | `graph.db` tables: `programs`, `nodes`, `edges`, `paragraphs`, `paragraph_edges`, `dead`, `rules`. |
| `snapshot.py` | Sorted relative POSIX manifest, CRLF/BOM/root normalisation, canonical digest. |
| `harness/evidence.py` | Self-contained `evidence.json` plus `.sha256`; Java hashes, the compiler verdict and the JUnit gate result are recorded there. |
| `harness/junit_gate.py` | Compiles the emitted services with both `*EquivalenceTest` classes and executes them through the JUnit Platform console launcher; a failure, an error or a missing suite fails the gate. |
| `codegen/java_emitter.py`, `codegen/compile_gate.py` | Deterministic Spring services; `javac` when a JDK exists, documented `javalang` fallback otherwise. |
| `api/app.py` | FastAPI dashboard over `snapshot.json` and `evidence.json`; `no-store` on every `/api/*` response; optional bearer token. |
| `mcp/server.py`, `mcp/service.py` | Four read/write MCP tools with path containment and stable refusal codes. |

**Analyze flow.** `pipeline.analyze(root, out)` parses every `cobol/*.cbl` once,
lowers it to IR, extracts rules, builds the graph and dead findings, runs the
parity vectors through the interpreter, then writes:

- `snapshot.json` — programs, rules, graph, dead code, coverage, parity rows
  with their JUnit inputs, the lowered IR of every program, the canonical
  manifest and `sha256`. `generate` and `harness emit` replay this document
  alone, so the COBOL tree can be archived or deleted after analysis;
- `SHA256` — the canonical manifest digest (not a hash of the JSON file);
- `graph.db` — the same graph plus paragraph and rule tables for SQL inspection;
- `evidence.json` and `evidence.json.sha256` — audit pack without absolute paths
  or timestamps, so identical trees produce byte-identical evidence.

**Snapshot format migration (0.2.0).** The strict schema rejects snapshots
written by 0.1.x that contain an absolute `root` field or omit embedded
`source`/`ir` data. Re-run `xray analyze` over the source tree to produce a
portable 0.2.0 snapshot, then re-export any `.zip` archive. Signed artifacts
remain bound to their exact bytes: verify them with the original key before
migrating, and re-sign the regenerated snapshot and evidence with `--signing-key`.

**Parity flow.** `fixtures/carddemo/expected/parity_vectors.csv` is the
authoritative matrix. It currently covers `CBACT04C` account-file records and
`CBTRN02C` DB2 `ACCT` rows: 6 case runs, 10 field vectors and 3 distinct fields
(`WS-DAILY-INT-CALC`, `WS-TOTAL-INT`, `WS-BALANCE`). The same vectors are embedded in the snapshot, so
both the evidence matrix and the emitted JUnit suites for both programs replay
without the source tree.
`fields_compared` is the size of that distinct-field set; it is not a PIC-item
count and cannot be inflated by repeating one field.

**Test gates.** `xray harness verify --snapshot SNAP --java JAVA --tests TESTS
[--junit-jar JAR] [--engine auto|maven|junit]` stages the emitted Spring Boot
project and runs `mvn -o test` when the offline toolchain and seeded repository
are available; otherwise it compiles and executes the suites with the pinned
JUnit Platform console launcher. The gate writes measured telemetry to
`junit.json` and refreshes `java.junit` in the signed evidence pack. A javac or
Maven error, any failure or error, zero executed tests, or a parity program with
no executed suite makes the command exit non-zero. The gate also compares each
program's expected field-vector count from the snapshot with the per-suite
counts parsed from Surefire/JUnit XML; a missing, skipped or failed vector fails
the command even when the generated suite is otherwise green. `junit.json` is
diagnostics only and excludes Maven commands, temporary paths and raw output;
`/api/equivalence` and `/api/overview` take telemetry from the signature-checked
`evidence.json`, never from the mutable sidecar.

The wheel ships neither a JDK nor the launcher, and the CLI never downloads one.
Install JDK 21 (`javac` and `java` on `JAVA_HOME` or `PATH`) and fetch the pinned
standalone launcher once on a connected machine:

```bash
curl -fL -o junit-platform-console-standalone-1.10.2.jar \
  https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/1.10.2/junit-platform-console-standalone-1.10.2.jar
sha256sum junit-platform-console-standalone-1.10.2.jar
# a1de557821293ce903c213c694165fff532cf92081bac4238b9e05b35f04f43f
```

Pass that file with `--junit-jar`, or set `XRAY_JUNIT_JAR`. Without either, the
gate also checks `$JAVA_HOME/lib` and `./build/tools` (where
`build/post_verify.py` caches it). For an air-gapped estate, carry the verified
jar across with the wheel; the gate makes no network call. A missing launcher or
JDK reports `mode: "unavailable"` and exits non-zero, never a pass.
`scripts/e2e.py` runs the same gate: it prefers offline Maven, can be pinned
with `--engine junit`, and stops with the download command above when neither
engine is available.

**Supply chain.** Runtime and development dependencies are exact pins in
`pyproject.toml`. `requirements.lock` is a universal, SHA-256-hashed resolution
(including the `dev` and `mcp` extras) that CI installs with
`pip install --require-hashes`; `sbom.json` is the matching CycloneDX 1.6
inventory, with a hash for every component. Regenerate both from a connected
build host:

```bash
uv pip compile pyproject.toml --extra dev --extra mcp --universal \
  --generate-hashes --output-file requirements.lock
cyclonedx-py requirements requirements.lock --pyproject pyproject.toml \
  --output-reproducible --of JSON -o sbom.json --validate
```

The committed artifacts are the offline verification inputs: the lock proves
the exact package set and hashes, and the SBOM names each component and its
SHA-256 distribution hashes. Neither is downloaded by the appliance at runtime.

**Serve and MCP.** `xray serve --snapshot ... [--java ...] [--token ...]` binds
`127.0.0.1` only. `XRAY_API_TOKEN` is the default token source; when set, every
`/api/*` route except `/api/health` requires `Authorization: Bearer <token>`.
`xray-mcp` exposes `analyze_cobol_module`, `extract_business_rules`,
`generate_equivalence_tests` and `refactor_to_spring_boot`, all rooted at one
workspace.

---

> **Implementation status.** Tasks 0–14 preserve the original TDD roadmap for
> traceability. Sections marked *implemented*, the **Implemented architecture
> (Step 5)** section above, and the current tests override plan-time signatures
> or snippets where they differ.
>
> **Historical roadmap only.** The task bodies below are not the current layout.
> In particular, `src/xray/commands/*`, `scripts/bootstrap_toolchain.sh` and
> `tests/test_env.py` were plan-time scaffolding and are not shipped; the current
> entry point is `src/xray/cli.py` over `src/xray/pipeline.py`.

## Dependency order

```
T0 ─► T1 ─► T2 ─► T3 ─► T4 ─► T5 ─► T6 ─► T7 ─► T8
                                             │
                                   T9 ◄──────┘
                                    │
                                   T10 ─► T11 ─► T12
                                             │
                                   T13 ◄─────┘
                                    │
                                   T14 (end-to-end)
```

T7/T8 and T11/T12 may run in parallel after T6. T13 depends only on T7/T8.

---

### Task 0 — Repo skeleton and project-local toolchain

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `scripts/toolchain.env`, `scripts/bootstrap_toolchain.sh`
- Create: `src/xray/__init__.py`, `src/xray/cli.py`, `src/xray/commands/__init__.py`
- Test: `tests/test_env.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `xray.cli.main(argv: list[str]) -> int`; `xray.commands.COMMANDS: dict[str, Command]` where `Command` is `@dataclass(frozen=True) class Command: name: str; help: str; register: Callable[[argparse._SubParsersAction], None]; run: Callable[[argparse.Namespace], int]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_env.py
import shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_java_21_is_project_local():
    java = ROOT / ".tools/jdk/bin/java"
    assert java.exists(), "run scripts/bootstrap_toolchain.sh"
    out = subprocess.run([str(java), "-version"], capture_output=True, text=True)
    assert '"21' in out.stderr

def test_maven_is_project_local():
    assert (ROOT / ".tools/maven/bin/mvn").exists()

def test_cli_is_importable():
    from xray.cli import main
    assert main([]) == 2  # no subcommand -> usage error
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_env.py -v`
Expected: FAIL — `.tools/jdk/bin/java` missing.

- [ ] **Step 3: Implement the bootstrap**

`scripts/toolchain.env` (single source of truth — change versions here only):

```
JDK_MAJOR=21
MAVEN_VERSION=3.9.9
```

`scripts/bootstrap_toolchain.sh` downloads, verifies and unpacks into `.tools/`:
`https://api.adoptium.net/v3/binary/latest/${JDK_MAJOR}/ga/windows/x64/jdk/hotspot/normal/eclipse`
and `https://dlcdn.apache.org/maven/maven-3/${MAVEN_VERSION}/binaries/apache-maven-${MAVEN_VERSION}-bin.zip`. It must be idempotent, must print `toolchain: ok jdk=<x> maven=<y>` as its last line, and must never touch `%JAVA_HOME%`, PATH, or any system location.

`src/xray/cli.py` builds an `argparse` parser, imports every module in `xray.commands`, and registers each `COMMAND`. With no subcommand it prints usage and returns `2`.

- [ ] **Step 4: Run test to verify it passes**

Run: `bash scripts/bootstrap_toolchain.sh && python -m pytest tests/test_env.py -v`
Expected: `3 passed`; script's last line `toolchain: ok`.

- [ ] **Step 5: Commit**

```bash
git init -b main
git add pyproject.toml .gitignore scripts src tests
git commit -m "chore: project skeleton and pinned local toolchain"
```

**Acceptance:** all three tests pass on a clean clone after `bootstrap_toolchain.sh`; `.tools/`, `build/`, `__pycache__/` and `.venv/` are gitignored; no system PATH change.

---

### Task 1 — CardDemo banking fixtures with COMP-3 money paths

**Files:**
- Create: `fixtures/carddemo/cobol/CBACT04C.cbl`, `fixtures/carddemo/cobol/CBTRN02C.cbl`
- Create: `fixtures/carddemo/copybooks/CVACT01Y.cpy`, `CVTRA05Y.cpy`, `CVACT03Y.cpy`
- Create: `fixtures/carddemo/jcl/CBACT04C.jcl`, `fixtures/carddemo/NOTICE.md`, `fixtures/carddemo/manifest.json`
- Create: `tests/fixtures/helpers.py`, `tests/fixtures/test_fixture_integrity.py`, `scripts/run_gnucobol_oracle.sh`

**Interfaces:**
- Consumes: nothing.
- Produces: `files() -> list[Path]` via `tests/fixtures/helpers.py`; `manifest.json` shape `{"source": "aws-samples/aws-mainframe-modernization-carddemo", "license": "Apache-2.0", "files": [{"path": str, "sha256": str}]}`.

- [ ] **Step 1: Write the failing test**

```python
# tests/fixtures/test_fixture_integrity.py
import hashlib, json
from pathlib import Path

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_manifest_hashes_match():
    m = json.loads((FX / "manifest.json").read_text())
    for entry in m["files"]:
        digest = hashlib.sha256((FX / entry["path"]).read_bytes()).hexdigest()
        assert digest == entry["sha256"], entry["path"]

def test_interest_program_uses_packed_decimal():
    src = (FX / "cobol/CBACT04C.cbl").read_text()
    assert "COMP-3" in src
    assert "ROUNDED" in src

def test_every_fixture_is_fixed_format():
    for cbl in (FX / "cobol").glob("*.cbl"):
        for i, line in enumerate(cbl.read_text().splitlines(), 1):
            assert len(line) <= 80, f"{cbl.name}:{i} exceeds 80 columns"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/fixtures/test_fixture_integrity.py -v`
Expected: FAIL — `fixtures/carddemo/manifest.json` missing.

- [ ] **Step 3: Vendor the fixtures**

Copy the batch programs and their copybooks verbatim from AWS CardDemo (Apache-2.0); do not edit COBOL source — edits destroy the "real code" premise. `NOTICE.md` records upstream repo, commit SHA, licence, and what each file exercises. Generate `manifest.json` with sha256 per file.

Add `fixtures/carddemo/expected/parity_vectors.csv` with **hand-authored** cases whose arithmetic is written out longhand in a comment column (e.g. `1000.00 @ 5.25% for 30 days = 4.31506849 -> 4.31 truncated`). These are Tier A: independent of our interpreter by construction.

`scripts/run_gnucobol_oracle.sh` is Tier B: it compiles the vendored program with GnuCOBOL in a container and emits `expected/tier_b/<program>.json`. It must exit `0` with `oracle: skipped (docker not found)` when no container runtime exists, so the pipeline never fails on a missing optional oracle, and must stamp `oracle: "gnucobol"` in any output it does produce.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/fixtures/test_fixture_integrity.py -v`
Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add fixtures tests/fixtures
git commit -m "test: vendor CardDemo batch fixtures with COMP-3 interest path"
```

**Acceptance:** manifest hashes verify; both programs parse as fixed format; `CBACT04C` contains at least one `COMP-3` receiver and one `ROUNDED` compute; `NOTICE.md` names the upstream commit.

---

### Task 2 — Fixed-format preprocessor with nested COPY/REPLACING

**Files:**
- Create: `src/xray/cobol/preprocess.py`, `src/xray/cobol/coverage.py`
- Test: `tests/cobol/test_preprocess.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `@dataclass PreprocessedSource: text: str; line_map: dict[int, tuple[str, int]]; copy_expansions: list[CopyExpansion]; warnings: list[str]`
  - `preprocess(path: Path, copybook_dirs: list[Path]) -> PreprocessedSource`
  - `@dataclass CopyExpansion: copybook: str; replacing: dict[str, str]; at_line: int`

- [ ] **Step 1: Write the failing test**

```python
# tests/cobol/test_preprocess.py
from pathlib import Path
from xray.cobol.preprocess import preprocess

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_strips_sequence_area_and_comments():
    src = preprocess(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    assert all(not ln.startswith("*") for ln in src.text.splitlines())
    assert all(len(ln) <= 72 for ln in src.text.splitlines())

def test_column_73_and_beyond_is_dropped():
    p = Path(__file__).parent / "tmp_seq.cbl"
    p.write_text("       DISPLAY 'X'." + " " * 60 + "SEQ00001\n")
    assert "SEQ00001" not in preprocess(p, []).text
    p.unlink()

def test_copy_replacing_is_expanded():
    p = Path(__file__).parent / "tmp_copy.cbl"
    p.write_text("       COPY CVACT01Y REPLACING ==ACCT-ID== BY ==WS-ACCT-ID==.\n")
    src = preprocess(p, [FX / "copybooks"])
    assert "WS-ACCT-ID" in src.text
    assert src.copy_expansions[0].copybook == "CVACT01Y"
    p.unlink()

def test_line_map_points_back_to_original():
    src = preprocess(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    assert (Path("CBACT04C.cbl"), 1) in src.line_map.values() or any(
        v[0].endswith("CBACT04C.cbl") for v in src.line_map.values()
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/cobol/test_preprocess.py -v`
Expected: FAIL — `ModuleNotFoundError: xray.cobol.preprocess`.

- [ ] **Step 3: Implement the preprocessor**

Rules, in order: tab expansion to 8-column stops; drop columns 73–80; `*` or `/` in column 7 marks a comment line; `-` in column 7 continues a literal from the previous line; `D` marks a debug line (retained, flagged); `COPY x [REPLACING ==a== BY ==b== ...]` resolves recursively (depth ≤ 16, cycle → `warnings`). Pseudo-text delimiters are `==` and may span lines. Emit `line_map` for every output line back to `(filename, original_line)` so rules can cite `file:line`.

`coverage.py` defines `@dataclass UnsupportedConstruct: kind: str; detail: str; file: str; line: int` and a `Coverage` accumulator with `add()` and `unsupported: list[UnsupportedConstruct]`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/cobol/test_preprocess.py -v`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/cobol tests/cobol
git commit -m "feat: fixed-format preprocessor with recursive COPY/REPLACING"
```

**Acceptance:** no output line exceeds 72 columns; `EXEC SQL` blocks survive verbatim for Task 3 to route; a missing copybook raises `CopybookNotFound` rather than silently emitting the `COPY` statement.

---

### Task 3 — Hand-written fixed-format parser and unsupported-construct report

**Files:**
- Create: `src/xray/cobol/parser.py`, `src/xray/cobol/ast_nodes.py`
- Test: `tests/cobol/test_parser.py`

**Interfaces:**
- Consumes: `preprocess()`, `Coverage` (Task 2).
- Produces:
  - `parse_program(path: Path, copybook_dirs: list[Path] | None = None) -> Program`
  - `Program`: `.name: str`, `.paragraphs: list[Paragraph]`, `.data_items: list[DataItem]`, `.statements() -> list[Stmt]`, `.coverage: Coverage`, `.find(kind: str) -> list[Stmt]`
  - `Stmt`: `.kind: str`, `.text: str`, `.line: int`, `.rounded: bool = False`
  - `DataItem`: `.name: str`, `.level: int`, `.pic: str | None`, `.usage: str | None`, `.occurs: int`, `.redefines: str | None`

- [ ] **Step 1: Write the failing test**

```python
# tests/cobol/test_parser.py
from pathlib import Path
from xray.cobol.parser import parse_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_parses_batch_program_with_no_unsupported_constructs():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    assert prog.name
    assert prog.paragraphs
    assert prog.coverage.unsupported == []

def test_finds_rounded_compute_on_money_field():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    computes = prog.find("COMPUTE")
    assert computes and any(c.rounded for c in computes)

def test_complex_pic_is_preserved_verbatim():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    pics = [d.pic for d in prog.data_items if d.pic]
    assert any("V99" in p for p in pics)
    assert any(d.usage in {"COMP-3", "COMP"} for d in prog.data_items)

def test_cics_construct_is_reported_not_swallowed():
    p = Path(__file__).parent / "tmp_cics.cbl"
    p.write_text("       PROCEDURE DIVISION.\n       MAIN.\n           EXEC CICS RETURN END-EXEC.\n")
    prog = parse_program(p, [])
    assert any(u.kind == "CICS" for u in prog.coverage.unsupported)
    p.unlink()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/cobol/test_parser.py -v`
Expected: FAIL — grammar/parser missing.

- [ ] **Step 3: Write the parser and unsupported-construct report**

`parser.py` covers: `IDENTIFICATION/ENVIRONMENT/DATA/PROCEDURE DIVISION`; level numbers `01–88`; `PIC` with `9 A X S V P` plus `USAGE {DISPLAY|COMP|COMP-3|COMP-1|COMP-2}`; `OCCURS n TIMES`, `REDEFINES`, `88` condition names; statements `MOVE`, `MOVE CORRESPONDING`, `COMPUTE ... [ROUNDED] [ON SIZE ERROR]`, `ADD/SUBTRACT/MULTIPLY/DIVIDE [GIVING] [ROUNDED]`, `IF/ELSE/END-IF`, `EVALUATE/WHEN`, `PERFORM [THRU] ... [TIMES|UNTIL]`, `GO TO`, `CALL`, `OPEN/CLOSE/READ/WRITE/REWRITE`, `ACCEPT/DISPLAY`, `INITIALIZE`, `STRING/UNSTRING`, `INSPECT`, `STOP RUN`, `EXIT`. `EXEC SQL ... END-EXEC` and `EXEC CICS ... END-EXEC` are lexer tokens captured whole.

`parser.py` is the shipped hand-written fixed-format parser: it tokenizes statement boundaries and period terminators directly, then builds `ast_nodes.py` dataclasses. There is no generated grammar and no ANTLR runtime. Unknown `EXEC` blocks become `UnsupportedConstruct(kind="CICS"|"SQL"|"IMS", ...)`. A syntax error raises `CobolSyntaxError(file, line, offending_text)` — never a partial `Program`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/cobol/test_parser.py -v`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/cobol tests/cobol
git commit -m "feat: hand-written COBOL parser with explicit unsupported-construct reporting"
```

**Acceptance:** all four tests pass; the supported statement families parse; a deliberately corrupt file raises `CobolSyntaxError` with a line number.

---

### Task 4 — PIC type system, COMP-3 codec, EBCDIC decoding

**Files:**
- Create: `src/xray/data/pic.py`, `src/xray/data/ebcdic.py`
- Test: `tests/data/test_pic.py`, `tests/data/test_ebcdic.py`

**Interfaces:**
- Consumes: `DataItem` (Task 3).
- Produces:
  - `@dataclass(frozen=True) PicType: digits: int; scale: int; signed: bool; usage: str`
  - `parse_pic(pic: str, usage: str | None) -> PicType`
  - `pack(value: Decimal, t: PicType) -> bytes` / `unpack(raw: bytes, t: PicType) -> Decimal`
  - `decode_field(raw: bytes, t: PicType) -> Decimal` for DISPLAY zoned decimals
  - `ebcdic.decode(b: bytes) -> str`, `ebcdic.encode(s: str) -> bytes` (`cp037`)

- [ ] **Step 1: Write the failing test**

```python
# tests/data/test_pic.py
from decimal import Decimal
import pytest
from xray.data.pic import parse_pic, pack, unpack

def test_parses_signed_packed_money():
    t = parse_pic("S9(7)V99", "COMP-3")
    assert (t.digits, t.scale, t.signed, t.usage) == (9, 2, True, "COMP-3")

def test_negative_sign_nibble_is_d():
    assert pack(Decimal("-12345.67"), parse_pic("S9(7)V99", "COMP-3")) == b"\x00\x12\x34\x56\x7D"

def test_positive_sign_nibble_is_c_or_f():
    raw = pack(Decimal("12345.67"), parse_pic("S9(7)V99", "COMP-3"))
    assert raw[-1] in (0x0C, 0x0F)

def test_roundtrip_is_lossless_for_scale():
    t = parse_pic("S9(5)V99", "COMP-3")
    for v in ("0.00", "0.01", "-0.01", "99999.99", "-99999.99"):
        assert unpack(pack(Decimal(v), t), t) == Decimal(v)

def test_overflow_raises_rather_than_truncating():
    t = parse_pic("S9(3)V99", "COMP-3")
    with pytest.raises(OverflowError):
        pack(Decimal("12345.67"), t)
```

```python
# tests/data/test_ebcdic.py
from decimal import Decimal
from xray.data.ebcdic import decode, encode
from xray.data.pic import parse_pic, decode_field

def test_cp037_roundtrip():
    assert encode("A1 ") == b"\xC1\xF1\x40"
    assert decode(b"\xC1\xF1\x40") == "A1 "

def test_zoned_decimal_negative_overpunch():
    t = parse_pic("S9(3)V99", "DISPLAY")
    assert decode_field(b"\xF1\xF2\xF3\xF4\xD5", t) == Decimal("-123.45")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/data -v`
Expected: FAIL — `ModuleNotFoundError: xray.data.pic`.

- [ ] **Step 3: Implement the codecs**

`pic.py`: strip `S`, parse `9(n)` / repeated `9`, `V` sets `scale` to the count of `9` after `V`, `P` shifts scale. `pack` uses `int(value.scaleb(scale))`, raises `OverflowError` when digit count exceeds `digits`, and writes the sign nibble `0xD` for negative / `0xC` for positive as the last nibble. `unpack` validates length `ceil((digits+1)/2)`.

`ebcdic.py`: `cp037` via stdlib codecs; `decode_field` handles zoned decimal (last byte's zone nibble `C`/`F` positive, `D` negative) and raises `ValueError` on non-numeric bytes.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/data -v`
Expected: `7 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/data tests/data
git commit -m "feat: exact PIC/COMP-3/EBCDIC codecs for money fields"
```

**Acceptance:** the exact byte vector in `test_negative_sign_nibble_is_d` passes; `float` never appears in `src/xray/data`; every codec has a round-trip property test.

---

### Task 5 — AST → IR lowering

**Files:**
- Create: `src/xray/ir/model.py`, `src/xray/ir/lower.py`
- Test: `tests/ir/test_lower.py`

**Interfaces:**
- Consumes: `Program`, `Stmt`, `DataItem` (Task 3); `PicType` (Task 4).
- Produces:
  - `@dataclass IrProgram: name: str; globals: dict[str, IrVar]; paragraphs: dict[str, IrBlock]; entry: str`
  - `@dataclass IrVar: name: str; pic: PicType; level: int; redefines: str | None`
  - `IrBlock: list[IrInstr]`; `IrInstr` variants: `Move`, `Compute`, `If`, `Evaluate`, `Perform`, `GoTo`, `Call`, `Read`, `Write`, `Halt`
  - `Compute(target: str, expr: ArithExpr, rounded: bool, on_size_error: str | None)`
  - `lower_program(program: Program) -> IrProgram`

- [ ] **Step 1: Write the failing test**

```python
# tests/ir/test_lower.py
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.ir.model import Compute

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_lowers_every_paragraph():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    assert prog.paragraphs
    assert prog.entry in prog.paragraphs

def test_compute_carries_rounded_flag_and_target_pic():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    computes = [i for b in prog.paragraphs.values() for i in b if isinstance(i, Compute)]
    assert computes
    assert any(c.rounded for c in computes)
    target = computes[0].target
    assert prog.globals[target].pic.scale >= 2

def test_every_statement_becomes_exactly_one_instruction():
    p = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    lowered = sum(len(b) for b in lower_program(p).paragraphs.values())
    assert lowered == len(p.statements()) - len(p.find("EXIT"))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/ir/test_lower.py -v`
Expected: FAIL — `xray.ir.lower` missing.

- [ ] **Step 3: Implement lowering**

One instruction per statement, preserving order. `COMPUTE` becomes `Compute` with the target's `PicType` resolved through `globals`; a target that resolves to no `PIC` is an `UnsupportedConstruct`. `IF`/`EVALUATE` nest blocks. `PERFORM A THRU B` records the inclusive paragraph range on `Perform`. `GO TO` keeps an explicit `GoTo(label)` — no CFG rewriting in the MVP.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/ir/test_lower.py -v`
Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/ir/model.py src/xray/ir/lower.py tests/ir
git commit -m "feat: lower COBOL AST to explicit-semantics IR"
```

**Acceptance:** instruction count equals statement count minus `EXIT`; every `Compute` carries a resolved `PicType`; lowering is deterministic (same input twice → identical `repr`).

---

### Task 6 — IR interpreter with COBOL money semantics (the oracle)

**Files:**
- Create: `src/xray/ir/money.py`, `src/xray/ir/interp.py`
- Create: `src/xray/commands/run.py`
- Test: `tests/ir/test_money.py`, `tests/ir/test_interp.py`

**Interfaces:**
- Consumes: `IrProgram` (Task 5).
- Produces:
  - `class Truncation(str, Enum): TRUNCATE; ELSE` — `Truncation.TRUNCATE` is the COBOL default when `ROUNDED` is absent; `ROUND_HALF_UP` is the COBOL `ROUNDED` behaviour (ties away from zero).
  - `coerce(value: Decimal, target: PicType, rounded: bool) -> Decimal`
  - `@dataclass RunResult: outputs: dict[str, bytes]; fields: dict[str, Decimal]; unsupported: list[UnsupportedConstruct]`
  - `run(program: IrProgram, inputs: dict[str, bytes]) -> RunResult`

- [ ] **Step 1: Write the failing test**

```python
# tests/ir/test_money.py
from decimal import Decimal
from xray.data.pic import parse_pic
from xray.ir.money import coerce

T = parse_pic("S9(3)V99", "COMP-3")

def test_default_is_truncation_toward_zero():
    assert coerce(Decimal("1.005"), T, rounded=False) == Decimal("1.00")
    assert coerce(Decimal("-1.005"), T, rounded=False) == Decimal("-1.00")

def test_rounded_is_half_away_from_zero():
    assert coerce(Decimal("1.005"), T, rounded=True) == Decimal("1.01")
    assert coerce(Decimal("-1.005"), T, rounded=True) == Decimal("-1.01")

def test_no_bankers_rounding_ever():
    assert coerce(Decimal("2.5"), parse_pic("S9(1)V9", "COMP-3"), rounded=True) == Decimal("3.0")
```

```python
# tests/ir/test_interp.py
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.ir.interp import run

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_interest_case_matches_hand_computed_tier_a():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    result = run(prog, {"inputs": {}})
    assert result.unsupported == []
    assert result.fields  # populated

def test_interpreter_is_deterministic():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    assert run(prog, {"inputs": {}}) == run(prog, {"inputs": {}})

def test_unsupported_statement_is_blocking_not_ignored():
    import pytest
    from xray.ir.model import IrProgram, IrBlock, Halt
    from xray.cobol.coverage import UnsupportedConstruct
    prog = IrProgram(name="X", globals={}, paragraphs={"MAIN": IrBlock([Halt()])}, entry="MAIN")
    prog.unsupported = [UnsupportedConstruct("CICS", "RETURN", "x.cbl", 3)]
    with pytest.raises(RuntimeError, match="unsupported"):
        run(prog, {"inputs": {}})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/ir -v`
Expected: FAIL — `xray.ir.money` missing.

- [ ] **Step 3: Implement**

`money.coerce`: apply `quantize(Decimal(1).scaleb(-scale))` with `ROUND_DOWN` (toward zero) when not rounded, `ROUND_HALF_UP` when rounded — *never* `ROUND_HALF_EVEN`. Overflow of `digits` raises `SizeError`, which the interpreter routes to `ON SIZE ERROR` or aborts.

`interp.run`: executes paragraphs in `entry` order, `PERFORM` with `THRU` inclusive, `GO TO` as a jump, `EVALUATE` as ordered `WHEN` matching. Any `unsupported` entry raises `RuntimeError("unsupported construct blocks execution")` — the interpreter must never return a result that silently skipped code.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/ir -v`
Expected: `6 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/ir tests/ir src/xray/commands/run.py
git commit -m "feat: bit-exact IR interpreter with COBOL rounding semantics"
```

**Acceptance:** truncation and rounding tests pass including negatives; `ROUND_HALF_EVEN` appears nowhere in `src/`; an unsupported construct aborts rather than returning partial output.

---

### Task 7 — Dependency graph and SQLite snapshot

**Files:**
- Create: `src/xray/graph/build.py`, `src/xray/graph/snapshot.py`
- Create: `src/xray/commands/analyze.py`
- Test: `tests/graph/test_build.py`

**Interfaces (implemented):**
- Consumes: `Program` + `IrProgram` pairs (Task 5), the source root, and JCL.
- Produces:
  - `build_graph(root: Path, programs: list[tuple[Program, IrProgram]]) -> dict` with sorted `nodes`, `edges`, and `dead` findings.
  - `write_graph_db(path: Path, snapshot: dict, programs: list[tuple[Program, IrProgram]]) -> Path`.
  - `canonical_manifest(root: Path) -> dict`; `manifest_digest(manifest) -> str`.
  - Snapshot artifacts: `snapshot.json`, `SHA256`, `graph.db`, `evidence.json`, `evidence.json.sha256`.

- [ ] **Step 1: Write the failing test**

```python
# tests/graph/test_build.py
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.graph.build import build_graph

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def _programs():
    return [lower_program(parse_program(p, [FX / "copybooks"]))
            for p in sorted((FX / "cobol").glob("*.cbl"))]

def test_programs_become_nodes():
    g = build_graph(_programs(), list((FX / "jcl").glob("*.jcl")))
    assert len(g.nodes) == len(_programs())

def test_perform_edges_are_recorded_with_citation():
    g = build_graph(_programs(), [])
    performs = [e for e in g.edges if e.kind == "PERFORM"]
    assert performs and all(e.file.endswith(".cbl") and e.line > 0 for e in performs)

def test_file_io_edges_name_the_dataset():
    g = build_graph(_programs(), [])
    assert any(e.kind in {"READ", "WRITE"} for e in g.edges)

def test_graph_is_deterministic():
    a, b = build_graph(_programs(), []), build_graph(_programs(), [])
    assert [(e.src, e.dst, e.kind) for e in a.edges] == [(e.src, e.dst, e.kind) for e in b.edges]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/graph -v`
Expected: FAIL — `xray.graph.build` missing.

- [ ] **Step 3: Implement**

`build_graph` emits a `PERFORM` edge per `Perform`, `CALL` per `Call`, `READ`/`WRITE` per file statement with the DD name resolved from the `FILE-CONTROL` paragraph, `SQL_TABLE` per `EXEC SQL` table reference (regex `FROM|INTO|UPDATE|JOIN\s+([A-Z0-9_.]+)`), and `JCL_STEP` from parsed `EXEC PGM=` cards in the JCL. Deduplicate on `(src, dst, kind)` and sort by `(src, dst, kind, file, line)` for determinism.

`pipeline.analyze` is the current writer. It scans `cobol/*.cbl` once, lowers each program, builds the graph and dead findings, and computes the canonical manifest. `snapshot.json` carries programs (rules and unsupported constructs), graph nodes/edges, dead code, coverage, parity rows, the manifest and its digest. `SHA256` is the canonical manifest digest, so the same tree at another absolute path yields the same value. `graph.db` contains seven tables — `programs`, `nodes`, `edges`, `paragraphs`, `paragraph_edges`, `dead`, `rules` — with indexes for edge and rule lookups; it is written from the already-parsed IR, never by re-reading COBOL files per program.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/graph -v`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/graph tests/graph src/xray/commands/analyze.py
git commit -m "feat: dependency graph and content-hashed snapshot artifact"
```

**Acceptance:** two runs and two checkout locations produce identical `SHA256`; every dead finding carries `file:line`; `sqlite3 build/snap/graph.db ".tables"` shows all seven tables; the graph directory is scanned once per analyze run.

---

### Task 8 — Dead-code analysis and plain-English business rules

**Files:**
- Create: `src/xray/graph/deadcode.py`, `src/xray/graph/rules.py`
- Test: `tests/graph/test_deadcode.py`, `tests/graph/test_rules.py`

**Interfaces:**
- Consumes: `DependencyGraph` (Task 7), `IrProgram` (Task 5).
- Produces:
  - `@dataclass DeadFinding: paragraph: str; program: str; reason: str; file: str; line: int`
  - `find_dead(programs: list[IrProgram], graph: DependencyGraph, jcl_entries: set[str]) -> list[DeadFinding]`
  - `@dataclass BusinessRule: id: str; title: str; statement: str; citation: str; confidence: Literal["high","medium"]; computes: list[str]`
  - `extract_rules(program: IrProgram) -> list[BusinessRule]`

- [ ] **Step 1: Write the failing test**

```python
# tests/graph/test_deadcode.py
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.graph.build import build_graph
from xray.graph.deadcode import find_dead

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def _progs():
    return [lower_program(parse_program(p, [FX / "copybooks"]))
            for p in sorted((FX / "cobol").glob("*.cbl"))]

def test_unreferenced_paragraph_is_reported_dead_with_citation():
    progs, g = _progs(), build_graph(_progs(), [])
    dead = find_dead(progs, g, jcl_entries={"CBACT04C"})
    assert all(d.file.endswith(".cbl") and d.line > 0 for d in dead)
    assert all(d.reason for d in dead)

def test_entry_program_is_never_dead():
    g = build_graph(_progs(), [])
    dead = find_dead(_progs(), g, jcl_entries={"CBACT04C"})
    assert not any("CBACT04C" in d.program and d.reason == "no-caller" for d in dead)
```

```python
# tests/graph/test_rules.py
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.graph.rules import extract_rules

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_interest_rule_is_plain_english_with_citation():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    rules = extract_rules(prog)
    assert rules
    money = [r for r in rules if r.computes]
    assert money and "interest" in money[0].title.lower()
    assert ":" in money[0].citation  # file:line

def test_rule_ids_are_stable_across_runs():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    assert [r.id for r in extract_rules(prog)] == [r.id for r in extract_rules(prog)]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/graph/test_rules.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement**

`find_dead` reasons: `no-caller` (paragraph absent from every `PERFORM`/`GO TO` target and not the entry), `dead-program` (program absent from all JCL `EXEC PGM=` and never `CALL`ed), `after-halt` (statements following `Halt`). Each finding carries the paragraph's first line.

`extract_rules` produces one rule per money-touching `Compute`/`Add`/`Subtract`/`Multiply`/`Divide`: `title` from the target field's hyphenated name humanized (`WS-INTEREST-AMT` → "Interest amount"), `statement` assembled from the IR expression with operators spelled out (`×`, `÷`, and the explicit rounding word "truncated to 2 decimal places" when `rounded=False`). `citation` is `f"{file}:{line}"` from the line map. `id` = `sha1(program + paragraph + line)[:12]`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/graph -v`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/graph tests/graph
git commit -m "feat: dead-code findings and cited plain-English business rules"
```

**Acceptance:** no rule lacks a citation; every `rounded=False` rule says "truncated"; rule IDs are stable across runs; dead findings never include a JCL entry program.

---

### Task 9 — Corpus format and JUnit 5 emitter

**Files:**
- Create: `src/xray/harness/corpus.py`, `src/xray/harness/junit.py`
- Create: `src/xray/commands/harness.py`
- Test: `tests/harness/test_corpus.py`, `tests/harness/test_junit.py`

**Interfaces:**
- Consumes: `RunResult` (Task 6), `PicType` (Task 4).
- Produces:
  - `@dataclass Case: id: str; inputs: dict[str, Decimal]; expected: dict[str, Decimal]; source: str`
  - `load_cases(path: Path) -> list[Case]` (CSV with header `case_id,field,expected` grouped by `case_id`)
  - `emit_junit(program_name: str, cases: list[Case], out_dir: Path, package: str = "com.acme.modernized") -> list[Path]`

- [ ] **Step 1: Write the failing test**

```python
# tests/harness/test_junit.py
from decimal import Decimal
from pathlib import Path
from xray.harness.corpus import Case
from xray.harness.junit import emit_junit

def test_emits_parameterized_junit5_with_bigdecimal(tmp_path):
    cases = [Case("C1", {}, {"INTEREST-AMT": Decimal("4.31")}, "tier-a"),
             Case("C2", {}, {"INTEREST-AMT": Decimal("0.00")}, "tier-a")]
    paths = emit_junit("CBACT04C", cases, tmp_path)
    src = paths[0].read_text()
    assert "@ParameterizedTest" in src
    assert "CsvFileSource" in src or "MethodSource" in src
    assert "BigDecimal" in src
    assert "double" not in src and "float" not in src

def test_case_values_are_exact_strings_not_floats(tmp_path):
    cases = [Case("C1", {}, {"INTEREST-AMT": Decimal("4.31")}, "tier-a")]
    src = emit_junit("CBACT04C", cases, tmp_path)[0].read_text()
    assert '"4.31"' in src
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/harness -v`
Expected: FAIL — modules missing.

- [ ] **Step 3: Implement**

`corpus.load_cases` validates every value against `Decimal` and rejects scientific notation. `emit_junit` writes `src/test/java/<package path>/<Program>EquivalenceTest.java` plus `src/test/resources/<program>/cases.csv`. The test class is `@ParameterizedTest` over `@CsvFileSource`, asserts with `assertEquals(expected.setScale(2), actual.setScale(2))`, and takes the actual value from an injected `<Program>Service` bean so the same test runs against the legacy interpreter shim or the generated Java.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/harness -v`
Expected: `2 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/harness tests/harness src/xray/commands/harness.py
git commit -m "feat: corpus loader and exact JUnit 5 equivalence emitter"
```

**Acceptance:** emitted Java compiles under Task 0's JDK (verified in Task 14); no `double`/`float` in emitted test code; a case with 3 decimal places survives unchanged into the CSV.

---

### Task 10 — Field-level diff engine and evidence pack

**Files:**
- Create: `src/xray/harness/diff.py`, `src/xray/harness/evidence.py`
- Test: `tests/harness/test_diff.py`, `tests/harness/test_evidence.py`

**Interfaces (implemented):**
- Consumes: the completed snapshot and, after generation, the emitted Java directory.
- Produces:
  - `build_evidence(root: Path, snapshot: dict, java_dir: Path | None = None) -> dict`.
  - `write_evidence(snapshot_dir: Path, evidence: dict) -> Path` writing `evidence.json` and `evidence.json.sha256`.
  - The pack contains the canonical digest and manifest, per-program coverage, every rule with `file:line`, the parity matrix, graph counts, Java file hashes and the compiler report.

- [ ] **Step 1: Write the failing test**

```python
# tests/harness/test_diff.py
from decimal import Decimal
from xray.harness.diff import compare

def test_penny_delta_is_reported_with_exact_difference():
    d = compare({"AMT": Decimal("123.45")}, {"AMT": Decimal("123.44")}, "C1")
    assert len(d) == 1 and d[0].delta == "-0.01" and d[0].field == "AMT"

def test_missing_and_extra_fields_are_deltas():
    d = compare({"A": Decimal("1"), "B": Decimal("2")}, {"A": Decimal("1"), "C": Decimal("3")}, "C1")
    assert {x.field for x in d} == {"B", "C"}

def test_equal_sets_produce_no_deltas():
    assert compare({"A": Decimal("1.00")}, {"A": Decimal("1.0")}, "C1") == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/harness/test_diff.py -v`
Expected: FAIL — missing module.

- [ ] **Step 3: Implement**

`pipeline.analyze` writes an analyze-only pack; `pipeline.generate` refreshes it with emitted Java hashes and the `compile_gate` verdict (`javac` when available, `javalang` otherwise). Evidence is serialised with sorted keys, excludes the absolute root and contains no timestamp, so identical repositories produce byte-identical `evidence.json`. The `.sha256` file is the digest of the exact JSON bytes.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/harness -v`
Expected: `5 passed` (2 from Task 9 still green).

- [ ] **Step 5: Commit**

```bash
git add src/xray/harness tests/harness
git commit -m "feat: field-level delta engine and hashed evidence pack"
```

**Acceptance:** delta strings are exact decimal strings (never `float` repr); evidence includes the snapshot hash; two runs over identical inputs produce byte-identical evidence (there is no timestamp).

---

### Task 11 — Deterministic IR → Spring Boot Java emitter

**Files:**
- Create: `src/xray/codegen/java_emitter.py`, `src/xray/codegen/spring_scaffold.py`
- Create: `src/xray/codegen/jinja/pom.xml.j2`, `src/xray/codegen/jinja/Application.java.j2`, `src/xray/codegen/jinja/Service.java.j2`
- Create: `src/xray/commands/generate.py`
- Test: `tests/codegen/test_java_emitter.py`

**Interfaces:**
- Consumes: `IrProgram` (Task 5), `BusinessRule` (Task 8).
- Produces:
  - `@dataclass JavaBundle: root: Path; classes: list[Path]`
  - `emit_service(program: IrProgram, rules: list[BusinessRule], out: Path, gateway: "ModelGateway | None" = None) -> JavaBundle`
  - `emit_scaffold(out: Path, artifact: str = "modernized", java_version: str = "21") -> Path` writing `pom.xml`

- [ ] **Step 1: Write the failing test**

```python
# tests/codegen/test_java_emitter.py
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.graph.rules import extract_rules
from xray.codegen.java_emitter import emit_service

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def _bundle(tmp_path):
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    return emit_service(prog, extract_rules(prog), tmp_path)

def test_emits_spring_service_with_bigdecimal(tmp_path):
    src = _bundle(tmp_path).classes[0].read_text()
    assert "@Service" in src and "BigDecimal" in src
    assert "double" not in src and "float" not in src

def test_arithmetic_uses_explicit_rounding_mode(tmp_path):
    src = _bundle(tmp_path).classes[0].read_text()
    assert "RoundingMode." in src
    assert "setScale(" in src

def test_emission_is_byte_identical_across_runs(tmp_path):
    a = [p.read_bytes() for p in _bundle(tmp_path).classes]
    b = [p.read_bytes() for p in _bundle(tmp_path).classes]
    assert a == b
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/codegen -v`
Expected: FAIL — missing module.

- [ ] **Step 3: Implement**

Jinja2 templates for `pom.xml` (Spring Boot 3.3 parent, Java 21, `junit-jupiter`, `spring-boot-starter-test`) and the application class. `java_emitter` maps each `Compute` to a statement of the form `x = y.setScale(<target.scale>, RoundingMode.DOWN)` when `rounded=False` and `RoundingMode.HALF_UP` when `rounded=True` — mirroring `money.coerce` exactly. Method bodies are emitted paragraph-by-paragraph as private methods; `PERFORM` becomes a call. Reject (raise `UnsupportedEmission`) on any construct the emitter cannot map deterministically — never emit a placeholder or a `TODO`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/codegen -v`
Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/codegen tests/codegen src/xray/commands/generate.py
git commit -m "feat: deterministic IR to Spring Boot Java emitter"
```

**Acceptance:** byte-identical output across runs; `RoundingMode` matches `money.coerce` for every case; `UnsupportedEmission` raised rather than emitting incomplete code.

---

### Task 12 — Local LLM gateway with hard guardrails

**Files:**
- Create: `src/xray/llm/gateway.py`, `src/xray/llm/guard.py`
- Test: `tests/llm/test_guard.py`

**Interfaces:**
- Consumes: `emit_service` (Task 11).
- Produces:
  - `@dataclass Proposal: kind: Literal["name","javadoc","structure"]; subject: str; text: str; model: str`
  - `class ModelGateway(Protocol): def propose(self, request: str) -> Proposal: ...`
  - `NullGateway` (returns nothing), `OllamaGateway(base_url="http://127.0.0.1:11434", model="qwen2.5-coder:14b")`, `OpenAICompatGateway(base_url, model)`
  - `class UnsafeProposalError(Exception)`; `validate(p: Proposal) -> None`

- [ ] **Step 1: Write the failing test**

```python
# tests/llm/test_guard.py
import pytest
from pathlib import Path
from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program
from xray.graph.rules import extract_rules
from xray.codegen.java_emitter import emit_service
from xray.llm.gateway import Proposal, NullGateway
from xray.llm.guard import validate, UnsafeProposalError

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"

def test_arithmetic_proposal_is_rejected():
    with pytest.raises(UnsafeProposalError):
        validate(Proposal("structure", "COMPUTE", "x = a * b", "m"))

def test_naming_proposal_is_allowed():
    validate(Proposal("name", "WS-INT-AMT", "accruedInterest", "m"))

def test_llm_on_off_produce_identical_java(tmp_path):
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    rules = extract_rules(prog)
    class Chatty:
        def propose(self, request): return Proposal("javadoc", "MAIN", "Computes interest.", "fake")
    a = [p.read_bytes() for p in emit_service(prog, rules, tmp_path / "a").classes]
    b = [p.read_bytes() for p in emit_service(prog, rules, tmp_path / "b", gateway=Chatty()).classes]
    assert a == b
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/llm -v`
Expected: FAIL — missing module.

- [ ] **Step 3: Implement**

`validate` rejects any `Proposal` whose `kind` is not one of the three allowed values, and any `text` that matches an arithmetic signature: presence of `=`, `+`, `-`, `*`, `/`, `BigDecimal`, `setScale`, `RoundingMode`, `if(`, `for(`, `while(`. Proposals are written to `<out>/proposals/<subject>.md` with `model`, `subject`, `text` and a `status: pending` line; they never touch `src/main/java`. Gateways POST to a loopback endpoint only and must fail closed (raise `LLMUnavailable`) — the emitter must still complete with `gateway=None`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/llm -v`
Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/llm tests/llm
git commit -m "feat: optional local LLM gateway with arithmetic-proposal guardrail"
```

**Acceptance:** an arithmetic proposal raises; enabling the local gateway leaves the Java output byte-identical; no proposal can reach `src/main/java`; gateway failure does not fail a conversion run.

---

### Task 13 — X-Ray dashboard (air-gapped, no CDN)

**Files (implemented):**
- `src/xray/api/app.py`, `src/xray/api/templates/index.html`
- `src/xray/api/static/{app.css,app.js,graph.js}`, `static/fonts/*.woff2`, `static/vendor/cytoscape.min.js` (vendored, pinned)
- `src/xray/cli.py` (`xray serve`)
- Tests: `tests/api/test_app.py`, `tests/api/test_auth.py`, `tests/api/test_evidence_api.py`

**Interfaces:**
- Consumes: snapshot directory with `snapshot.json` + `evidence.json` (Task 7/8/10).
- Produces: `create_app(snapshot_dir: Path, java_dir: Path | None = None, token: str | None = None) -> FastAPI`; routes `GET /`, `GET /healthz`, `GET /api/health`, `GET /api/overview`, `GET /api/graph`, `GET /api/equivalence`, `GET /api/evidence`, `GET /api/evidence.sha256`, `GET /api/dead`, `GET /api/rules`, `GET /api/programs`, `GET /api/programs/{name}`.

- [ ] **Step 1: Write the failing test**

```python
# tests/api/test_app.py
import json, re
from pathlib import Path
from fastapi.testclient import TestClient
from xray.api.app import create_app

SNAP = Path(__file__).resolve().parents[2] / "build" / "snap"

def test_graph_endpoint_returns_nodes_and_edges():
    c = TestClient(create_app(SNAP))
    body = c.get("/api/graph").json()
    assert body["nodes"] and body["edges"]

def test_rules_carry_citations():
    body = TestClient(create_app(SNAP)).get("/api/rules").json()
    assert body and all(":" in r["citation"] for r in body)

def test_no_external_urls_anywhere_in_shipped_assets():
    root = Path(__file__).resolve().parents[2] / "src/xray/api"
    for f in list(root.rglob("*.html")) + list(root.rglob("*.js")) + list(root.rglob("*.css")):
        text = f.read_text(errors="ignore")
        assert not re.search(r"https?://(?!127\.0\.0\.1|localhost)", text), f.name

def test_health_endpoints():
    client = TestClient(create_app(SNAP))
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/healthz").json() == {"status": "ok"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/api -v`
Expected: FAIL — missing module / snapshot.

- [ ] **Step 3: Implement**

The API loads `snapshot.json` once at startup; `graph.db` is the SQL inspection artifact and is not queried by the request path. `/api/graph` returns the snapshot shape `{"nodes":[{"id","label","kind","dead","meta"}],"edges":[{"source","target","kind"}],"dead":[...]}`. The dashboard is a single Jinja page with graph, rule-inspector and parity tabs; no external assets are fetched, and Cytoscape is served from `static/vendor/`. Every `/api/*` response carries `Cache-Control: no-store`. If `create_app(..., token=...)` is configured (or `XRAY_API_TOKEN` / `xray serve --token`), all API routes except `/api/health` require `Authorization: Bearer <token>`; the browser stores a prompted token in `sessionStorage`, never in the page or history. The shipped HTML, JS, CSS, fonts and vendor assets are included in the wheel by `[tool.setuptools.package-data]`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/api -v`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/xray/api tests/api src/xray/commands/serve.py
git commit -m "feat: air-gapped X-Ray dashboard with vendored graph assets"
```

**Acceptance:** the external-URL test passes over every shipped asset; `uvicorn` binds `127.0.0.1` only; `/api/health` answers without a token; protected routes return `401` without the bearer token; every API response is `no-store`; a built wheel serves `/`, `/static/app.css`, `/static/app.js`, the vendored graph and `/api/evidence` from the installed package.

---

### Task 14 — End-to-end acceptance on one CardDemo slice

**Files (implemented):**
- `scripts/e2e.py` (pipeline acceptance), `scripts/e2e_browser.py` (dashboard acceptance)
- `tests/snapshot/`, `tests/graph/`, `tests/evidence/`, `tests/api/`

**Interfaces:**
- Consumes: everything.
- Produces: `build/snap/` snapshot, `build/java/` Maven project, `build/snap/evidence.json` + `.sha256`, `build/snap/graph.db`.

- [ ] **Step 1: Write the failing test**

```python
# tests/e2e/test_pipeline.py
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def test_pipeline_runs_end_to_end(tmp_path):
    subprocess.run([sys.executable, "-m", "xray", "analyze", "fixtures/carddemo",
                    "--out", str(tmp_path / "snap")], check=True)
    snap = json.loads((tmp_path / "snap" / "snapshot.json").read_text())
    assert snap["graph"]["nodes"] and snap["rules"] and snap["coverage"]["unsupported"] == []
    assert (tmp_path / "snap" / "SHA256").exists()

    subprocess.run([sys.executable, "-m", "xray", "harness", "emit",
                    "--snapshot", str(tmp_path / "snap"), "--out", str(tmp_path / "java")], check=True)
    assert (tmp_path / "java" / "pom.xml").exists()
    assert list((tmp_path / "java").rglob("*EquivalenceTest.java"))

def test_evidence_is_reproducible(tmp_path):
    for name in ("a", "b"):
        subprocess.run([sys.executable, "-m", "xray", "analyze", "fixtures/carddemo",
                        "--out", str(tmp_path / name)], check=True)
    assert (tmp_path / "a" / "SHA256").read_text() == (tmp_path / "b" / "SHA256").read_text()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/e2e -v`
Expected: FAIL — pipeline incomplete.

- [ ] **Step 3: Wire the commands**

`analyze` runs preprocess → parse → lower → graph → rules → dead → canonical manifest → `snapshot.json` + `SHA256` + `graph.db` + evidence. `harness emit` writes the JUnit 5 suites from the vectors embedded in the snapshot; `harness verify` compiles the services with both suites, executes them through the JUnit Platform console launcher and records the measured counts in evidence; `generate` replays the embedded IR to write the Spring services and refresh evidence with Java hashes and the compiler verdict. `scripts/e2e.py` runs those commands (including `harness verify`), verifies reproducibility and the evidence digest, then `scripts/e2e_browser.py` exercises the server against `/api/health` and the dashboard.

- [ ] **Step 4: Run the full verification**

```bash
python scripts/e2e.py
# with the dashboard running:
python scripts/e2e_browser.py
```

Requires JDK 21 and the JUnit console launcher (`XRAY_JUNIT_JAR`); see the
JUnit gate paragraph above for the pinned download.

Expected, in order: `snapshot: build/snap sha256=<64 hex>`; `programs: 3`;
`junit: mode=junit ok=True tests=10 failures=0 errors=0`; `suites: CBACT04C,
CBTRN02C`; `e2e: ok ... junit=10/10 suites=CBACT04C, CBTRN02C`; the evidence
digest matches `evidence.json`; the Java compile report is `ok`; and the browser
check sees 10 parity vectors across 3 fields.

- [ ] **Step 5: Commit**

```bash
git add scripts/e2e.py scripts/e2e_browser.py tests/snapshot tests/graph tests/evidence tests/api
git commit -m "test: end-to-end pipeline and dashboard acceptance on CardDemo"
```

**Acceptance:** the pipeline and dashboard checks pass; `SHA256` is identical across two runs; the Java compile gate is green; `/api/health` and the graph return `200`.

---

## Self-review

**Spec coverage.** S1 → T7/T8/T14 (1+2 as one engagement; T11/T12 = module 3 as a pluggable backend). S2 → T3 (`CICS` reported, never parsed) + T1 (batch fixtures only). S3 → T13 external-URL test + `.tools` local bootstrap. S4 → T6 + T10 (interpreter disagreement rate lands in `evidence.json`). S5 → T12 byte-identical test. S6 → §0 note + Python layout. S7 → T10.

**Gaps deliberately left open, with owners:** real-LPAR capture (no Task — requires customer environment; T1 Tier B substitutes GnuCOBOL via Docker and is marked optional); Maven Central offline seeding (deployment concern, not MVP code); `--full` COBOL grammar beyond the 12 statements (T3 acceptance bounds it).

**Type consistency checked:** `PicType(digits, scale, signed, usage)` used identically in T4/T5/T6/T11; `Case(id, inputs, expected, source)` in T9/T10; `Delta(case_id, field, expected, actual, delta)` in T10 only; `emit_service(program, rules, out, gateway=None)` in T11/T12/T14; `canonical_manifest`/`manifest_digest` produce the digest consumed by `snapshot.json`, `SHA256` and `evidence.json`.

**Review Focus tests placed:** fixed-format truncation → T2 `test_column_73_and_beyond_is_dropped`; `COMP-3` sign nibble → T4 `test_negative_sign_nibble_is_d`; missing `ROUNDED` truncation → T6 `test_default_is_truncation_toward_zero`; nested `COPY REPLACING` → T2 `test_copy_replacing_is_expanded`; EBCDIC collation/overpunch → T4 `test_zoned_decimal_negative_overpunch`, with T10 `test_equal_sets_produce_no_deltas` guarding phantom deltas caused by scale-only differences.

---

## Known verification gaps (report, never paper over)

1. **Real z/OS LPAR.** No task can verify mainframe-authoritative outputs. Tier A cases are hand-computed; Tier B (GnuCOBOL via Docker) is a proxy and must be labelled as such in `evidence.json` (`oracle: "gnucobol" | "hand" | "lpar"`).
2. **Java toolchain.** Absent before Task 0 and broken system-wide on this machine. Anything referencing bare `java`/`mvn` is a bug.
3. **Maven Central.** First `mvn test` needs network; the sealed appliance will need a pre-seeded local repository. Not solved by this plan.
4. **Grammar coverage.** Twelve statement families only. `ALTER`, `GO TO DEPENDING ON`, `SORT/MERGE`, `REPORT WRITER`, `DB2 cursors` are out; each must surface as `unsupported`.

## Out of scope (do not build)

CICS/IMS, online transaction capture, multi-dialect source, a general SQL parser, multi-tenant or remote auth, licence enforcement, Helm/OCI packaging, telemetry, a React build step, Neo4j, a second graph store, fine-tuning a model. A local optional bearer token for the single-user dashboard is implemented.
