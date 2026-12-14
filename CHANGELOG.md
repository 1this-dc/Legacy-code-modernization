# Changelog

All notable changes to COBOL X-Ray are recorded here. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/); versions use
[PEP 440](https://peps.python.org/pep-0440/) pre-release spellings
(`0.2.0rc2`) and tags use the hyphenated form (`v0.2.0-rc.2`).

The project is at **1.0.0**. Hosted CI passed on Python 3.11, 3.12 and 3.13 at
`3333be5` for `0.2.2`, and the `v1.0.0` workflows completed successfully at
`2350079`; every release is attached to its tag and serves from the project
index. The security audit runs on the operator machine with the
strongest local model (`qwen3.5:9b` through Ollama) and is recorded in
`docs/security/local-audit.json` and the dated reports under `docs/`. The
gstack `/cso` audit did not run, and no `/cso` result is claimed. Each version
heading links to the commit range on GitHub.

## [Unreleased]

Documentation and go-to-market assets only. No product code changed, so the
`1.0.0` wheel, sdist, and image stay current.

### Added

- A commercial model, a fixed-fee pilot offer, a support policy, a buying review
  pack, a trial-in-a-day kit, a five-minute demo script, a case-study template,
  and draft pilot and enterprise agreements, an order form, and a mutual NDA.
- A self-contained landing page at `site/index.html`, with pricing, measured
  evidence, fit, and limits. `scripts/build_sales_site.py` publishes it beside
  the package index, and `.github/workflows/pages.yml` deploys both.
- `tests/site/`: `test_sales_site.py` checks the build, the shipped page, the
  prices, and the Pages wiring; `test_sales_docs_links.py` checks every relative
  document link; `test_landing_layout.py` checks the layout at 390, 768, and
  1440 px in Chromium.

### Fixed

- `SECURITY.md` lists `1.0.x` as the supported line instead of `0.2.x`.
- The compare links cover `1.0.0` and `0.3.0`; before, both headings had no link.
- `docs/AUDIT_SCORECARD.md` now records the `1.0.0` release instead of the
  `0.3.0` snapshot.
- The trial kit no longer suggests a bare `javac`: the generated service needs
  the gate's Spring stubs. The air-gapped steps install the `cobol-xray` wheel as
  well as its dependencies.

## [1.0.0] - 2026-12-13

The first stable release: one command runs the product, one image runs the
product, and the install needs no PyPI account.

### Added

- `xray demo`: analyzes a corpus bundled in the wheel, generates the Java,
  emits the JUnit suite, compiles with `javac`, and runs the suite when an
  offline Maven repository or a JUnit console jar is present. It prints each
  step and exits non-zero at the first failure.
- A `Dockerfile`: `docker build -t cobol-xray .` builds a JDK 21 image whose
  default command is the demo. The container runs as a non-root user and uses
  `/work` as its home.
- A tag builds the image, runs it once, and pushes it to GitHub Container
  Registry as `ghcr.io/1this-dc/legacy-code-modernization` with the version,
  the major and minor version, and `latest` as tags.
- `docs/BUYER_GUIDE.md`: what 1.0 ships, how to try it, how it proves its work,
  and what it does not do.
- Tests for the demo: the pipeline, a rerun into the same directory, and the
  packaged corpus.

### Changed

- The package metadata says `Development Status :: 5 - Production/Stable`.
- A tag creates the GitHub release with the wheel and the sdist, and the index
  workflow publishes from the default branch, because the `github-pages`
  environment rejects a tag deployment. The index keeps every older version.
- The PyPI publish job waits for the `PYPI_PUBLISH` repository variable; the
  project installs from its own PEP 503 index instead.
- The hosted CSO job that required `ANTHROPIC_API_KEY` is gone. The security
  audit is a local-model run on the operator machine, recorded in
  `docs/security/local-audit.json`; a tag is gated by
  `scripts/check_audit_record.py`, which fails when an audited file changed.
- A browser regression test renders an empty graph over a loaded one and
  requires the old cytoscape instance to be destroyed.

## [0.3.0] - 2026-12-13

The generated Java is now a runnable service, not only a library of classes.

### Added

- A generated `@SpringBootApplication` entry point, the Spring Boot web
  starter and a `spring-boot-maven-plugin` `repackage` binding, so `mvn
  package` writes an executable jar and `java -jar` starts it.
- A generated read-only `/health` endpoint that lists the migrated service
  beans, so a deployment can prove the generated code is live.
- A PEP 503 package index on GitHub Pages
  (`https://1this-dc.github.io/Legacy-code-modernization/simple/`), so
  `pip install cobol-xray` resolves without a PyPI account.
- Unit tests for the tag-time audit gate: a missing record, an untriaged
  record, a stale file hash and a confirmed High finding.

### Fixed

- Every COBOL value that reaches a generated Java string is escaped: a quoted
  literal moved to a money field, a `CALL` target and a `CALL ... USING` field
  name. A backslash could previously end the Java string early.

### Changed

- The javac gate and the JUnit gate stub the Spring types the runnable app
  imports.
- The PyPI publish job waits for the `PYPI_PUBLISH` repository variable, so a
  tag does not go red while no trusted publisher exists.

## [0.2.2] - 2026-12-12

A correctness patch from a full-app review with the local `qwen3.5:9b` model
and manual triage. The snapshot format is unchanged; Java output is regenerated
with valid class names and contained paths.

The local suite passes **345 tests with 11 host-limited skips**. Hosted CI at
`3333be5` passed on Python 3.11, 3.12 and 3.13, each with **350 passed, 6
skipped, 0 failed**.

### Fixed

- COBOL program names that are not valid Java identifiers (`MY-PROG`) now map
  to a deterministic Java-safe class (`MY_PROGService`); a class-name collision
  fails with a clear error instead of overwriting another service.
- `xray generate` and `xray harness verify` accept `snapshot.json` as the
  `--snapshot` value and write evidence beside it.
- `SUBTRACT ... FROM`, `MULTIPLY ... BY`, `DIVIDE ... INTO` and `DIVIDE ... BY`
  build the receiver expression in the right order; before, the preposition was
  read as an operand and the calculated value was wrong.
- `CALL ... USING BY REFERENCE|CONTENT|VALUE` no longer records `BY` and the
  phrase as input fields.
- `PROCEDURE DIVISION` followed by `USING ...` on the next line treats the
  clause as a header, not as the first paragraph.
- `VALUE ZERO|ZEROS|SPACE|SPACES` is normalised, so numeric moves no longer
  fail on the figurative constant.
- A `/` in the indicator area is a page eject, not a comment: its code is kept.
- Conditional COMPUTE statements inside IF, EVALUATE and READ are extracted as
  business rules; a target with several rules emits Java overloads instead of
  dropping all but the first.
- The dead-code metric follows fall-through and `PERFORM THRU`, and counts
  EVALUATE arms.
- Transaction-log replay filters rows by the `PROGRAM` column and reports
  `TXNLOG_PROGRAM_MISMATCH` when no row matches, instead of replaying another
  program's rows.
- An unsigned zoned PIC rejects a negative sign instead of accepting it.
- `javac` and the JUnit gate have timeouts and report them instead of hanging.
- MCP `package` is validated and generated files stay inside the output
  directory; the HTTP API removes the extracted snapshot temporary directory
  when loading fails.
- The dashboard clears the previous graph when a snapshot has no nodes.

## [0.2.1] - 2026-12-11

A security-hardening patch. It changes no analysis result: `xray analyze`,
`generate`, `harness verify` and `serve` produce the same snapshots, Java and
evidence as `0.2.0` for the shipped fixtures.

Verified on hosted Ubuntu at `c8aa202`: **330 passed, 5 skipped, 0 failed** on
Python 3.11, 3.12 and 3.13, with the offline Maven and JUnit gates green, Tier B
`cases=12 fields=26`, the wheel and sdist smoke-installed, the browser E2E green
and the build-provenance attestation created.

### Added

- GitHub-signed build provenance for the CI-built wheel and sdist. The Python
  3.12 job runs `actions/attest-build-provenance`, so a buyer can check an
  artifact with `gh attestation verify <file> --repo
  1this-dc/Legacy-code-modernization`.

### Changed

- The CSO audit job now checks for the audit credential in a separate job and
  is **skipped** when `ANTHROPIC_API_KEY` is absent, with a job summary that
  says the audit did not run. The job still fails closed when the credential is
  present but the report is missing, unfinished or unassessed, or contains a
  supported High or Critical finding. Before this change, every run was red on
  any repository without the secret, including the `v0.2.0` tag.

### Fixed

- Copybook reads now resolve through `resolve_within`. A symlink named
  `NAME.cpy` in a copybook directory can no longer pull a file from outside the
  analyzed tree. This was the last reader that did not apply the containment
  policy.
- `graph.db` is built in a temporary file in the output directory and moved
  into place with `os.replace`. A symlink planted at the output path is now
  replaced as a directory entry, never followed. This closes the local-only
  write race noted in the 10 Dec sweep.

## [0.2.0] - 2026-12-10

The first public release, tagged `v0.2.0`. It carries every change from
`0.2.0rc2` plus the fixes the first hosted run found.

Verified on hosted Ubuntu at the release commit: **328 passed, 5 skipped,
0 failed** on Python 3.11, 3.12 and 3.13, with offline Maven **10/10**, JUnit
**26/26**, Tier B **12 cases / 26 fields** on GnuCOBOL 3.2.0, the installed-wheel
and sdist smoke, and the Chromium end-to-end suite green. The local Windows run
measured 324 passed and 9 skipped; the four extra passes are symlink-containment
tests Windows policy denies.

### Fixed

- A Windows checkout rewrote the loans parity CSV to CRLF, so its recorded
  SHA-256 matched there and failed on Linux. The fixture tree is now `-text` and
  the loans manifest records the stored bytes.
- `[project.urls]` publishes the homepage, repository, issue tracker and
  changelog, so the wheel metadata points at this repository.

## [0.2.0rc2] - 2026-12-08

The candidate supersedes `v0.2.0-rc.1`. Re-verified on 9 Dec 2026 with JDK 21
and GnuCOBOL 3.3-dev on Windows: **324 passed, 9 skipped, 0 failed**; offline
Maven and JUnit runs at **10/10** (CardDemo) and **26/26** (commercial loan);
Tier B **12 cases / 26 fields**; browser E2E **18 assertions, 0 failures**. The
nine skips are symlink-privilege tests that Windows policy denies. The first
candidate pass on 5 Dec measured 263 passed and 9 skipped; the difference is new
tests for the MCP guard, the audit trail and the API caps below. The hosted
Linux run on 10 Dec 2026 measured **328 passed and 5 skipped** at `ca9bb91`.
### Added

- Bearer authentication for the MCP `streamable-http` transport. Its tools write
  into the workspace root, so the listener refuses to start without `--token` /
  `XRAY_MCP_TOKEN`, rejects every request that does not carry it, and refuses any
  non-lifespan, non-HTTP scope. The guard is attached by the server builder, so
  an embedded HTTP host gets it too, and building the HTTP app without a token
  fails. The stdio transport is unchanged because the client already spawns the
  process with the operator's privileges.
- An append-only JSONL audit trail (`--audit-log` / `XRAY_AUDIT_LOG`) with one
  line per API request and MCP tool call: UTC timestamp, route or tool, status,
  outcome and a 12-character SHA-256 token fingerprint. The token, the COBOL
  source and the evidence text are never recorded.
- `xray audit prune --log <file> --keep-days <n>`: an explicit, atomic retention
  step that reports kept, removed and unparsable counts and preserves lines it
  cannot parse. `--dry-run` reports without rewriting.
- `limit` / `offset` pagination and a 1000-row ceiling on `/api/rules`,
  `/api/programs` and `/api/dead`, with `X-Total-Count`, `X-Offset`, `X-Limit`
  and `Link: rel="next"` when rows remain. The JSON bodies keep their shape, so
  the dashboard is unchanged.
- `CHANGELOG.md` and `CONTRIBUTING.md`.
- Apache-2.0 `LICENSE` and a `NOTICE` for the copyright holder. The previous
  candidate shipped no license at all, which reserved all rights by default and
  made the wheel unusable outside the build machine.
- `SECURITY.md`: the disclosure route, supported versions, the loopback-only
  network boundary, the audit trail and the data-handling rules.
- `xray --version`, reporting the installed distribution version with a
  `0.0.0+unknown` fallback for a bare source checkout.
- A five-program commercial-loan corpus (`fixtures/corpus_commercial_loan/`):
  `CLMAIN`, `CLRATE`, `CLAMORT`, `CLFEE` and `CLPOST`, with four
  `CALL ... USING` sites, `COMP-3` amounts, `EVALUATE TRUE`,
  `PERFORM ... THRU`, level-88 flags, 12 cases and 26 hand-computed field
  vectors.
- `scripts/tier_b_oracle.py`, which compiles a driver per vector with `cobc` and
  requires the compiler, the Python interpreter and the emitted Spring Boot code
  to agree field by field.
- Tests for the corpus, the oracle, the MCP channel and the audit trail
  (`tests/fixtures/test_commercial_loan_corpus.py`,
  `tests/fixtures/test_tier_b_oracle.py`, `tests/mcp/test_http_auth.py`,
  `tests/mcp/test_tool_audit.py`,
  `tests/security/test_audit.py`,
  `tests/security/test_audit_wiring.py`, additions to
  `tests/codegen/test_maven_gate.py`).
- A pinned CSO static-audit job (`security-audit`) that builds gstack
  v1.99.5.0, runs `/cso` headlessly through a pinned Claude Code, and fails
  closed on a missing audit credential, a missing report or a supported
  High/Critical finding.

### Changed

- The version is the PEP 440 pre-release `0.2.0rc2`, leaving `0.2.0` unburned.
- Package metadata follows PEP 639: `license = "Apache-2.0"`,
  `license-files = ["LICENSE", "NOTICE"]`, plus `readme` and `authors`.
- The `NOTICE` ships in both artifacts — under `dist-info/licenses/` in the
  wheel and at the root of the sdist.
- `scripts/e2e.py` gates on exact vector counts (CardDemo 10/10, commercial loan
  26/26) instead of only requiring a green run, so a suite that silently drops
  cases fails.
- CI declares Python 3.11, 3.12 and 3.13, and builds and smoke-installs both the
  wheel and the sdist. Each matrix leg uploads under its own artifact name
  (`xray-verification-py3.11`, `…-py3.12`, `…-py3.13`); `upload-artifact@v4`
  refuses a second upload to the same name, so a shared name would have failed
  every leg but the first.
- The parser no longer leaks wrapped `USING` headers into procedure bodies, and
  the pipeline emits services for called programs that only have vectors.
- The version guard in `tests/cli/test_version.py` pins all four copies —
  `pyproject.toml`, `pipeline.VERSION`, `snapshot.VERSION` and the `sbom.json`
  root.

### Removed

- The `--no-llm` flag. `xray generate` passed `gateway=None` regardless of its
  value, so the switch implied an opt-out that never happened. `xray generate`
  is now offline by construction, and a test pins that it never constructs a
  gateway and that the flag is rejected.

### Fixed

- A Windows checkout rewrote the loans parity CSV to CRLF, so its recorded
  SHA-256 matched locally but not on the hosted Linux runner. The fixture tree is
  now marked `-text` and the loans manifest records the stored bytes, so every
  platform hashes the same file.
- GnuCOBOL rejected the commercial copybooks' level-05 `USING` parameters
  (`not level 01 or 77`); every parameter is now a standard level-01 item.
- README and scorecard corrections: the release tag is stated next to the PEP 440
  version, a paragraph that a line-leading `+` had turned into a list item is
  repaired, the stale "this commit" gate note is retired, and the pre-ship
  blockers are ordered before the resolved rows.

### Security

- The only code path that opens a network connection is the optional loopback
  LLM gateway, which rejects any base URL that is not `http://127.0.0.1` or
  `http://localhost`. The sole remaining gateway constructor is the MCP
  `refactor_to_spring_boot` tool with `llm="local"`; the CLI has no gateway path
  at all.
- The MCP HTTP listener is fail-closed: no token, no start. The credential is
  compared in constant time, never logged, and the FastMCP DNS-rebinding
  protection for loopback hosts stays enabled.
- Audit records reject credential fields at the writer instead of redacting
  them, and an unwritable trail fails the request rather than silently stopping.

## [0.2.0rc1] - 2026-12-03

Tagged `v0.2.0-rc.1` at `2230b53`. The first release candidate: no pilot claim,
and no hosted CI or `/cso` evidence.

### Added

- A buyer-facing README with quickstart, the CLI reference, the air-gapped
  verification rules and the supported/bounded scope lists.
- `docs/AUDIT_SCORECARD.md`, grading the parser, graph, interpreter, Java
  emitter, packaging, spec fidelity and repository hygiene against measured
  evidence.
- Portable snapshots: source text is embedded and the host root is replaced with
  `<ROOT>`, so the dashboard and regeneration work from the archive alone.
- Detached HMAC-SHA256 and Ed25519 signatures over `snapshot.json` and
  `evidence.json`, verified on read and failing closed, including a 403 for
  evidence when a signature is missing or mismatched.
- Opt-in bearer auth for `/api/*` on the dashboard, with the token held in
  process memory and in `sessionStorage` in the browser. A browser test drives
  the real 401 → token prompt → 200 lifecycle and asserts that the token stays
  out of `localStorage`.
- Pinned CI supply chain: hashed `requirements.lock`, a CycloneDX 1.6
  `sbom.json`, a pinned JUnit launcher and Maven, and an offline seeded
  repository.

## [0.1.0-pilot-baseline] - 2026-12-02

Tagged `v0.1.0-pilot-baseline` at `e812465`. The pinned supply-chain baseline
that predates the scored audit. It is not a release and, per `SECURITY.md`, is
not a supported version.

[Unreleased]: https://github.com/1this-dc/Legacy-code-modernization/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.3.0...v1.0.0
[0.3.0]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.2.0-rc.2...v0.2.0
[0.2.0rc2]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.2.0-rc.1...v0.2.0-rc.2
[0.2.0rc1]: https://github.com/1this-dc/Legacy-code-modernization/compare/v0.1.0-pilot-baseline...v0.2.0-rc.1
[0.1.0-pilot-baseline]: https://github.com/1this-dc/Legacy-code-modernization/releases/tag/v0.1.0-pilot-baseline
