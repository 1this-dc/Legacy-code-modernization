# Order form — draft

> **This is a template, not legal advice.** Have a lawyer review it with the
> agreement it references. Bracketed text is a decision to make.

**Order form number:** [XRY-ORDER-YYYY-NN]
**Date:** [DATE]

**Supplier:** [VENDOR LEGAL NAME], [address]
**Customer:** [CUSTOMER LEGAL NAME], [address]

## 1. What is ordered

Tick one or more. Each line references the agreement that governs it.

| Order | Agreement | Fee |
|---|---|---:|
| ☐ Codebase X-Ray Assessment, 90 days | [Pilot Agreement](PILOT_AGREEMENT.md) | USD 150,000 |
| ☐ Enterprise subscription, 12 months | [Enterprise Subscription Agreement](ENTERPRISE_LICENCE.md) | USD 1,500,000 |
| ☐ Assessment + enterprise subscription | Both, in that order | USD 1,650,000 less the USD 150,000 credit |

**Year one with the assessment and the credit: USD 1,350,000 for the
subscription plus the USD 150,000 assessment, USD 1,500,000 in total.** The
credit is applied once, to the first annual subscription fee.

## 2. Scope

**Assessment in scope:** [PROGRAMS, COPYBOOKS, JOBS, DB2 OBJECTS].

**Subscription MIPS cap:** [3,000]. Modules are unlimited.

**Customer affiliates covered:** [LIST, or "none"].

**Named contacts:**

| Role | Name | Email |
|---|---|---|
| Commercial | [NAME] | [EMAIL] |
| Technical | [NAME] | [EMAIL] |
| Security | [NAME] | [EMAIL] |

**Supplier escalation (severity 1, 24×7):**

| Role | Name | Phone | Email |
|---|---|---|---|
| Enterprise escalation | [NAME] | [+PHONE] | [EMAIL] |

## 3. Dates

| Item | Date |
|---|---|
| Assessment start | [DATE] |
| Assessment readout | [DATE + 90 days] |
| Subscription start | [DATE] |
| Subscription renewal | [DATE + 12 months] |

## 4. Payment

| Item | Terms |
|---|---|
| Assessment | 50% at start, 50% at the readout, net 30 |
| Subscription | Annual, in advance, net 30 |
| Currency | USD |
| Taxes | Excluded; Customer pays applicable VAT and other taxes |
| Travel | At cost, pre-approved, remote by default |

## 5. Credit

The USD 150,000 assessment fee is credited 100% against the first annual
subscription fee if this order form includes both lines and the subscription is
signed within 90 days of the assessment readout. The credit has no cash value
and expires if the subscription does not start in that window.

## 6. Support

Tick the plan in force:

| Plan | Support terms |
|---|---|
| ☐ Assessment | Business hours, 09:00–17:00 CET, severity 1 response in 4 business hours |
| ☐ Enterprise | 24×7 severity 1, 30-minute response target, business hours otherwise |

Support is provided under [SUPPORT.md](../../SUPPORT.md) on the order date. A
response is not a fix. The severity definitions in that policy apply.

## 7. Documents incorporated

- [Pilot Agreement](PILOT_AGREEMENT.md), if the assessment is ordered.
- [Enterprise Subscription Agreement](ENTERPRISE_LICENCE.md), if the
  subscription is ordered.
- [SUPPORT.md](../../SUPPORT.md).
- [MUTUAL_NDA.md](MUTUAL_NDA.md), if the Parties have signed it.

If these documents conflict, this order form wins, then the agreement for the
line item, then `SUPPORT.md`.

## 8. Acceptance

This order form is accepted when both Parties sign below. An electronic
signature counts.

**Supplier:** ______________________  Name: [NAME]  Title: [TITLE]  Date: [DATE]

**Customer:** ______________________  Name: [NAME]  Title: [TITLE]  Date: [DATE]

---

*No production data is required. The assessment runs on the Customer's machines
or on a read-only copy the Customer supplies. The Software is Apache-2.0 and is
provided without warranty under that licence.*
