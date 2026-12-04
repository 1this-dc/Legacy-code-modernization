# Commercial loan corpus

Synthetic, hand-authored COBOL written for COBOL X-Ray. It is not derived from
any customer source.

`cobol/` holds five interacting programs: `CLMAIN` prices a commercial loan by
calling `CLRATE` (risk spread), `CLAMORT` (interest), `CLFEE` (fee tier) and
`CLPOST` (payment posting and paid-off flag). `copybooks/` holds the shared loan
fields and status definitions, including the level-88 condition names. Every
item passed in a `PROCEDURE DIVISION USING` clause is level 01, as COBOL
requires, so the corpus compiles unchanged under GnuCOBOL.

`expected/parity_vectors.csv` contains values computed longhand from the
published formulas, not produced by the interpreter. `expected/tier_b_reference.json`
records the arithmetic for each case; `scripts/tier_b_oracle.py` cross-checks
those values against a GnuCOBOL (`cobc`) build when one is available.
