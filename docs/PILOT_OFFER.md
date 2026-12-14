# Codebase X-Ray Assessment

**A fixed-fee, 90-day answer to one question: which part of this estate can move,
in what order, and what will it cost?**

Price: **$150,000**, fixed. 100% credited against the first annual enterprise
licence. No production changes. No data migration. The artifacts are yours when
the fee is paid.

This is a one-page offer. The binding terms are in the signed order form and the
Pilot Agreement. See [legal/PILOT_AGREEMENT.md](legal/PILOT_AGREEMENT.md) and
[legal/ORDER_FORM.md](legal/ORDER_FORM.md).

## The problem this replaces

Most modernization programs start with an architecture deck and a delivery
estimate. Both are guesses until someone has read the estate. The first
eighteen months then buy the proof that should have come first.

This assessment buys the proof first:

- every in-scope program, job, transaction, and DB2 object is indexed;
- two candidate modules are taken end to end, including data contracts and
  rollback;
- the first wave is planned with a named owner and an exit gate;
- the fund/no-fund decision is made on measured evidence.

## The 90 days

| Days | Phase | What happens |
|---|---|---|
| 0–15 | Mobilize | Read-only access, estate inventory, success criteria, security and change-control plan |
| 16–45 | Map | Parse the in-scope source, build the program/copybook/dataset graph, map DB2 lineage |
| 46–70 | Deep dive | Two candidate modules end to end: boundaries, data contracts, seam design, rollback route |
| 71–85 | Model | Wave 1 plan, three-year total cost of ownership, staffing, risk register, licence case |
| 86–90 | Readout | 90-minute executive session, two-page memo, raw artifacts, fund/no-fund recommendation |

## Deliverables

1. **Estate atlas** — a dependency graph of every in-scope program, job,
   transaction, copybook, dataset, and DB2 object.
2. **Module scorecard** — the top 20 candidates ranked by coupling, change
   frequency, criticality, and testability.
3. **DB2 coupling map** — table and program lineage, access paths, transaction
   boundaries, and hot spots.
4. **Strangler sequence** — four waves with entry and exit criteria, rollback
   routes, and named owners.
5. **Target architecture** — Spring Boot, routing, change capture, and
   reconciliation decisions, with the trade-offs written down.
6. **CFO case** — baseline, three-year cost, assessment-to-licence economics,
   and sensitivity to the main assumptions.
7. **Board readout** — the 90-minute session, the two-page memo, and the evidence
   behind both.

Every artifact is delivered as a file. Nothing is held back for a later phase.

## What the customer provides

- A read-only source snapshot and the JCL, taken by the customer.
- The DB2 catalog and DDL, plus access plans where they exist.
- CICS definitions and job schedules, where in scope.
- Six subject-matter experts for two-hour sessions in weeks 2–8.
- One executive sponsor with authority to fund Wave 1.

No production data is required. No write access is requested. If policy forbids
copying source, the assessment runs on the customer's machine under the
customer's supervision; the product is offline by design.

## Acceptance criteria

The assessment is accepted when all of these are true:

- 100% of the agreed in-scope source is indexed, or the gaps are listed with a
  reason.
- The top 20 modules are scored, and two deep dives are delivered.
- The DBA accepts the DB2 continuity design in writing, or records the open
  points.
- The Wave 1 plan names an owner, a date, and an exit gate.
- The readout is delivered and the raw artifacts are handed over.

If a criterion is not met, the fee for that part is refunded or the work is
completed, at the customer's choice. The signed agreement states the exact
remedy.

## Price and credit

| Item | Amount |
|---|---:|
| Assessment fee, fixed | $150,000 |
| Credit against the first annual licence | −$150,000 |
| Year-one enterprise licence after credit | $1,350,000 |
| Annual licence from year two | $1,500,000 |

The [order form](legal/ORDER_FORM.md) carries these terms. The assessment and
the subscription together are $1,500,000 in year one: $150,000 plus $1,350,000.

The credit applies when the licence is signed within 90 days of the Day 90
readout. The assessment fee is not contingent on the licence decision.

## Exclusions

- No production changes, no data migration, and no cutover.
- No CICS, DB2 runtime, JCL, or VSAM migration. Those are inventoried and
  reported; the product does not execute them.
- No rewrite of the two deep-dive modules. The deep dive designs the seam and
  proves the current behavior; it does not ship the replacement.
- No third-party audit. The security record is a local-model review with manual
  triage. See [BUYING_REVIEW_PACK.md](BUYING_REVIEW_PACK.md).
- No custom COBOL dialect work unless it is scoped and priced in the order form.

## Security

- The product runs on the customer's machine. It makes no outbound connection.
- The source snapshot stays on the customer's side unless the customer chooses
  to share a reduced sample.
- Access is read-only and time-boxed to the assessment.
- Personnel are named in Schedule B of the pilot agreement. Confidentiality
  terms are in [legal/MUTUAL_NDA.md](legal/MUTUAL_NDA.md).
- The security and procurement evidence is indexed in
  [BUYING_REVIEW_PACK.md](BUYING_REVIEW_PACK.md).

## Next step

Send a 30-minute fit-call request to `skib6279@gmail.com` with the subject
`X-Ray fit call`. Include:

- the approximate lines of COBOL and the number of programs;
- the target platform and the Java version;
- the decision date and the person who owns it;
- any constraint that would stop a read-only trial.

Within two business days you get a two-page scope note and a start date. The
commercial model is in [COMMERCIAL.md](COMMERCIAL.md).

---

*Indicative terms, 14 December 2026. Not an offer. Prices exclude VAT and
travel. Valid for 30 days from a written quote.*
