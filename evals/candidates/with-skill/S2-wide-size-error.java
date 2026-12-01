package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.stereotype.Service;

/**
 * Modernized from IBM Enterprise COBOL.
 *
 * @legacy-program CBTRN02C
 * @legacy-file CBTRN02C.cbl
 * @legacy-paragraph 3000-POST-TRANSACTION
 * @legacy-lines 9-13
 * @legacy-source-sha256 73e9407617ecc8bbf2049064a14fc32cb9d599c84204a71353bc9983fe0a78ae
 * @modernization-rules FP-NOFLOAT-07, FP-PACKED-01, FP-SCALE-02, FP-ROUND-03, FP-SIZE-04
 * @review-status reviewed
 */
@Service
public class TransactionPostingService {

    private static final int LEGACY_PACKED_DIGITS = 15;
    private static final int LEGACY_PACKED_SCALE = 2;
    private static final int LEGACY_PACKED_BYTES = 8; // (15 + 2) / 2
    private static final BigDecimal LEGACY_MAX = new BigDecimal("10000000000000.00");

    /**
     * @legacy-paragraph 3000-POST-TRANSACTION
     * @legacy-lines 9-13
     */
    public BigDecimal postTransaction(BigDecimal balance, BigDecimal amount) {
        requireInRange(balance);
        requireInRange(amount);
        BigDecimal posted = balance.add(amount).setScale(2, RoundingMode.DOWN);
        requireInRange(posted);
        return posted;
    }

    private static void requireInRange(BigDecimal value) {
        if (value.abs().compareTo(LEGACY_MAX) >= 0) {
            throw new CobolSizeErrorException("WS-BALANCE exceeds PIC S9(13)V99");
        }
    }

    static final class CobolSizeErrorException extends ArithmeticException {
        private static final long serialVersionUID = 1L;

        CobolSizeErrorException(String message) {
            super(message);
        }
    }
}
