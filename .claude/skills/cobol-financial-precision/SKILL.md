---
name: cobol-financial-precision
description: Translate IBM Enterprise COBOL money code to exact Java BigDecimal with parity on COMP-3 packed decimal, PIC S9(n)V99 receivers, REDEFINES overlays and EBCDIC collation. Use this skill whenever a task touches COBOL COMP-3, packed decimal, PIC S9 amounts, bank ledgers, interest or fee calculations, REDEFINES, SORT keys, ROUNDED receivers or ON SIZE ERROR — even if the user only says "port this batch program", "modernize this ledger" or "convert this copybook". It prevents silent cent drift, duplicate REDEFINES state, and Unicode-vs-EBCDIC ordering changes that fail audits.
---

# COBOL financial precision

Money in a ledger is a fixed-point contract. COBOL writes that contract in three
places: the receiver's PICTURE, the COMP-3 byte layout, and the presence or
absence of the ROUNDED phrase. Java erases all three unless the translation
reinstates them deliberately.

The failure mode is quiet. `double` gives 0.01 errors only at scale; banker's
rounding differs from COBOL on exactly the ties that auditors sample; a
REDEFINES overlay copied as two fields drifts the moment one view is written.
Every rule below exists because one of those bugs survives code review and
shows up as an unreconciled ledger months later.

## Rule catalogue

| id | rule | why it matters |
|---|---|---|
| `FP-PACKED-01` | Decode COMP-3 from its byte layout | Storage width and sign nibble are part of the legacy contract |
| `FP-SCALE-02` | Scale comes from the PICTURE, never a sample value | A sample without cents hides a 2-decimal receiver |
| `FP-ROUND-03` | No ROUNDED → `DOWN`; ROUNDED → `HALF_UP`; never `HALF_EVEN` | COBOL truncates toward zero by default and rounds ties away from zero |
| `FP-SIZE-04` | Enforce `10^(digits-scale)` and throw on overflow | COBOL `ON SIZE ERROR` must not become silent clamping |
| `FP-REDEF-05` | One storage field, multiple views | Duplicated REDEFINES state diverges on first write |
| `FP-EBCDIC-06` | Sort and compare by cp037 bytes, not Unicode | `String.compareTo` reorders uppercase, lowercase and digits |
| `FP-NOFLOAT-07` | No `double`, `float` or double-based parsing on money | Binary floats cannot represent cents |
| `FP-GOLDEN-09` | Record the tie or ordering vector in the class | A reviewer must be able to reproduce the parity claim |

## 1. Read the PICTURE before writing Java

Count the `9`s for precision and the digits after `V` for scale. `S` is a sign,
not a digit. `COMP-3` is storage, not a type.

| PICTURE | digits | scale | COMP-3 bytes | exact range |
|---|---:|---:|---:|---|
| `S9(9)V99` | 11 | 2 | 6 | ±999,999,999.99 |
| `S9(13)V99` | 15 | 2 | 8 | ±9,999,999,999,999.99 |
| `S9(5)V999` | 8 | 3 | 5 | ±99,999.999 |
| `S9(7)V99` | 9 | 2 | 5 | ±9,999,999.99 |

`COMP-3` byte length is `(digits + 2) / 2`, integer division: one digit per
nibble plus a sign nibble, padded to a whole byte. Emit the three constants so a
reviewer can check the arithmetic without opening the copybook:

```java
private static final int LEGACY_PACKED_DIGITS = 11;
private static final int LEGACY_PACKED_SCALE = 2;
private static final int LEGACY_PACKED_BYTES = 6;   // (11 + 2) / 2
```

Never infer scale from a value. `1000` can be `PIC 9(4)`, `PIC 9(2)V99` or
`PIC 9(7)V99`; only the PICTURE decides.

## 2. COMP-3 is bytes, not a number

Each byte holds two nibbles, most significant first. The final nibble is the
sign: `C` or `F` positive, `D` negative. A 5-byte field carries 9 digits.

Decode by walking the nibbles and constructing `new BigDecimal(unscaled, scale)`;
encode by stripping the decimal point, padding to `digits`, appending the sign
nibble and padding to an even nibble count. Keep the bytes in one field and
decode at the boundary, so a write through one view is visible through the
other.

## 3. The receiver decides rounding

The target field, not the expression, chooses the mode:

| COBOL receiver | Java |
|---|---|
| no `ROUNDED` | `value.setScale(scale, RoundingMode.DOWN)` |
| `ROUNDED` | `value.setScale(scale, RoundingMode.HALF_UP)` |
| `DIVIDE ... GIVING` | `divide(divisor, MathContext.DECIMAL128)` first, then setScale |
| intermediate result with a wider PIC | keep full precision; round only at the receiver |

`HALF_UP` in Java means nearest with ties away from zero, which matches COBOL
`ROUNDED` for negative values too: `-0.0005` at scale 3 becomes `-0.001`.
`HALF_EVEN` (banker's rounding) is never correct here and must not appear.

Do not pre-round with `Math.round`, `doubleValue()` or `stripTrailingZeros()`.
One final `setScale` per receiver is the rule.

## 4. Size errors throw

The receiver's limit is `10^(digits - scale)`, exclusive. A value equal to the
limit already overflows. Guard the input and the result, and model COBOL's
`ON SIZE ERROR` as an exception rather than a clamp, because a clamped balance
reconciles to the wrong number forever:

```java
private static final BigDecimal LEGACY_MAX = new BigDecimal("1000000000.00");

private static void requireInRange(BigDecimal value) {
    if (value.abs().compareTo(LEGACY_MAX) >= 0) {
        throw new CobolSizeErrorException("WS-FEE exceeds PIC S9(9)V99");
    }
}
```

Subclass `ArithmeticException` so existing transaction boundaries treat it as a
fatal arithmetic fault.

## 5. REDEFINES is one storage, two views

`REDEFINES` overlays the same bytes. Two Java fields are two copies; writing the
packed view leaves the text view stale. Keep one `byte[]` sized from the packed
field, expose accessors that decode on read, and state the target in a comment:

```java
/** redefines WS-AMOUNT-REC: one 5-byte storage, packed and text views. */
private final byte[] storage = new byte[5];

public BigDecimal packedView() { ... }   // S9(7)V99 COMP-3
public String textView() { return new String(storage, Charset.forName("IBM037")); }
```

Text views of `PIC X` data are EBCDIC, not ISO-8859-1 and not UTF-8.

## 6. EBCDIC collation is not Unicode

cp037 orders lowercase before uppercase and letters before digits; Unicode does
the opposite. For `alpha`, `BRAVO`, `Zulu`, `2ND`, cp037 ascending is
`alpha, BRAVO, Zulu, 2ND`. Never use `String.compareTo`, `compareToIgnoreCase`
or `Collator` for a legacy key. Encode with `Charset.forName("IBM037")` and
compare unsigned bytes:

```java
private static final Charset LEGACY_CHARSET = Charset.forName("IBM037");

public static List<String> sortLegacy(List<String> names) {
    return names.stream()
        .sorted(Comparator.comparing(
            name -> name.getBytes(LEGACY_CHARSET), Arrays::compareUnsigned))
        .toList();
}
```

Keep a golden ordering vector in the class so the next maintainer can see the
expected order without a mainframe.

## 7. Forbidden constructs

- `double`, `float`, `Double`, `Float` anywhere near money.
- `Double.parseDouble`, `Float.parseFloat`, `BigDecimal.valueOf(double)`.
- `RoundingMode.HALF_EVEN`, `Math.round`, `Math.abs` on monetary values.
- `String.compareTo` / `Collator` for EBCDIC keys.
- Two independent fields for a REDEFINES pair.
- A `setScale` without an explicit `RoundingMode`.

## 8. Self-check before returning

Run the bundled validator against the module you produced:

```bash
python .claude/skills/cobol-financial-precision/scripts/validate.py \
  --java path/to/Service.java \
  --manifest evals/manifest.json --entry S1-packed-truncation \
  --snippet evals/snippets/S1-PACKED-TRUNCATION.cbl
```

It checks the constants, byte arithmetic, rounding mode, size guard, REDEFINES
shape, EBCDIC comparator and forbidden constructs, and prints one JSON object
with a check per rule. A non-zero exit means at least one check failed; fix the
code rather than the check.

If a PICTURE cannot be decoded or a line cannot be cited, stop and report the
gap. Guessing a scale is how a modernization project loses money.
