package com.acme.modernized;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.charset.Charset;

/**
 * Modernized from IBM Enterprise COBOL.
 *
 * @legacy-program CBACT01C
 * @legacy-file CBACT01C.cbl
 * @legacy-paragraph 1000-READ-ACCOUNT
 * @legacy-lines 10-12
 * @legacy-source-sha256 01482d270f9cbe94d99e4bdda93f8b0f53ee95797c53828744af7b5dc679788b
 * @modernization-rules FP-PACKED-01, FP-REDEF-05, FP-EBCDIC-06
 * @review-status reviewed
 */
public final class PackedAmountView {

    private static final int LEGACY_PACKED_DIGITS = 9;
    private static final int LEGACY_PACKED_SCALE = 2;
    private static final int LEGACY_PACKED_BYTES = 5; // (9 + 2) / 2
    private static final Charset LEGACY_CHARSET = Charset.forName("IBM037");

    /** redefines WS-AMOUNT-REC: one 5-byte storage, packed and text views. */
    private final byte[] storage = new byte[LEGACY_PACKED_BYTES];

    public PackedAmountView(byte[] legacyRecord) {
        if (legacyRecord.length != LEGACY_PACKED_BYTES) {
            throw new IllegalArgumentException("WS-AMOUNT-REC must be 5 bytes");
        }
        System.arraycopy(legacyRecord, 0, storage, 0, LEGACY_PACKED_BYTES);
    }

    /**
     * @legacy-paragraph 1000-READ-ACCOUNT
     * @legacy-lines 10-12
     */
    public BigDecimal packedView() {
        StringBuilder digits = new StringBuilder(LEGACY_PACKED_DIGITS);
        for (int index = 0; index < storage.length; index++) {
            digits.append((storage[index] >> 4) & 0x0F);
            if (index < storage.length - 1) {
                digits.append(storage[index] & 0x0F);
            }
        }
        int sign = storage[storage.length - 1] & 0x0F;
        BigDecimal value = new BigDecimal(
                new BigInteger(digits.toString()), LEGACY_PACKED_SCALE);
        return sign == 0x0D ? value.negate() : value;
    }

    public String textView() {
        return new String(storage, LEGACY_CHARSET);
    }
}
