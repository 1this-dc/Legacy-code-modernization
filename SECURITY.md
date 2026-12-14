# Security Policy

COBOL X-Ray parses customer COBOL source and emits Java. It runs on the
analyst's machine and is offline by design. This file covers how to report a
vulnerability and exactly what the process is allowed to talk to.

## Reporting a vulnerability

Email **skib6279@gmail.com**.

Please include:

- the version (`xray` wheel version or commit SHA) and platform,
- what you expected and what happened,
- reproduction steps, a sample input or a proof of concept,
- whether you intend to disclose publicly, and on what timeline.

Do not open a public issue for a suspected vulnerability, and do not attach
customer COBOL to a report — a reduced synthetic reproducer is enough.

We aim to acknowledge within 3 business days and to give a triage decision
within 10. Reporters who want credit get it in the release notes once a fix
ships.

## Supported versions

| Version | Supported |
|---|---|
| 1.0.x | yes |
| 0.3.x | best effort; no backports |
| < 0.3 | no |

Fixes land on the default branch and in the next patch release of the current
line. Older lines receive no backports. The support plans and response targets
are in [SUPPORT.md](SUPPORT.md).

## Network boundary

**The only code path in the package that opens a network connection is the
optional LLM gateway, `src/xray/llm/gateway.py`.** It talks to a local Ollama
endpoint (`http://127.0.0.1:11434` by default), and its constructor rejects any
base URL that is not `http://127.0.0.1` or `http://localhost`, so it cannot be
pointed at a remote host.

Everything else is fully offline:

- `xray analyze`, `xray harness emit`, `xray harness verify` and
  `xray generate` make **no outbound connection at all**.
- `scripts/e2e.py --engine maven` and `--engine junit` execute the generated
  suites against a seeded local Maven repository and a local JUnit jar; they
  download nothing.
- The Tier-B oracle (`scripts/tier_b_oracle.py`) shells out to a local `cobc`.
- `xray serve` binds `127.0.0.1` only.
- `xray-mcp` defaults to stdio transport, and its `streamable-http` mode
  refuses a non-loopback host **and** a missing bearer token: the HTTP listener
  cannot start without `--token` / `XRAY_MCP_TOKEN`, and every request must
  present it. The guard is attached by the server builder, so an embedded HTTP
  host gets the same protection and an app build without a token fails. The
  stdio transport inherits the spawning operator's privileges and therefore
  needs no token.

The single caller is the MCP `refactor_module` tool with `llm="local"`, which
constructs `OllamaGateway()` for javadoc suggestions; it is off by default
(`llm="off"`). The CLI has no LLM path at all: `xray generate` passes
`gateway=None` unconditionally, so the whole command line is offline by
construction. A failed gateway call raises `LLMUnavailable`; it never falls back
to a remote service.

## Security audit

The project does not use a hosted audit service or an Anthropic credential.
The audit runs on the operator machine with the strongest local Ollama model
(`qwen3.5:9b` by default) through `scripts/local_security_audit.py`. Its
findings are triaged by hand; the result, the model and a SHA-256 for every
audited file are stored in `docs/security/local-audit.json`. A release tag
runs `scripts/check_audit_record.py`, which fails when the record is missing,
untriaged, or does not match the files in the tagged tree. The gstack `/cso`
audit is not run, so no `/cso` result is claimed.

## Data handling

- Analysis runs in-process on the input tree. The snapshot embeds the parsed
  source so a result can be regenerated after the original COBOL tree is gone.
- There is no telemetry and no crash reporting; nothing leaves the machine.
- Snapshots, evidence packs and signatures are written only to the output
  directory passed on the command line.
- The API bearer token (`--token` / `XRAY_API_TOKEN`) is held in process memory
  and kept in `sessionStorage` by the dashboard, not `localStorage`.
- When `--audit-log` / `XRAY_AUDIT_LOG` is configured, each API request and MCP
  tool call appends one JSON line: UTC timestamp, route or tool, status,
  outcome and a 12-character SHA-256 fingerprint of the token. The trail never
  contains the token, the COBOL source, the ruleset or the evidence text.
  Retention is explicit: `xray audit prune --log <file> --keep-days <n>`
  rewrites the file atomically and preserves unparsable lines rather than
  destroying records it does not understand.

## Scope

In scope: the parser, interpreter, Java emitter and generated Java, the HTTP API
and dashboard, the MCP server, snapshot and evidence signature verification, and
the wheel packaging.

Out of scope: findings that require a compromised host, and the behaviour of any
third-party service you choose to point the loopback gateway at.
