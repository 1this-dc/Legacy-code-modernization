# COBOL X-Ray 1.0 — buyer guide

## What it is

COBOL X-Ray reads a COBOL source tree and turns it into three things you can
keep:

1. a **snapshot** — the parsed program, its data items, paragraphs, call graph
   and business rules, with a SHA-256 of the whole tree;
2. an **equivalence harness** — JUnit tests that run the original logic in
   Python and the generated Java over the same hand-written vectors;
3. a **runnable Java service** — a Spring Boot project that starts and answers
   `/health`, with the migrated logic as `@Service` classes.

The pipeline is deterministic. It calls no model and no network service, and it
produces the same bytes for the same input.

## What you get in 1.0

| Item | Where |
|---|---|
| Python package `cobol-xray` 1.0.0, wheel and sdist | `v1.0.0` release on GitHub |
| A package index that needs no PyPI account | `https://1this-dc.github.io/Legacy-code-modernization/simple/` |
| A container image on GitHub Container Registry | `ghcr.io/1this-dc/legacy-code-modernization:1.0.0` |
| A one-command demonstration | `xray demo` |
| The dashboard and JSON API | `xray serve` |
| Signed snapshots and evidence (HMAC-SHA256, Ed25519) | `--signing-key` on every command |
| Apache-2.0 licence, `NOTICE`, security policy | repository root |
| Commercial model, pilot offer and support policy | `docs/COMMERCIAL.md`, `docs/PILOT_OFFER.md`, `SUPPORT.md` |

## Try it in five minutes

Option 1, with pip and no account:

```bash
python -m pip install \
  --index-url https://1this-dc.github.io/Legacy-code-modernization/simple/ \
  --extra-index-url https://pypi.org/simple/ cobol-xray
xray demo
```

Option 2, with Docker:

```bash
docker pull ghcr.io/1this-dc/legacy-code-modernization:1.0.0
docker run --rm ghcr.io/1this-dc/legacy-code-modernization:1.0.0
```

To build the image yourself from a checkout:

```bash
docker build -t cobol-xray .
docker run --rm cobol-xray
```

Option 3, from a checkout:

```bash
python -m pip install -e .
xray demo
```

`xray demo` copies a small bundled corpus into `xray-demo/`, analyzes it,
generates Java, emits a JUnit suite, compiles the Java with `javac`, and runs
the suite when an offline Maven repository or a JUnit console jar is present.
It prints each step and stops at the first failure.

## The commands

| Command | Purpose |
|---|---|
| `xray demo` | Analyze, generate, compile and test the bundled corpus. |
| `xray analyze <tree> --out <dir>` | Parse a COBOL tree into `snapshot.json`, `graph.db`, `evidence.json`, `SHA256`. |
| `xray generate --snapshot <dir> --out <dir>` | Write the runnable Spring Boot project. |
| `xray harness emit --snapshot <dir> --out <dir>` | Write the equivalence suites. |
| `xray harness verify --snapshot <dir> --java <dir> --tests <dir> --engine maven` | Compile and run the suites; record the receipt in the evidence pack. |
| `xray serve --snapshot <dir> [--token <token>]` | Serve the dashboard and the JSON API on loopback. |
| `xray export --snapshot <dir> --out <file>.zip` | Write a portable snapshot archive. |
| `xray audit prune --log <file> --keep-days <n>` | Apply retention to the JSONL audit trail. |

## How it proves its work

- **Two independent runs.** The interpreter executes the parsed COBOL; the
  generated Java runs the same vectors under Surefire. Both must match values
  that were computed by hand, not by the tool.
- **Exact counts.** The gate fails when a suite executes more or fewer vectors
  than the snapshot lists, so a dropped test is a red build.
- **Hashed evidence.** Every snapshot carries its own digest, and every audited
  source file carries a SHA-256 in the security record.
- **A local audit.** A local model reviews the security surface and the result
  is triaged by hand; a release tag refuses to build when the record is stale
  or when a High finding is confirmed.

## What it does not do

- It does not translate CICS, DB2, JCL, VSAM or real file systems. Those are
  reported as inventory, not migrated.
- It does not invent business logic. A construct it cannot map fails the build
  instead of writing a placeholder.
- The generated service has no controllers for business operations and no
  database or messaging wiring. Callers use the generated service classes.
- It is not an estate-scale scanner. The shipped corpora are small on purpose;
  a pilot prices the work on your own tree.
- The security review is a local model with manual triage. It is not a hosted
  third-party audit and makes no `/cso` claim.

## Security and your data

- Nothing leaves the machine. There is no telemetry, no licence check and no
  call to a hosted model.
- The API and the dashboard bind to `127.0.0.1` only. Bearer authentication is
  available on the API.
- The audit trail is opt-in and stores a token fingerprint, never the token.

## Licence, support and versions

- Licence: Apache-2.0. `NOTICE` lists the bundled components.
- Support: the free tier uses
  `https://github.com/1this-dc/Legacy-code-modernization/issues`. The paid plans,
  severity levels and response targets are in [SUPPORT.md](../SUPPORT.md).
- Paid work: a fixed-fee, 90-day assessment and an annual estate licence. The
  prices and rules are in [COMMERCIAL.md](COMMERCIAL.md), and the assessment is
  described in [PILOT_OFFER.md](PILOT_OFFER.md).
- Versions follow semantic versioning. `1.0` freezes the command line, the
  snapshot schema and the generated project layout. A breaking change needs a
  major version.
- Every release keeps both files attached to its GitHub release, and the index
  keeps older versions installable.
