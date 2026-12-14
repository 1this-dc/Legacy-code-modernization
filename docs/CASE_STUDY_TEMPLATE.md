# Case study template

Use this for a pilot that the customer has agreed to publish. Do not publish a
case study without written approval from the customer's communications or legal
team. Do not invent a customer, a number, or a quote.

## Rules

1. **Approval first.** Send the final text, the logo, and every number to the
   customer. Keep the written approval.
2. **Every number has a source.** A number must come from the trial or pilot
   record, with the snapshot digest and the date. If it is an estimate, write
   "estimate" next to it.
3. **No logo without permission.** A text-only case study is fine. A logo needs
   a separate written approval that names the use.
4. **Anonymise on request.** "A top-20 US commercial bank" is acceptable when the
   customer cannot be named. Say that the name is withheld at the customer's
   request.
5. **Keep the limits.** A case study that hides CICS, DB2, or the service shell
   will be checked by the next technical reviewer. Name the limits in their own
   section.
6. **No competitor claims.** Compare the measured before and after, not a named
   vendor.
7. **One page.** A buyer reads one page. Put the detail in an appendix.

## Structure

### Title

`[Customer] proves [scope] with COBOL X-Ray in [n] weeks`

or, if anonymised:

`A [descriptor] proves [scope] with COBOL X-Ray in [n] weeks`

### At a glance

| Item | Value |
|---|---|
| Customer | [name or descriptor] |
| Estate in scope | [programs, lines, copybooks, jobs] |
| Target | [Java version, Spring Boot version, platform] |
| Duration | [weeks, dates] |
| What ran | [analyze, generate, harness, serve] |
| Result | [the one measured result] |
| Status | [pilot complete, decision made, next wave] |

### The problem

Three short paragraphs:

1. The business pressure, in the customer's words.
2. Why the previous approach did not answer it.
3. What a good decision needed to look like.

### What we did

A numbered list of the steps that actually ran. Include the commands, the
snapshot digest, and the date. Name the inputs the customer supplied.

### The result

Only measured results. For each one, give the source:

- vectors executed and failures;
- programs parsed and unsupported constructs;
- compile and gate results;
- time from kickoff to readout;
- the decision the customer made.

### In the customer's words

One or two short quotes, approved in writing. If there is no quote, omit the
section. Do not write a quote and attribute it.

### What we did not do

Name the limits that applied to this engagement. For example: CICS was out of
scope; DB2 was inventoried; the generated service had no controllers; the pilot
covered two modules, not the estate.

### What comes next

The next wave, the owner, and the date. If the customer stopped, say so. A
stopped pilot with a clear reason is a useful case study.

### Appendix

- Snapshot SHA-256 and date.
- Gate receipt, with exact counts.
- Architecture sketch, if the customer approves it.
- Contact for a reference call, only with permission.

## Filled example (fictional, for layout only)

> **A regional insurer proves two policy calculations in four weeks**
>
> **At a glance:** 6 programs, 18,400 lines, 4 copybooks. Target: Java 21,
> Spring Boot 3. 4 weeks. Analyze, generate, harness, serve. Result: 14/14
> hand-written vectors matched under the offline Maven gate. Decision: proceed
> to a second slice.
>
> **The problem:** the policy engine could not be changed without a full
> regression window. The team needed evidence that a extracted service would
> calculate the same values.
>
> **What we did:** parsed the six programs and four copybooks, generated the
> service and the equivalence suite, compiled with `javac`, and ran the suite
> under Maven. The snapshot digest was recorded on day 2.
>
> **The result:** 14 of 14 vectors matched; zero failures; two unsupported
> constructs were reported and reviewed. The readout was delivered on day 20.
>
> **What we did not do:** no CICS, no DB2 runtime, no production cutover. The
> generated service had no controllers.
>
> **Next:** a second slice with the pricing module, owner named, start date
> agreed.

Label any example like this one as fictional. Never publish it as a real
customer.
