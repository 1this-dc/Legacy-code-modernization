# Codebase X-Ray Assessment Agreement — draft

> **This is a template, not legal advice.** It is a starting point for a lawyer
> to adapt. Bracketed text is a decision to make. Do not sign it as it stands.
> The binding document is the signed version between the parties.

**Agreement date:** [DATE]

**Between:**

- **[VENDOR LEGAL NAME]**, [address], [country] ("Supplier"), and
- **[CUSTOMER LEGAL NAME]**, [address], [country] ("Customer").

Each is a "Party" and together the "Parties".

## 1. Purpose and scope

1.1 The Supplier will deliver the **Codebase X-Ray Assessment** described in
Schedule A (the "Assessment").

1.2 The Assessment is a fixed-fee, 90-day engagement. It ends with a written
fund/no-fund recommendation and the deliverables in Schedule A.

1.3 The Assessment is not a rewrite, a migration, a cutover, or a production
change. Those are separate services under a separate order form.

1.4 The offer in `docs/PILOT_OFFER.md` is background. If it conflicts with this
Agreement, this Agreement governs.

## 2. Term and start

2.1 The term starts on the later of the Agreement date and the date the
Customer supplies the access in section 5 (the "Start Date").

2.2 The term ends 90 calendar days after the Start Date, unless the Parties
agree a written extension.

2.3 Either Party may terminate for material breach with 10 business days'
written notice, if the breach is not cured in that period. Section 7 survives.

## 3. Deliverables and acceptance

3.1 The Supplier delivers the items in Schedule A on the dates in Schedule A.

3.2 The Customer reviews each deliverable within 5 business days and either
accepts it in writing or gives a written list of material defects.

3.3 The Supplier corrects a material defect within 10 business days and
resubmits the deliverable. This repeats once.

3.4 If the Customer neither accepts nor gives a defect list within 5 business
days, the deliverable is deemed accepted.

3.5 The acceptance criteria in Schedule A are the only acceptance criteria.
Subjective preference is not a defect.

3.6 If a deliverable still fails a criterion after the second correction, the
Customer may choose a further correction or a refund of the part of the fee
attributable to it. The rest of the Assessment continues.

## 4. Fees and payment

4.1 The fee is **USD 150,000**, fixed for the scope in Schedule A.

4.2 The Supplier invoices 50% at the Start Date and 50% on delivery of the
readout. Payment is due within 30 days of a valid invoice.

4.3 The fee excludes VAT, other taxes, and pre-approved travel at cost.

4.4 Late payment bears interest at [RATE]% per month, or the maximum allowed by
law, whichever is lower.

4.5 The Customer may withhold a disputed amount in good faith, if it pays the
undisputed part and states the dispute in writing.

## 5. Customer obligations

5.1 The Customer provides, by Day 5 and at no cost to the Supplier:

- read-only access to the agreed source snapshot and JCL;
- the DB2 catalog and DDL, and access plans where available;
- CICS definitions and job schedules, where in scope;
- six subject-matter experts for two-hour sessions in weeks 2–8;
- one executive sponsor with authority to fund Wave 1;
- a named security and change-control contact.

5.2 The Customer confirms it has the right to grant the access in section 5.1.

5.3 The Customer does not provide production data. If it does, the Customer is
responsible for removing personal and regulated data before delivery.

5.4 A delay caused by the Customer extends the schedule by the length of the
delay.

## 6. Security and confidentiality

6.1 Each Party keeps the other's confidential information confidential, uses it
only for the Assessment, and protects it with at least reasonable care.

6.2 The Supplier runs the software on the Customer's machines or on a read-only
copy supplied by the Customer. The software makes no outbound connection.

6.3 The Supplier may not copy Customer source to its own systems without written
approval. If approved, the copy is deleted within 30 days of the readout.

6.4 The mutual NDA in `docs/legal/MUTUAL_NDA.md` is incorporated if the Parties
have signed it. If there is a conflict, this Agreement governs.

6.5 The Supplier may name the Customer as a customer only with prior written
approval. A case study needs separate written approval.

## 7. Intellectual property

7.1 The Customer keeps all rights in its source, data, and systems.

7.2 The Supplier keeps all rights in the product, its source, its documentation,
and its methods. The product is licensed under Apache-2.0; this Agreement does
not change that licence.

7.3 The Customer owns the deliverables in Schedule A, including the estate
atlas, scorecard, maps, sequence, and readout, once the fee is paid.

7.4 The Customer may use the deliverables inside its organization and with its
advisers. It may not resell them as a standalone product.

7.5 Feedback may be used by the Supplier without obligation, provided it contains
no Customer confidential information.

## 8. Warranties and disclaimers

8.1 The Supplier warrants that the Assessment is performed with reasonable skill
and care by qualified personnel.

8.2 The Supplier warrants that it has the right to provide the product and that
the product, as delivered, does not knowingly infringe a third-party right.

8.3 The software is provided under Apache-2.0 **without warranty**, as that
licence states. The Assessment deliverables are provided as analysis, not as a
guarantee of a migration outcome.

8.4 The Supplier does not warrant that every COBOL construct will map. It
warrants that unmapped constructs are reported, not hidden.

## 9. Limitation of liability

9.1 Neither Party is liable for indirect, incidental, special, or consequential
loss, or for lost profits, revenue, or data.

9.2 Each Party's total liability under this Agreement is capped at the fees paid
or payable under it, except for fraud, wilful misconduct, or a breach of
section 6.

9.3 The cap in section 9.2 does not limit the Customer's obligation to pay an
undisputed invoice.

## 10. Insurance and personnel

10.1 The Supplier maintains [PROFESSIONAL INDEMNITY] insurance of at least
[AMOUNT] per claim, if required by the Customer's policy.

10.2 The Supplier names the personnel in Schedule B and does not replace a named
person without the Customer's written approval, unless the person leaves.

10.3 Each person is bound by confidentiality and the Customer's site rules.

## 11. Termination and exit

11.1 On termination for convenience by the Customer, the Customer pays for work
performed and accepted up to the termination date, and the unused part of any
prepaid fee is refunded.

11.2 On termination, the Supplier delivers the work in progress and the
artifacts produced to date, and deletes any Customer copy it holds.

11.3 Sections 6, 7, 9, and 12 survive termination.

## 12. Governing law and notices

12.1 This Agreement is governed by the laws of [COUNTRY], without its conflict
rules.

12.2 The courts of [CITY] have exclusive jurisdiction, unless the Parties agree
to arbitration under [RULES].

12.3 Notices go to the addresses above and to [EMAIL]. A notice is effective on
delivery, or on the next business day if sent after 17:00 CET.

12.4 This Agreement and its Schedules are the entire agreement and replace prior
discussions. A change needs a written amendment signed by both Parties.

12.5 If a term is unenforceable, the rest stays in force.

---

## Schedule A — Assessment scope and acceptance

**In scope:** [PROGRAMS, COPYBOOKS, JOBS, DB2 OBJECTS].

**Out of scope:** CICS migration, DB2 runtime, JCL execution, VSAM migration,
production changes, data migration, implementation.

**Deliverables and dates:**

| # | Deliverable | Date | Acceptance |
|---|---|---|---|
| 1 | Estate atlas | Day 45 | Every agreed in-scope program is indexed, or the gap is listed |
| 2 | Module scorecard | Day 60 | Top 20 modules scored on the four stated criteria |
| 3 | DB2 coupling map | Day 60 | DBA accepts it, or records the open points |
| 4 | Deep dives, two modules | Day 70 | Each names boundaries, data contracts, seam, and rollback |
| 5 | Wave plan and CFO case | Day 85 | Wave 1 has an owner, a date, and an exit gate |
| 6 | Board readout | Day 90 | Delivered to the executive sponsor |
| 7 | Raw artifacts | Day 90 | Handed over as files |

**Customer inputs:** as in section 5.

**Success measures:** 100% of the agreed source indexed; top 20 scored; two deep
dives delivered; DB2 design accepted or open points recorded; Wave 1 plan with
owner and date; readout delivered.

## Schedule B — Named personnel

| Role | Name | Location |
|---|---|---|
| Lead | [NAME] | [LOCATION] |
| Architect | [NAME] | [LOCATION] |
| Security contact | [NAME] | [LOCATION] |

## Schedule C — Fee and credit

| Item | Amount |
|---|---:|
| Assessment fee | USD 150,000 |
| Credit against first annual licence | USD 150,000 |
| Credit expiry | 90 days after the readout |
| Annual licence after credit, year one | USD 1,350,000 |
| Annual licence, year two onward | USD 1,500,000 |

The credit is a discount on a future licence. It is not a refund, and it has no
cash value if no licence is signed.
