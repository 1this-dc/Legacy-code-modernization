# Fixture provenance

These fixtures are **original works modelled on the structure of AWS CardDemo**
(`aws-samples/aws-mainframe-modernization-carddemo`, Apache-2.0). They are not
verbatim copies: program ids, field names and the interest/post logic mirrors
CardDemo's batch programs so the same teaching case applies, but every line was
written for this repository.

No upstream code is vendored, so no upstream licence obligation attaches.
If verbatim CardDemo sources are later vendored, they must carry the Apache-2.0
notice and the upstream commit SHA in this file.

## What each file exercises

| File | Constructs |
|---|---|
| `cobol/CBACT04C.cbl` | fixed format, `FILE-CONTROL`, `FD`, `PIC S9(9)V99 COMP-3`, level 88, `PERFORM ... UNTIL`, `READ ... AT END`, `COMPUTE ... ROUNDED`, truncating `COMPUTE` |
| `cobol/CBTRN02C.cbl` | embedded `EXEC SQL` (SELECT ... INTO, UPDATE ... WHERE) with host variables, `MOVE` of numeric and alphanumeric literals |
| `copybooks/CVACT01Y.cpy` | `COPY ... REPLACING ==a== BY ==b==` |

## Money values used by the acceptance case

`ACCT-CURR-BAL = 1000.00`, rate `0.0525`, 365 days:

```
1000.00 * 0.0525            = 52.500000
52.500000 / 365             = 0.14383561643835616...
  ROUNDED to S9(9)V9(6)     = 0.143836
0.143836 * 30               = 4.315080
  truncated to S9(9)V99     = 4.31
```
