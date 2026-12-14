# Enterprise Subscription Agreement — draft

> **This is a template, not legal advice.** It is a starting point for a lawyer
> to adapt. Bracketed text is a decision to make. Do not sign it as it stands.
>
> The software is Apache-2.0. This agreement sells **support, updates, and a named
> engineer** for an estate. It does not take away the rights Apache-2.0 already
> grants.

**Agreement date:** [DATE]

**Between:**

- **[VENDOR LEGAL NAME]**, [address], [country] ("Supplier"), and
- **[CUSTOMER LEGAL NAME]**, [address], [country] ("Customer").

## 1. Definitions

1.1 **"Software"** means COBOL X-Ray 1.x, including the wheel, the container
image, the source, the documentation, and the updates supplied under this
agreement.

1.2 **"Output"** means the snapshots, graphs, evidence packs, generated Java,
tests, reports, and other artifacts the Software produces from Customer source.

1.3 **"Module"** means one COBOL program and the copybooks it uses.

1.4 **"MIPS"** means the peak monthly average of the in-scope estate over the 12
months before the Effective Date, as declared by Customer in Schedule A. MIPS is
a commercial measure for the subscription cap. The Software does not measure it.

1.5 **"Support"** means the policy in [SUPPORT.md](../../SUPPORT.md) on the
Effective Date.

1.6 **"Enterprise Services"** means Support, the updates in section 6, the named
success architect, and the quarterly reviews.

## 2. Subscription grant

2.1 The Supplier provides the Enterprise Services for Customer's internal
business use for the term and the MIPS in Schedule A. Modules are unlimited.

2.2 The Customer's affiliates named in Schedule A may use the Enterprise
Services under this agreement. The Customer remains responsible for them.

2.3 **Apache-2.0 rights are not restricted.** The Customer may use, copy,
modify, and distribute the Software under Apache-2.0 whether or not this
agreement is in force. This agreement does not add a restriction to that grant.

2.4 The Customer owns its source and the Output. The Supplier keeps all rights
in the Software and its methods.

## 3. Customer obligations

3.1 The Customer names one commercial contact and one technical contact.

3.2 The Customer reports its MIPS under section 7 and pays the fees.

3.3 The Customer follows the Support process in `SUPPORT.md`, including the
severity definitions and the reduced-reproducer rule.

3.4 The Customer does not represent the Software as its own product, and does not
use the Supplier's name or logo without written approval.

## 4. Fees

4.1 The annual fee is **USD 1,500,000**, payable yearly in advance.

4.2 The assessment credit is **USD 150,000**, applied once to the first annual
fee when the licence is signed within 90 days of the Day 90 readout. Year one is
**USD 1,350,000** after the credit.

4.3 Invoices are due within 30 days. Late amounts bear interest at [RATE]% per
month, or the maximum allowed by law, whichever is lower.

4.4 Fees exclude VAT and other taxes. Travel is at cost, pre-approved, and only
when the Customer asks for an on-site session.

4.5 MIPS above the Schedule A cap are pro-rated at the current annual rate per
MIPS. The Supplier invoices the overage after the true-up in section 7.

## 5. Term and renewal

5.1 The term starts on the Effective Date and runs for 12 months.

5.2 It renews for 12 months at the current rate unless either Party gives
60 days' written notice before the renewal date.

5.3 Either Party may terminate for material breach with 30 days' written notice,
if the breach is not cured in that period.

## 6. Support and updates

6.1 The Supplier provides Support under `SUPPORT.md`. For severity 1, the
enterprise plan includes 24×7 intake and a 30-minute response target.

6.2 The Supplier provides quarterly parser, rule, and gate updates. Updates are
pinned and hashed, and the Customer may stay on a release for one quarter.

6.3 The Supplier provides a named success architect and four quarterly executive
reviews per year.

6.4 The Software has no model in its analysis path. "Model updates" are not part
of this agreement.

## 7. MIPS true-up

7.1 Within 30 days of each anniversary, the Customer reports the peak monthly
average of the in-scope estate for the past year.

7.2 Once a year, on 30 days' written notice, the Supplier may review the
Customer's capacity and usage records to verify the report. The review covers
records only. It does not include source code, customer data, or production
access.

7.3 If the verified figure exceeds the cap, the Supplier invoices the overage
under section 4.5. If it is lower, the cap stays at the Schedule A level and the
fee does not fall until the next renewal.

## 8. Confidentiality and data

8.1 Each Party keeps the other's confidential information confidential, uses it
only for this agreement, and protects it with at least reasonable care.

8.2 The Software runs on the Customer's machines. The Supplier receives no
customer source or data as part of the subscription.

8.3 If the Customer sends a sample for Support, the Supplier uses it only for the
reported issue and deletes it when the issue closes. A synthetic reproducer is
preferred.

8.4 The mutual NDA in [MUTUAL_NDA.md](MUTUAL_NDA.md) is incorporated if the
Parties have signed it. If there is a conflict, this agreement governs.

## 9. Warranties

9.1 The Supplier warrants that the Enterprise Services are performed with
reasonable skill and care by qualified personnel.

9.2 The Software is provided under Apache-2.0 **without warranty**, as that
licence states.

9.3 The Supplier does not warrant a migration outcome, a cost saving, or that
every COBOL construct will map. It warrants that unmapped constructs are
reported, not hidden.

## 10. Limitation of liability

10.1 Neither Party is liable for indirect, incidental, special, or consequential
loss, or for lost profits, revenue, or data.

10.2 Each Party's total liability under this agreement is capped at the fees paid
or payable in the 12 months before the claim, except for fraud, wilful
misconduct, or a breach of section 8.

10.3 The cap does not limit the Customer's obligation to pay an undisputed
invoice.

## 11. Termination and exit

11.1 On termination, the Customer pays for Enterprise Services delivered up to
the termination date, and any unused prepaid fee is refunded on a pro-rata basis.

11.2 The Customer keeps the Output and may keep using the Software under
Apache-2.0. The Supplier's Support and updates end.

11.3 Sections 2.3, 2.4, 8, 10, and 12 survive termination.

## 12. General

12.1 This agreement is governed by the laws of [COUNTRY], without its conflict
rules. The courts of [CITY] have exclusive jurisdiction.

12.2 Notices go to the addresses above and to [EMAIL].

12.3 This agreement, its Schedules, and the Order Form are the entire agreement.
If they conflict, the Order Form wins, then this agreement, then `SUPPORT.md`.

12.4 A change needs a written amendment signed by both Parties.

12.5 Neither Party may assign this agreement without the other's written
approval, except to a successor in a merger or sale of substantially all assets.

---

## Schedule A — Subscription

| Item | Value |
|---|---|
| Customer legal name | [CUSTOMER] |
| Affiliates covered | [LIST] |
| MIPS cap | 3,000 |
| Modules | Unlimited |
| Term | 12 months from [DATE] |
| Annual fee | USD 1,500,000 |
| Assessment credit | USD 150,000, once |
| Year-one fee after credit | USD 1,350,000 |
| Support plan | Enterprise (`SUPPORT.md`) |
| Named success architect | [NAME] |

## Schedule B — Order form

The signed [Order Form](ORDER_FORM.md) is incorporated by reference.
