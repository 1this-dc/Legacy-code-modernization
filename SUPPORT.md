# Support policy

This policy covers COBOL X-Ray `1.0.x`. It applies from 14 December 2026.

## Plans

| Plan | Channel | Response target | Hours |
|---|---|---|---|
| Open source (free) | GitHub issues | Best effort, no promise | — |
| Assessment | Email to the named engineer | Severity 1: 4 business hours; others: 1 business day | Mon–Fri, 09:00–17:00 CET |
| Enterprise | Email and scheduled call | Severity 1: 30 minutes, 24×7; others: 4 business hours | 24×7 for severity 1; business hours otherwise |

A **response** is an acknowledgement from a person who can work the problem. It
is not a fix. Fix times depend on the defect and are not promised.

The enterprise support schedule is part of the
[Enterprise Subscription Agreement](docs/legal/ENTERPRISE_LICENCE.md) and the
[Order Form](docs/legal/ORDER_FORM.md). The assessment plan is part of the
[Pilot Agreement](docs/legal/PILOT_AGREEMENT.md).

## Severity

| Severity | Definition | Examples |
|---|---|---|
| 1 | The product cannot run, or a released gate gives a wrong pass/fail result, and no workaround exists | `xray demo` crashes on a supported platform; `harness verify` reports success when a suite failed |
| 2 | A core command fails or gives a wrong result, and a workaround exists | A supported COBOL construct is misparsed; the dashboard does not load a valid snapshot |
| 3 | A non-core defect or a documentation error | A confusing message; a broken link; a wrong flag description |
| 4 | A question, a request, or an enhancement | "How do I sign a snapshot?"; "Can you add a report?" |

Severity is set by agreement at intake. If we disagree, we start at the higher
severity and review it within one business day.

## What support covers

- Installation from the wheel, the sdist, the index, or the container image.
- The command line and the documented environment variables.
- Defects in the parser, interpreter, Java emitter, harness, API, dashboard, and
  MCP server.
- Security questions about the documented boundary.
- Upgrade help within the 1.x line.
- Reproducing a defect from a reduced, non-confidential sample.

## What support does not cover

- Writing or fixing the customer's COBOL.
- Migrating CICS, DB2, JCL, or VSAM. These are out of scope in the product.
- Debugging the customer's Maven, JDK, network, or database.
- Third-party tools, including Ollama models other than the pinned audit model.
- Custom features, unless they are scoped and priced separately.
- A hosted service. There is no hosted service.

## How to report a defect

Send one message per issue. Include:

1. `xray --version`, the operating system, and the Python version.
2. The exact command, with secrets removed.
3. The snapshot digest (`SHA256` file or the `analyze` output).
4. The full error text or the last 50 lines of the log.
5. A reduced reproducer if the issue depends on source. Do not send customer
   COBOL. A synthetic program that shows the same construct is enough.
6. What you expected and what happened.

For a severity 1 issue, put `S1` in the subject line. For enterprise, also call
the 24×7 escalation number named in the order form. The order form must name that
person and number before the first severity 1 event.

## Security reports

Do not use the support channel for a suspected vulnerability. Follow
[SECURITY.md](SECURITY.md). The target is an acknowledgement within 3 business
days and a triage decision within 10.

## Versions

| Version | Support |
|---|---|
| 1.0.x | Full support; fixes land in the next patch release |
| 0.3.x and older | Best effort only; no backports |
| Pre-1.0 tags | Not supported |

The 1.x line freezes the command line, the snapshot schema, and the generated
project layout. A breaking change needs a major version. Every release keeps its
wheel and sdist on the GitHub release, and the package index keeps older
versions installable.

## Escalation

1. Reply on the same thread with the new evidence.
2. Ask for the named engineer to escalate to the maintainer.
3. For enterprise, ask for the success architect. If the issue is still open
   after two business days at severity 1, it goes to the maintainer directly.

## Status and changes

This policy may change for a future major version. The version that applies is
the one published with the release the customer runs. Material changes are
listed in [CHANGELOG.md](CHANGELOG.md).

## Contact

- Support: `skib6279@gmail.com` with the subject `X-Ray support`.
- Security: see [SECURITY.md](SECURITY.md).
- Sales and pilots: see [COMMERCIAL.md](docs/COMMERCIAL.md).
