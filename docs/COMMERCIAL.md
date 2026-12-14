# COBOL X-Ray — commercial model

**Status:** current offer for version `1.0.0`, 14 December 2026.
**Nature:** indicative. A signed order form and the applicable agreement set the
binding terms. This page is not an offer.

> **Price source of truth.** Change a price here first, then update
> [PILOT_OFFER.md](PILOT_OFFER.md), [legal/ORDER_FORM.md](legal/ORDER_FORM.md),
> [legal/ENTERPRISE_LICENCE.md](legal/ENTERPRISE_LICENCE.md), and the pricing
> section of `site/index.html` in the same change.

## In one page

- The software is free and open source under Apache-2.0. Anyone can install it,
  read the source, change it, and run it without a licence key.
- The paid work is the **assessment**, the **annual estate licence**, and the
  **support** that comes with them. The parser is not the product; the proof and
  the decision it supports are the product.
- There are no per-seat fees, no telemetry, and no cloud requirement. The
  customer's source does not leave the customer's environment.
- The entry point is a fixed-fee, 90-day **Codebase X-Ray Assessment**. Its full
  fee is credited against the first annual licence.

## The three paid offers

| Offer | Price | What the customer gets | Term |
|---|---:|---|---|
| Codebase X-Ray Assessment | **$150,000** fixed | A measured estate map, two end-to-end module deep dives, a wave plan, and a fund/no-fund readout | 90 days |
| Enterprise licence | **$1,500,000** per year | The platform for up to 3,000 MIPS and unlimited modules, 24×7 support for severity 1, quarterly updates, a named success architect, and the security and audit pack | 12 months, renewable |
| Implementation services | Scoped after the assessment | Migration engineering for the agreed waves, with the same parity gates the product enforces | Per wave |

The assessment fee is credited **100%** against the first annual licence when
the licence is signed within 90 days of the Day 90 readout. The subscription in
year one is therefore **$1,350,000** after the credit. The assessment fee is
still paid, so assessment plus year one totals **$1,500,000**.

Implementation is separate on purpose. The assessment decides whether a wave is
worth funding. A price for implementation before that decision would be a guess.

## What is free, and why

The wheel, the sdist, the container image, the source, and the command line are
Apache-2.0. That is deliberate:

1. **A security reviewer can read every line before the first meeting.** A
   closed binary in a bank's build chain asks for trust. Source asks for review.
2. **An air-gapped install is possible without a vendor visit.** There is no
   licence server, no call-home, and no activation step.
3. **No lock-in story is needed.** If the customer stops paying, the installed
   software keeps working. The paid value is the assessment, the estate licence,
   and the support, not access to the parser.

The free tier gets the full product and community support through GitHub issues.
It does not get a response promise, an estate licence, or a named engineer.

## What the enterprise licence covers

- The platform for up to 3,000 MIPS of in-scope estate and unlimited modules.
- Quarterly parser, rule, and gate updates, pinned and hashed.
- 24×7 intake for severity 1 incidents; business hours for the rest.
- A named success architect and quarterly executive reviews.
- Security, audit, deployment, and procurement documentation, kept current.
- The right to use the output (snapshots, Java, evidence) without restriction.

MIPS above 3,000 are pro-rated at the current rate. A multi-year term is priced
at the current year rate for each year, prepaid.

**MIPS definition.** MIPS means the peak monthly average of the in-scope estate
over the 12 months before the order date, as the customer declares it in the
order form. It is a commercial cap, not a measurement the product makes. The
customer reports it once a year, and overage is pro-rated.

## Price rules

- **Quote validity:** 30 days from the date of the written quote.
- **Payment:** proposed 50% at award and 50% at the Day 90 readout. The signed
  order form sets the actual schedule.
- **Taxes:** prices exclude VAT and other applicable taxes.
- **Travel:** at cost, pre-approved, only when the customer asks for an on-site
  session. Remote delivery is the default.
- **Expenses:** none beyond travel; the assessment runs on the customer's own
  machines or on a read-only copy supplied by the customer.
- **Credit:** 100% of the assessment fee, applied to the first annual licence
  only, if signed within 90 days of the readout. The credit then expires.
- **Currency:** US dollars. Other currencies are quoted at the daily rate.

## What we do not sell

- Per-seat or per-developer licences.
- A hosted service, a managed tenant, or a data-processing service.
- Source-code escrow. The source is public; escrow adds nothing.
- "AI migration" of CICS, DB2, JCL, or VSAM. Those are inventoried and reported,
  not migrated. A claim otherwise would fail the first technical review.
- A promise of full automation. The product refuses to invent business logic;
  a construct it cannot map stops the build.

## How a deal moves

1. **Free evaluation.** `xray demo` runs from the wheel in minutes.
2. **30-minute fit call.** Scope, target platform, constraints, decision owner.
3. **Trial in a day.** The product runs on a small, read-only slice of the
   customer's own tree. See [TRIAL_IN_A_DAY.md](TRIAL_IN_A_DAY.md).
4. **Two-page scope note.** In-scope systems, deliverables, dates, price, and
   acceptance criteria.
5. **Order form and agreements.** The drafts are
   [legal/PILOT_AGREEMENT.md](legal/PILOT_AGREEMENT.md),
   [legal/ENTERPRISE_LICENCE.md](legal/ENTERPRISE_LICENCE.md), and
   [legal/ORDER_FORM.md](legal/ORDER_FORM.md). The buying evidence is in
   [BUYING_REVIEW_PACK.md](BUYING_REVIEW_PACK.md).
6. **Kickoff.** Read-only access, named owners, and the 90-day clock starts.

The assessment ends with a fund/no-fund recommendation. If the estate does not
support a fundable path, we say so at Day 90 and the artifacts stay with the
customer. That is a valid outcome, not a failed sale.

## Support and terms

The support policy, response targets, and severity definitions are in
[SUPPORT.md](../SUPPORT.md). The licence is Apache-2.0 for the software; the
paid services use the drafts in [legal/](legal/). The drafts are starting points
for a lawyer, not legal advice.

## Contact

**Robert Hoffmann** — `skib6279@gmail.com`

Use the subject line `X-Ray fit call` and include the estate size, the target
platform, and the decision date you are working toward.

## Change log

| Date | Change |
|---|---|
| 14 Dec 2026 | First written commercial model for 1.0.0; prices aligned with the executive blueprint |
