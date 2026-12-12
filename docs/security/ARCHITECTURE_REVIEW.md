# X-Ray — Architectural Security Review

**Review ID:** XR-SEC-2026-11  
**Date:** 28 November 2026  
**Target:** air-gapped, single-tenant on-premise deployment inside a Tier-1 bank  
**Scope:** deployment model, runtime egress, isolation, encryption boundary, identity, audit, and model-assisted code generation  
**Source snapshot:** working tree, no commit baseline (repository has no commits)

---

## CSO status: NOT ASSESSED

The `cso` skill requires its trusted launcher at
`~/.claude/skills/gstack/bin/gstack-cso-launcher[.exe]`. The launcher and its
directory are absent on this host. The skill's contract is explicit: when the
helper is unavailable, report **not assessed** with the install prerequisite
and do not substitute another review under the CSO label.

Therefore:

- **No CSO run exists. No CSO coverage, scanner result, reproduction, or
  assurance label is claimed.**
- No Docker, scanner, runtime harness, or target application was executed.
- This document is a separate **manual architectural review** (`sequential
  challenge; independent agent unavailable`), performed by reading the source
  and tests. It is evidence-led but not a CSO report.
- Installing the gstack distribution and running `/cso --doctor` is the
  prerequisite for a real CSO assessment.
- The 12 Dec 2026 local-model audit (`docs/SECURITY_AUDIT_2026-12-12.md`) is a
  separate screening pass. It does not change this section.

---

## 1. Assumptions and threat model

The review assumes the following bank-controlled deployment:

1. One appliance VM or physical host per tenant; no shared control plane,
   shared database, or cross-tenant service.
2. The host runs one X-Ray service account. Bank administrators are the only
   local users; interactive shell access is break-glass and audited.
3. The host has no route to the public internet. A default-deny egress policy
   permits only the bank's SIEM collector and the internal package mirror
   during maintenance windows.
4. The bank terminates TLS 1.3 with mutual authentication at an identity-aware
   ingress. The appliance itself listens only on loopback.
5. COBOL source, copybooks, JCL, snapshots, generated Java, and model
   proposals are bank-confidential. The vendor has no remote access.
6. The optional local model (Ollama) is installed from bank-approved media and
   is not required for any conversion.

**Attacker classes considered:** local unprivileged user or process on the
appliance; compromised build artifact or snapshot; malicious or careless
insider supplying COBOL source; malicious model output consumed by an
LLM-driven client; supply-chain compromise of Python or Maven dependencies.
Remote unauthenticated attackers are out of scope **only if** the network and
ingress controls above are actually enforced.

---

## 2. Assets and trust boundaries

| Asset | Location | Sensitivity |
|---|---|---|
| COBOL source, copybooks, JCL | bank workspace, read-only mount | confidential |
| `snapshot.json` (IR, graph, rules, line citations) | `build/snap/` | confidential |
| Generated Java and JUnit | `build/java/` | confidential |
| Model proposals (`.md`) | `build/java/proposals/` | confidential, untrusted |
| Access and tool logs | stdout, bank collector | audit evidence |
| Model weights | local Ollama store | bank-approved artifact |

Boundaries:

- **B1** bank user / service client → ingress (SAML, mTLS)
- **B2** ingress → appliance loopback (plaintext HTTP, same host)
- **B3** appliance → optional Ollama (loopback HTTP)
- **B4** appliance → local disk / encrypted volume
- **B5** appliance → SIEM collector (bank pull; no application egress)
- **B6** offline build chain → wheels, Maven mirror, signed release media

---

## 3. Method and limitations

Evidence was collected by reading the implementation and its security tests:

- HTTP surface: `src/xray/api/app.py`, `src/xray/cli.py`
- MCP surface: `src/xray/mcp/{server,__main__,loader,service}.py`
- Model path: `src/xray/llm/{gateway,guard}.py`,
  `src/xray/codegen/java_emitter.py`, `src/xray/graph/rules.py`
- COBOL ingestion: `src/xray/cobol/preprocess.py`
- Security tests: `tests/security/test_safety.py`
- Packaging and dependencies: `pyproject.toml`, `package.json`,
  `scripts/pitch/render_broll.sh`

Limitations: no dynamic testing, no TLS or IdP integration, no dependency CVE
scan, no SBOM verification, no fuzzing, no independent reviewer, and no CSO
helper. Findings are static and should be re-tested at deployment.

---

## 4. Findings

Severity reflects the Tier-1, multi-user assumption above. Confidence is
**high** where a code path was read end-to-end; **medium** where exploitation
depends on a stated precondition. All findings are supported by inspected
code; none is a hypothesis.

| ID | Finding | Severity | Confidence | Boundary |
|---|---|---|---|---|
| SEC-01 | Local API and MCP surfaces are unauthenticated | High | High | B2 |
| SEC-02 | No native RBAC/SSO; MCP tool-level policy cannot be expressed at L7 | High | High | B1/B2 |
| SEC-03 | No immutable, attributable audit events | High | High | B5 |
| SEC-04 | Appliance does not terminate TLS/mTLS; plaintext loopback only | Medium | High | B2 |
| SEC-05 | COBOL string literals can carry prompt injection into model proposals | Medium | Medium | B3 |
| SEC-06 | Unbounded model response and proposal size | Medium | High | B3/B4 |
| SEC-07 | Runtime dependencies unpinned; no lock, hashes, or SBOM | Medium | High | B6 |
| SEC-08 | Snapshot not integrity-checked; API trusts paths from it | Medium | High | B4 |
| SEC-09 | No application-level retention or purge control | Medium | High | B4 |
| SEC-10 | No rate or response-size limits on the dashboard API | Low | High | B2 |
| SEC-11 | CSP relies on `style-src 'unsafe-inline'` | Low | High | B2 |
| SEC-12 | Marketing B-roll tooling in the repository calls an external service | Info | High | B6 |

### SEC-01 — Local API and MCP surfaces are unauthenticated

**Evidence.** `cli.py:66-71` binds `uvicorn` to `127.0.0.1:8000` with
`log_level="info"` and no auth dependency. `api/app.py:55-123` exposes
`/`, `/healthz`, `/api/overview`, `/api/graph`, `/api/equivalence`,
`/api/programs`, and `/api/programs/{name}` without a principal check.
`mcp/__main__.py:38-43` correctly refuses a non-loopback bind, but
`mcp/server.py:47-72` registers all four tools unconditionally and passes no
auth to `FastMCP`. The MCP SDK's DNS-rebinding protection defaults are active
(`allowed_hosts` and `allowed_origins` restricted to loopback), which blocks a
browser-origin attack but not a local process.

**Attack.** A local unprivileged user, a compromised sidecar, or a second
tenant process on the same host opens `http://127.0.0.1:8000/api/programs` and
reads every program, or speaks JSON-RPC to `127.0.0.1:8765/mcp` and invokes
`refactor_to_spring_boot` or `generate_equivalence_tests` against any module
under the workspace root. No credential is required, and the request cannot be
attributed to a person.

**Impact.** Full confidentiality loss for the in-scope estate; integrity
impact on generated outputs under the workspace; no non-repudiation.

**Existing mitigation.** Loopback binding, single-host deployment, MCP
DNS-rebinding defaults, `server_header=False`, and the option to run the
service under a dedicated OS account. These reduce exposure but do not
authorize callers.

**Recommendation.** Make the loopback trust boundary explicit and enforced:

1. Run under a dedicated service account; deny interactive login; set
   `0700` on the workspace and `0600` on artifacts.
2. Host firewall: accept `8000/8765` only from the ingress sidecar UID or a
   loopback-only proxy; reject all other local users with an nftables
   `skuid` rule where the platform supports it.
3. Add a bearer token or mTLS client identity verified by the app, with the
   token delivered by the ingress, not stored in the repository.
4. Prefer a Unix domain socket over TCP for the API and MCP when the client
   supports it.
5. Split read and write MCP tools into separate processes (see SEC-02).

*Conditional severity:* Medium if the host is a genuinely single-user,
single-purpose VM with no other local processes and full disk encryption.

### SEC-02 — No native RBAC/SSO; MCP tool policy is opaque at L7

**Evidence.** There is no authentication or authorization module in
`src/xray/api` or `src/xray/mcp`; a repository-wide search for
`Authorization`, `Depends`, `session`, `cookie`, `CORS`, `oauth`, `saml`, and
`rbac` returns only the security-header middleware. `mcp/server.py` registers
`analyze_cobol_module`, `extract_financial_rules`,
`generate_equivalence_tests`, and `refactor_to_spring_boot` for every caller.
`stateless_http=True` and `json_response=True` mean the tool name is inside the
JSON-RPC body, not the URL path.

**Attack.** Any principal admitted by the ingress can invoke the write tools,
including an analyst who should only read. A path-based ingress rule cannot
distinguish `analyze_cobol_module` from `refactor_to_spring_boot` because both
arrive as `POST /mcp`. Role separation therefore collapses to "can reach the
app", which violates least privilege for a Tier-1 change-controlled estate.

**Impact.** Unauthorized generation or modification of artifacts; inability to
evidence least privilege to auditors; no basis for per-role audit attribution.

**Recommendation.** Two layers:

1. **Ingress:** SAML/OIDC at the bank IdP, mTLS for service clients, group-to-
   role mapping, and a signed principal header (`X-Xray-Principal`,
   `X-Xray-Roles`) that the app verifies (short-lived JWT with `iss`, `aud`,
   `exp`, `nbf`; never trust an unverified header).
2. **App:** enforce scopes per route and per tool. Add a `--allow-tools`
   allowlist and build separate read-only and generator MCP instances on
   different ports. Deploy the read-only instance for analysts and the
   generator instance only for the change role. Deny by default.
3. Document that path-only ingress policy is insufficient for MCP; the bank's
   API gateway must parse the JSON-RPC method or route to distinct listeners.

### SEC-03 — No immutable, attributable audit events

**Evidence.** No audit module or structured logger exists. `uvicorn` emits
access logs at `log_level="info"`; MCP tool invocations, principals, module
hashes, refusal codes, and output digests are not logged. The only durable
record is the bank's capture of stdout, if configured.

**Attack.** An insider reads a program or generates a service, and the bank
cannot reconstruct who did it, which module was touched, or whether the
operation was refused. A log deleted or altered on the host cannot be detected
because there is no hash chain or remote copy.

**Impact.** Fails auditability and incident-response expectations for source
code access; undermines segregation of duties and non-repudiation.

**Recommendation.** Emit one JSON object per event to stdout, with a
monotonic sequence and `prev_hash`; ship immediately to the bank's WORM/SIEM
sink (S3 Object Lock, immutable index, or equivalent). Minimum schema:
`event_id`, `ts` (RFC 3339, UTC), `request_id`, `principal`, `roles`,
`action`, `tool`, `module_path`, `module_sha256`, `result`,
`refusal_code`, `output_sha256`, `prev_hash`. Never log source content or
secrets. Retain per bank policy (7 years suggested), restrict read access,
and alert on gaps or chain breaks.

### SEC-04 — TLS/mTLS is terminated outside the appliance

**Evidence.** `uvicorn.run` is called without `ssl_keyfile`/`ssl_certfile`;
the dashboard is plain HTTP on loopback. There is no HSTS header and no
client-certificate handling. The CSP restricts `connect-src` to `'self'`,
which is appropriate for the local page.

**Attack.** If an operator binds the service to a routable interface (the CLI
hard-codes `127.0.0.1`, but a custom launcher or container port mapping can
override it), source and generated Java cross the network in cleartext. If the
ingress is misconfigured to TLS 1.2 or optional mTLS, the "TLS 1.3 / mTLS"
claim is false even though the app is unchanged.

**Impact.** Confidentiality and integrity of source in transit; spoofed
clients; compliance failure.

**Recommendation.** Treat ingress as a mandatory, verified component:
TLS 1.3 only (`TLS_AES_256_GCM_SHA384`,
`TLS_CHACHA20_POLY1305_SHA256`), mTLS with a bank-internal CA, HSTS, no HTTP
listener, and a network policy that denies direct access to `8000/8765`.
Verify at deployment with `ss -ltnp` and an external TLS scan. Keep the app on
loopback; do not add ad-hoc TLS termination inside the app.

### SEC-05 — COBOL string literals can carry prompt injection

**Evidence.** Fixed-format comment lines are dropped before parsing:
`preprocess.py:72-76` reads the indicator column and `continue`s for `*` or
`/`. The injection test at `tests/security/test_safety.py:97-120` proves a
comment cannot alter extracted rules or reach a gateway. However,
`rules.py:51-62` renders a `str` AST node as `'literal'`, and
`java_emitter.py:208` sends `rule.statement` to the model. `guard.py:22-31`
allows only `name`, `javadoc`, and `structure` kinds and rejects arithmetic
and control-flow tokens, but it does **not** reject instruction text, HTML,
Markdown fences, or `*/`. `java_emitter.py:211-215` writes the raw proposal to
a `.md` file, and the MCP result returns generated files to the caller.

**Attack.** A source author places an instruction inside a string literal in a
`COMPUTE` (the parser accepts it even though a compiler would reject the
numeric expression). With `llm="local"`, the statement is embedded in the
prompt. The model returns instruction-shaped prose; the appliance writes it as
a proposal, and an LLM-driven client that consumes MCP output may treat it as
guidance. No Java arithmetic is affected because proposals are not compiled.

**Impact.** Indirect prompt injection into an agent workflow; potential
misdirection or data exfiltration if the consuming agent has other tools;
integrity of documentation. Not code execution in the appliance.

**Recommendation.** Send only the minimum context: target name, scale,
`rounded` flag, and operator kind — never raw literals. If a literal is
required for naming, strip it or replace it with `⟨literal⟩`. Cap prompt and
proposal length. Escape Markdown and reject `*/`, backticks, HTML tags, and
imperative-instruction patterns in proposals. Label proposals as untrusted in
the MCP response and never auto-merge them into Java. Keep the model off by
default (it already is for the CLI: `cli.py:53` passes `gateway=None`).

### SEC-06 — Unbounded model response and proposal size

**Evidence.** `gateway.py:44-47` calls `response.read()` with no byte cap;
`Proposal.text` is the raw model response. `java_emitter.py:211` writes it
without a length check, and MCP serializes generated files into its result.

**Attack.** A compromised or misconfigured local model returns a multi-
gigabyte response, filling the workspace volume or exhausting the MCP client.
A malicious model can also return a proposal that is expensive to render.

**Impact.** Denial of service; disk exhaustion; oversized audit/response
payloads.

**Recommendation.** `response.read(MAX_BYTES + 1)`, reject over 64 KiB,
enforce a total proposal budget per run, cap MCP response size, and keep the
existing 120-second timeout. Add a test with a stub gateway returning an
oversized proposal.

### SEC-07 — Runtime dependencies are unpinned; no SBOM

**Evidence.** `pyproject.toml:6` declares `dependencies = []`, while the
runtime imports FastAPI, Starlette, Uvicorn, Jinja2, and optionally `mcp`.
There is no lock file, hash pin, or SBOM. `package.json` lists frontend build
dependencies only; runtime JavaScript is vendored. Generated `pom.xml` files
reference Maven Central schema locations and will resolve Spring/JUnit
artifacts from a repository at build time.

**Attack.** A compromised or drifting package is installed from the mirror;
two installs of the "same" release differ; the bank cannot verify what is
running. A build without an internal Maven mirror attempts external egress.

**Impact.** Supply-chain compromise and non-reproducible deployments; air-gap
violation during build.

**Recommendation.** Publish a hash-pinned wheelhouse and `requirements.lock`
(SHA-256), install with `pip install --no-index --find-links` and
`--require-hashes`, generate a CycloneDX SBOM at release, sign the release
manifest, and require a bank Maven mirror in `settings.xml`. Pin the `mcp`
extra and record its transitive closure.

### SEC-08 — Snapshot is trusted; API trusts paths from it

**Evidence.** `api/app.py:22` loads `snapshot.json` without a signature or
schema check. `api/app.py:114` builds `root / "cobol" / entry["file"]`, where
both `root` and `entry["file"]` come from the snapshot; there is no
`resolve()`/`is_relative_to` containment check. The Java path similarly uses
`entry["name"]`.

**Attack.** A local user who can write `build/snap/snapshot.json` (same
service account, compromised pipeline, or writable mount) sets `root` to `/`
and `entry["file"]` to a sensitive relative path, then requests
`/api/programs/<name>` and receives the file. This is local-only unless the
snapshot supply chain is compromised.

**Impact.** Local file disclosure with the service account's privileges;
integrity of the dashboard's provenance claims.

**Recommendation.** Sign snapshots (HMAC with a bank-held key) and verify at
startup; validate a strict schema; resolve every path and require it to be
under the configured source root; reject absolute paths and `..`; mount the
snapshot read-only. Add a regression test with a tampered snapshot.

### SEC-09 — No application-level retention or purge control

**Evidence.** `pipeline.analyze` and `pipeline.generate` write snapshots and
Java to caller-supplied paths. There is no TTL, purge command, crypto-erase, or
retention metadata. `build/` is git-ignored but persists on disk.

**Impact.** Source and derived artifacts can outlive the engagement, contrary
to a literal "zero retention" reading. The vendor retains nothing, but the
appliance does.

**Recommendation.** Define lifecycle explicitly: temporary workspace on
`tmpfs` or an encrypted volume, a documented `xray purge` that removes
snapshots, Java, proposals, and caches, and a bank-owned retention schedule.
For decommissioning, crypto-erase the volume key. State "zero vendor-side
retention; bank-controlled local retention" in contracts and the whitepaper.

### SEC-10 — No rate or response-size limits on the dashboard API

**Evidence.** `api/app.py` has no limiter, pagination, or response cap. The
full snapshot is loaded at startup; `/api/programs/{name}` reads the full
COBOL and Java source per request.

**Impact.** A local user can exhaust memory or CPU; a very large estate makes
the dashboard slow.

**Recommendation.** Cap response sizes, paginate program lists, cache parsed
entries, and apply ingress rate limits. This is local-only and lower priority
than SEC-01.

### SEC-11 — CSP relies on inline styles

**Evidence.** `api/app.py:43-50` sets `style-src 'self' 'unsafe-inline'` and
`script-src 'self'`. The comment explains that Cytoscape sets element styles
through the CSSOM. `object-src` is covered by `default-src 'self'` but not
explicitly denied.

**Impact.** If an HTML injection is ever found, CSS injection is possible;
script execution remains blocked by `script-src 'self'`. Defense-in-depth
only.

**Recommendation.** Keep the CSP; add `object-src 'none'`, consider a
style nonce or hash if Cytoscape permits, and set HSTS at the ingress.

### SEC-12 — Marketing B-roll tooling calls an external service

**Evidence.** `scripts/pitch/render_broll.sh:22` invokes `belt app run` for
Google Veo and Kling; `docs/pitch/VIDEO_45S.md` documents the same. These are
not imported by the appliance, but the repository has no release manifest that
excludes them.

**Impact.** If the full repository is copied into the air-gapped image and an
operator runs the script, the zero-egress property is broken by an
out-of-band action.

**Recommendation.** Build the release from an explicit allowlist (`src/`,
`pyproject.toml`, runtime assets, security docs). Exclude `scripts/pitch`,
`docs/pitch`, `node_modules`, `.tools`, and build caches. Add a CI test that
scans the shipped tree for external URLs and for `belt`/`curl`/`wget`
invocations, and keep the network policy as the final control.

---

## 5. Controls verified in the current code

| Control | Evidence | Assessment |
|---|---|---|
| Loopback-only dashboard | `cli.py:66-71` hard-codes `127.0.0.1` | Implemented |
| MCP non-loopback refusal | `mcp/__main__.py:38-43` exits 2 | Implemented |
| MCP DNS-rebinding protection | SDK defaults restrict hosts/origins to loopback | Implemented |
| Path containment for MCP input | `mcp/loader.py:85-121` resolve + parent check | Implemented |
| Size caps | 2 MiB module, 16 MiB log (`loader.py:24,270`) | Implemented |
| COPY traversal blocked | `tests/security/test_safety.py:22-49` | Tested |
| COBOL comments excluded from IR | `preprocess.py:72-76`; test at line 97 | Tested |
| Comment cannot reach gateway | `tests/security/test_safety.py:107-120` | Tested |
| Deterministic arithmetic | emitter owns `BigDecimal`; guard rejects arithmetic | Implemented |
| Model optional and loopback-only | `gateway.py:34-37`; CLI passes `None` | Implemented |
| Security headers | `app.py:34-50`; test at line 143 | Tested |
| No external asset references | static/template scan; fonts and Cytoscape vendored | Verified statically |
| No telemetry/analytics code | repository scan | Verified statically |
| No obvious credentials | `tests/security/test_safety.py:171-196` | Tested |

---

## 6. Coverage and gaps

**Covered:** static review of the HTTP and MCP surfaces, path handling,
COBOL ingestion, prompt construction, output guard, model gateway, security
headers, dependency declarations, packaging, and the existing security tests.

**Not covered:** dynamic exploitation, TLS/IdP integration, audit pipeline,
container/VM hardening, OS-level controls, secrets management, backup and
recovery, dependency CVE analysis, fuzzing, and independent review. No CSO
run exists (see the status at the top).

**Residual risk after the recommended controls:** prompt injection cannot be
eliminated while a model reads attacker-influenced text; the architectural
answer is to keep the model out of the code path and treat proposals as
untrusted. Local unauthenticated access is eliminated only by OS/network
policy or app authentication; loopback alone is not an authorization boundary.

---

## 7. Priority remediation

| Order | Action | Addresses | Target |
|---:|---|---|---|
| 1 | Dedicated service account, `0700` workspace, loopback firewall, token or mTLS | SEC-01, SEC-04 | before pilot |
| 2 | Ingress SSO + mTLS + signed principal; split read/write MCP instances | SEC-02 | before pilot |
| 3 | Structured audit events to WORM; hash chain; retention | SEC-03 | before production |
| 4 | Remove literals from prompts; cap proposal size; label proposals untrusted | SEC-05, SEC-06 | next release |
| 5 | Hash-pinned wheelhouse, SBOM, signed release, Maven mirror | SEC-07, SEC-12 | next release |
| 6 | Snapshot signature and path containment | SEC-08 | next release |
| 7 | Purge command and retention runbook | SEC-09 | before production |
| 8 | Response caps, explicit `object-src 'none'` | SEC-10, SEC-11 | hardening |

---

## 8. Evidence index

- `src/xray/cli.py:66-71` — loopback bind, no auth
- `src/xray/api/app.py:22,34-50,55-123` — snapshot load, headers, routes
- `src/xray/mcp/__main__.py:38-43` — non-loopback refusal
- `src/xray/mcp/server.py:47-72` — FastMCP construction, all tools
- `src/xray/mcp/loader.py:24,85-121,270` — containment and caps
- `src/xray/cobol/preprocess.py:72-76` — comment indicator handling
- `src/xray/graph/rules.py:51-62` — string literal in rule statement
- `src/xray/codegen/java_emitter.py:202-215` — prompt and proposal write
- `src/xray/llm/gateway.py:34-47` — loopback check, unbounded read
- `src/xray/llm/guard.py:12-31` — output allowlist
- `pyproject.toml:6-10` — dependency declarations
- `tests/security/test_safety.py` — traversal, injection, headers, secrets
- `scripts/pitch/render_broll.sh:22` — external B-roll call

---

*This review is a point-in-time manual assessment. It is not a CSO run, a
penetration test, a SOC 2 report, or a certification. Re-test after any change
to the HTTP/MCP surface, the model path, or the deployment topology.*
