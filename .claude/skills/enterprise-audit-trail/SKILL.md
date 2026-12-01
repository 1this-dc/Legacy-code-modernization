---
name: enterprise-audit-trail
description: Attach regulator-grade Javadoc traceability to every Java class modernized from COBOL, mapping it back to the legacy program, file, paragraph, line span, source SHA-256 and applied rules. Use this skill whenever generating, translating, reviewing or auditing Java derived from COBOL, especially for banks, insurers, payment processors or any code that must survive a model-risk or change-control review — even if the user only asks to "modernize this program" or "port this batch job". Refuses placeholder citations and invented line numbers.
---

# Enterprise audit trail

A regulator does not ask whether the Java is elegant. They ask which legacy
program a class replaced, which paragraph implemented the rule, which source
lines changed, and whether the reviewer can prove the Java was generated from
that exact source. A header that answers those questions in a fixed shape turns
a modernization project into an auditable one.

This header is part of the deliverable, not documentation to add later. Emit it
with the class.

## Required header

Every translated class starts with exactly one Javadoc block in this shape,
immediately above the class (annotations such as `@Service` may sit between the
Javadoc and the `class` keyword):

```java
/**
 * Modernized from IBM Enterprise COBOL.
 *
 * @legacy-program CBACT04C
 * @legacy-file CBACT04C.cbl
 * @legacy-paragraph 2000-CALC-FEE
 * @legacy-lines 9-13
 * @legacy-source-sha256 6f1c0e1b8f4d2a7c9e3b5d8a1f2c4e6b8d0a2c4e6f8a0b2c4d6e8f0a2b4c6d8e
 * @modernization-rules FP-PACKED-01, FP-SCALE-02, FP-ROUND-03
 * @review-status reviewed
 */
@Service
public class FeeAccrualService {
```

## Field rules

| tag | value | why it must be exact |
|---|---|---|
| `@legacy-program` | `PROGRAM-ID` verbatim, upper case | This is the join key to the mainframe inventory |
| `@legacy-file` | member name including `.cbl` | Two programs can share a name across libraries |
| `@legacy-paragraph` | paragraph that owns the translated rule | Line evidence is meaningless without its scope |
| `@legacy-lines` | `start-end`, inclusive, physical source lines | Auditors sample the span; one invented number invalidates the pack |
| `@legacy-source-sha256` | 64 lower-case hex characters of the exact `.cbl` bytes | Proves the Java was generated from the reviewed source |
| `@modernization-rules` | comma-separated rule ids actually applied | Ties the class to the translation standard |
| `@review-status` | `reviewed`, `draft` or `blocked` | Change control needs a state, not a blank |

Use the physical line numbers of the paragraph in the member, from its name
through its last statement. If the paragraph spans a `COPY`, cite the lines in
the expanded member that the compiler reports, and add the copybook name to
`@legacy-file` as a comma-separated second value.

## Deriving the values

- `PROGRAM-ID.` is in the IDENTIFICATION DIVISION. Strip the period; keep the
  hyphens and case as written.
- Paragraph span starts at the paragraph name and ends at the last statement
  before the next paragraph or `END PROGRAM`.
- The digest is over the bytes of the member as reviewed, not the preprocessed
  text: `sha256sum CBACT04C.cbl`.
- Rule ids come from the skill that governed the translation. Financial code
  normally cites `FP-*`; do not invent ids that are not in the catalogue.

If any value is unknown, stop. `TBD`, `TODO`, `XXX`, `<program>` and blank tags
are worse than no header because they look auditable and are not.

## Multiple paragraphs

One class may implement several paragraphs. List every paragraph in
`@legacy-paragraph` and every span in `@legacy-lines`, in the same order, and
use the union for the class-level span. When a helper method exists only because
of one paragraph, add a method Javadoc with the same two tags:

```java
/**
 * @legacy-paragraph 2000-CALC-FEE
 * @legacy-lines 9-13
 */
public BigDecimal calculateFee(BigDecimal amount) { ... }
```

## Where the header goes

- One header per class, before the class declaration, never inside a method.
- One `@legacy-program` value per class. A class that merges two programs is a
  design smell; split it or document the merge explicitly in
  `@modernization-rules`.
- Package and imports come first; the header sits with the type, not the file.

## Self-check before returning

```bash
python .claude/skills/enterprise-audit-trail/scripts/validate.py \
  --java path/to/Service.java \
  --manifest evals/manifest.json --entry S1-packed-truncation \
  --snippet evals/snippets/S1-PACKED-TRUNCATION.cbl
```

The validator recomputes the source digest, compares program, file, paragraph
and span against the manifest, checks every applied rule id, and rejects
placeholder text or duplicate headers. A non-zero exit means the class is not
auditable; fix the header, not the manifest.
