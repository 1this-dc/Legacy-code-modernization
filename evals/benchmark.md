# COBOL skill benchmark

Method: deterministic static validation of recorded skill outputs; no model sampling and no JVM execution.
Target: 100% compliance per skill across 5 edge cases.

| Skill | Configuration | Checks | Compliance |
|---|---|---:|---:|
| `cobol-financial-precision` | with skill | 26/26 | 100.0% |
| `cobol-financial-precision` | baseline | 12/26 | 46.1% |
| `enterprise-audit-trail` | with skill | 50/50 | 100.0% |
| `enterprise-audit-trail` | baseline | 0/50 | 0.0% |

**With-skill total: 76/76 (100.0%)** · baseline 12/76 (15.8%) · mutation controls 12/12 detected.

## Mutation controls

Each mutant violates one rule in an otherwise compliant class; the named check must fail.

| Eval | Mutation | Expected check | Detected |
|---|---|---|---|
| S1-packed-truncation | receiver scale changed to 3 | `FP-SCALE-02` | yes |
| S1-packed-truncation | truncation replaced by half-up | `FP-ROUND-03` | yes |
| S1-packed-truncation | packed byte length changed to 7 | `FP-PACKED-01` | yes |
| S1-packed-truncation | size guard removed | `FP-SIZE-04` | yes |
| S3-redefines-view | single byte storage replaced by a String | `FP-REDEF-05` | yes |
| S4-ebcdic-sort | cp037 byte compare replaced by Unicode compare | `FP-EBCDIC-06` | yes |
| S5-rounded-negative | half-up replaced by banker's rounding | `FP-ROUND-03` | yes |
| S1-packed-truncation | source digest changed by one character | `AT-DIGEST-06` | yes |
| S1-packed-truncation | paragraph citation changed | `AT-PARAGRAPH-04` | yes |
| S1-packed-truncation | line span widened by one line | `AT-LINES-05` | yes |
| S1-packed-truncation | review status downgraded to draft | `AT-REVIEW-08` | yes |
| S1-packed-truncation | legacy member name changed | `AT-FILE-03` | yes |

## Per eval

### `cobol-financial-precision`

| Eval | With skill | Baseline | Failed with-skill checks |
|---|---:|---:|---|
| S1-packed-truncation | 6/6 | 2/6 | — |
| S2-wide-size-error | 6/6 | 3/6 | — |
| S3-redefines-view | 4/4 | 2/4 | — |
| S4-ebcdic-sort | 3/3 | 2/3 | — |
| S5-rounded-negative | 7/7 | 3/7 | — |

### `enterprise-audit-trail`

| Eval | With skill | Baseline | Failed with-skill checks |
|---|---:|---:|---|
| S1-packed-truncation | 10/10 | 0/10 | — |
| S2-wide-size-error | 10/10 | 0/10 | — |
| S3-redefines-view | 10/10 | 0/10 | — |
| S4-ebcdic-sort | 10/10 | 0/10 | — |
| S5-rounded-negative | 10/10 | 0/10 | — |

## Structure

| Skill | Checks | Evidence |
|---|---:|---|
| `cobol-financial-precision` | 7/7 | skills under `.claude/skills/`, validators bundled, 5 evals each |
| `enterprise-audit-trail` | 7/7 | skills under `.claude/skills/`, validators bundled, 5 evals each |
