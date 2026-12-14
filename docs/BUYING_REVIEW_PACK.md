# Buying review pack

**For:** security, procurement, architecture, and vendor-risk reviewers.
**Product:** COBOL X-Ray `1.0.0`.
**Prepared:** 14 December 2026.

This page collects the evidence a review usually asks for. Every claim links to
a file in the repository or a measured result. Where a control is opt-in, this
page says so.

## 1. What the product is

COBOL X-Ray is a local command-line tool and a local web dashboard. It reads
fixed-format IBM Enterprise COBOL batch source, builds a snapshot of the
programs and data, runs the parsed logic against hand-written vectors, emits a
Spring Boot Java project, and runs JUnit equivalence suites.

It is not a service. There is no vendor tenant, no account, and no cloud API in
the runtime path.

## 2. Data flow

```text
customer source tree (read-only)
        |
        v
  xray analyze  --out snap         writes snapshot.json, graph.db,
        |                          evidence.json, SHA256
        v
  xray harness emit / verify       writes JUnit suites and a receipt into
        |                          the evidence pack
        v
  xray generate --out java         writes a Spring Boot project
        |
        v
  xray serve --snapshot snap       binds 127.0.0.1 only

  No outbound connection at any step.
```

The snapshot embeds the parsed source so the evidence can be replayed after the
original tree is gone. The snapshot is sensitive: treat it like the source.

## 3. Network boundary

| Component | Listener | Outbound |
|---|---|---|
| `xray analyze`, `harness`, `generate`, `export`, `audit` | None | None |
| `xray serve` | `127.0.0.1:<port>` only | None |
| `xray-mcp` stdio | None | None |
| `xray-mcp --transport streamable-http` | Loopback only, bearer token required at start | None |
| Optional local model gateway | `127.0.0.1:11434` (Ollama) only; the constructor rejects any other host | Loopback only |

The single network code path is `src/xray/llm/gateway.py`. It is used only by the
MCP `refactor_module` tool with `llm="local"`; the CLI has no model path.
There is no telemetry, no crash reporting, no update check, and no licence
check. See [SECURITY.md](../SECURITY.md).

## 4. Controls

| Control | Where | Notes |
|---|---|---|
| Loopback-only binding | `src/xray/api/app.py` | No `0.0.0.0` option |
| Bearer auth on `/api/*` | `--token` / `XRAY_API_TOKEN` | Opt-in; constant-time compare; token kept in `sessionStorage`, never `localStorage` |
| Mandatory MCP HTTP token | `src/xray/mcp/auth.py` | The HTTP transport refuses to start without a token; the guard is attached by the server builder |
| Path containment | `src/xray/paths.py` | Every reader resolves through `resolve_within`; a symlink cannot escape the tree |
| Atomic `graph.db` write | `src/xray/graph/store.py` | Built in a temporary file and moved with `os.replace`; a planted symlink is replaced, not followed |
| Snapshot and evidence signatures | `--signing-key` | HMAC-SHA256 or Ed25519 sidecars; missing, malformed, or mismatched signatures fail closed |
| Audit trail | `--audit-log` / `XRAY_AUDIT_LOG` | Opt-in JSONL; one line per API request or MCP tool call; 12-character token fingerprint, never the token or source |
| Retention | `xray audit prune --log <file> --keep-days <n>` | Explicit atomic rewrite; unparsable lines preserved |
| Response caps | `/api/*` list endpoints | 500 rows default, 1000 maximum, `X-Total-Count` and `Link` pagination |
| Timeouts | `javac` and JUnit gates | A hung child process fails the gate instead of hanging it |
| Deterministic output | Whole pipeline | No model call, no network, same input gives the same bytes |

## 5. Supply chain

| Item | Evidence |
|---|---|
| Python dependencies | `requirements.lock` — 765 `--hash=sha256:` entries |
| SBOM | `sbom.json` — CycloneDX 1.6, 45 components, each with a hashed external reference |
| Wheel and sdist | Built by CI on a tag; `twine check --strict`; both attached to the `v1.0.0` release |
| Build provenance | GitHub-signed attestation for the wheel and sdist; verify with `gh attestation verify <file> --repo 1this-dc/Legacy-code-modernization` |
| Container image | `ghcr.io/1this-dc/legacy-code-modernization:1.0.0`, OCI index digest `sha256:01cd2bc0054712ba01766734b49c2ac632560cf7506cd4fe0796b624e33a9558`; built from the tagged commit, run once in CI before the push |
| Pinned build tools | setuptools 84.2.1, Maven 3.9.9, JUnit console 1.10.2, with hashes or checksums in the README |
| Python versions | 3.11, 3.12, 3.13 on hosted Ubuntu |

The CI workflows are in `.github/workflows/`. The release workflow is
[`release.yml`](../.github/workflows/release.yml).

## 6. Security review

| Item | Result |
|---|---|
| Method | Local model `qwen3.5:9b` through Ollama, run by `scripts/local_security_audit.py`; findings triaged by hand |
| Scope | 26 source files, including the parser, interpreter, emitter, API, MCP, signing, and paths |
| Result | 69 claims raised; 0 confirmed; 12 Critical, 46 High, 11 Medium claims rejected after triage |
| Record | `docs/security/local-audit.json` with the model, date, triage, and a SHA-256 for every audited file |
| Release gate | `scripts/check_audit_record.py` fails on a missing, untriaged, stale, or High/Critical record |
| Third-party audit | None. The gstack `/cso` audit was not run and no `/cso` result is claimed. |

A reviewer should read this as a recorded local review with manual triage, not
as an independent penetration test. The record is honest about that.

## 7. Deployment options

1. **Package index:** `pip install` from
   `https://1this-dc.github.io/Legacy-code-modernization/simple/` with PyPI as
   the extra index for dependencies.
2. **Container:** `docker pull ghcr.io/1this-dc/legacy-code-modernization:1.0.0`.
3. **Air-gapped:** on a connected staging host, build a wheelhouse with
   `pip download --require-hashes -r requirements.lock -d wheelhouse`, then put
   the released `cobol_xray-1.0.0-py3-none-any.whl` in the same directory. Copy
   the wheelhouse to the isolated host and run three commands:
   `pip install --no-index --find-links wheelhouse --require-hashes -r
   requirements.lock`, then `pip install --no-index --no-deps
   wheelhouse/cobol_xray-1.0.0-py3-none-any.whl`, then `xray --version`.
   The exact copy-paste block is in the README.
4. **Source checkout:** `pip install .` with a local Python 3.11+ and JDK 21.

There is no licence key and no activation. The container runs as a non-root
user and its default command is `xray demo`.

## 8. Data handling and retention

- The vendor receives no customer source as part of a licence. The software runs
  on the customer's machines.
- If a customer sends a sample for support, it is used only for the reported
  issue and deleted when the issue closes. Ask for a synthetic reproducer first.
- GitHub hosts the release files, the package index, and the container image.
  Those services see download metadata, not the customer's source.
- There are no subprocessors in the runtime path.
- Snapshots, evidence, signatures, and audit logs are written only to paths the
  operator chooses.
- The audit trail never contains the token, the COBOL source, the ruleset, or
  the evidence text.

## 9. Questionnaire: short answers

**Is customer data encrypted in transit?** There is no transit. The dashboard is
loopback-only. If a reviewer exposes it through a proxy, TLS is the proxy's job.

**Is data encrypted at rest?** The product writes plain files. Disk encryption is
the host's control. Signatures detect tampering but do not encrypt.

**Where is data stored?** In the output directory the operator passes on the
command line.

**What is the retention period?** The product keeps nothing by default beyond
the output directory. The audit trail is opt-in and pruned with
`xray audit prune`.

**Who can access the data?** The operating-system user who runs the command.
The API token adds a second check for `/api/*`.

**Is there an admin account?** No. There are no accounts.

**Do you use subprocessors?** None in the runtime path. GitHub provides
distribution.

**How do you handle vulnerabilities?** See [SECURITY.md](../SECURITY.md):
acknowledgement within 3 business days, triage within 10, credit on request.

**Is there an independent audit?** No. There is a recorded local-model review
with manual triage, and the release gate refuses a stale or confirmed
High/Critical record.

**What is the licence?** Apache-2.0. `NOTICE` lists the bundled components. The
software is provided without warranty, as the licence states.

**What are the known limits?** CICS is out of scope. DB2, JCL, VSAM/QSAM, and
GDG are inventory-level. File I/O is modeled, not backed by real files. The
generated service has no business controllers and no database or messaging
wiring. Two fixture corpora are not estate-scale evidence. The full list is in
[BUYER_GUIDE.md](BUYER_GUIDE.md#what-it-does-not-do).

## 10. What to hand a reviewer

- This page.
- [SECURITY.md](../SECURITY.md), [BUYER_GUIDE.md](BUYER_GUIDE.md), and
  [AUDIT_SCORECARD.md](AUDIT_SCORECARD.md).
- `docs/security/local-audit.json` and the dated reports under `docs/`.
- `sbom.json`, `requirements.lock`, and the `LICENSE` and `NOTICE` files.
- The `v1.0.0` release page, with the wheel, sdist, and attestation.
- The image digest above.

A reviewer who wants to run the tool can use
[TRIAL_IN_A_DAY.md](TRIAL_IN_A_DAY.md). No vendor access is needed.
