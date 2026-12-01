# Skill evals

Two repository skills are graded against five COBOL edge cases:

| Skill | What it enforces |
|---|---|
| `.claude/skills/cobol-financial-precision` | COMP-3 byte layout, PICTURE-derived scale, COBOL rounding parity, size errors, REDEFINES single storage, EBCDIC collation, no binary float |
| `.claude/skills/enterprise-audit-trail` | Javadoc traceability to program, file, paragraph, line span, source SHA-256, applied rule ids and review status |

## Run

```bash
python evals/run_evals.py
```

It writes `benchmark.json` and `benchmark.md`, prints a summary, and exits
non-zero unless every with-skill check passes.

## Scope (read this before quoting the number)

- **Deterministic replay, not model sampling.** `evals/candidates/with-skill/`
  holds the five translations produced by following each `SKILL.md`;
  `evals/candidates/baseline/` holds plausible no-skill translations used as a
  negative control. The validators grade source properties only.
- **No JVM.** The appliance has no JDK, so the checks prove types, scales,
  rounding modes, byte arithmetic, ordering and header fields statically. They
  do not compile or execute the Java. A green score means "the rules were
  followed", not "the class ran".
- **One shared artifact set.** Both skills apply to the same five classes, which
  is how they are used in practice; each validator grades only its own rule
  catalogue.
- **Baseline is deliberately naive** (`double`-based rates, `HALF_UP` where
  COBOL truncates, `String.compareTo`, no headers). It exists to show the checks
  discriminate, not to estimate what a strong model would do unaided.
- **Mutation controls** take each compliant class, break exactly one rule, and
  require the named check to fail. They prove the validators are load-bearing;
  the baseline cannot exercise checks that a naive translation happens to pass.
- **Fixtures are byte-pinned** with `-text` in `.gitattributes`, because the
  audit header cites their SHA-256 and line-ending normalisation would silently
  invalidate every citation.

## Layout

```
evals/
├── manifest.json               # program, paragraph, lines, PICTURE facts per snippet
├── snippets/*.cbl              # the five edge cases
├── candidates/with-skill/*.java
├── candidates/baseline/*.java
├── run_evals.py
├── benchmark.json / .md        # generated
└── README.md
```

Each skill also ships `evals/evals.json` (prompt, expected output, assertions)
and `scripts/validate.py`, which can be run stand-alone against any class.
