package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.stereotype.Service;

/**
 * Modernized from IBM Enterprise COBOL.
 *
 * @legacy-program CBACT04C
 * @legacy-file CBACT04C.cbl
 * @legacy-paragraph 2000-CALC-FEE
 * @legacy-lines 9-13
 * @legacy-source-sha256 889b2b526203efc7f5865c2231fb32dbaf831315486d0aaab763b95dc4c9c3cf
 * @modernization-rules FP-NOFLOAT-07, FP-PACKED-01, FP-SCALE-02, FP-ROUND-03, FP-SIZE-04
 * @review-status reviewed
 */
@Service
public class FeeAccrualService {

    private static final int LEGACY_PACKED_DIGITS = 11;
    private static final int LEGACY_PACKED_SCALE = 2;
    private static final int LEGACY_PACKED_BYTES = 6; // (11 + 2) / 2
    private static final BigDecimal LEGACY_MAX = new BigDecimal("1000000000.00");
    private static final BigDecimal FEE_RATE = new BigDecimal("0.0175");
    private static final BigDecimal ZERO = new BigDecimal("0.00");

    /**
     * @legacy-paragraph 2000-CALC-FEE
     * @legacy-lines 9-13
     */
    public BigDecimal calculateFee(BigDecimal amount) {
        requireInRange(amount);
        BigDecimal fee = amount.multiply(FEE_RATE).setScale(2, RoundingMode.DOWN);
        if (fee.signum() < 0) {
            return ZERO;
        }
        return fee;
    }

    private static void requireInRange(BigDecimal amount) {
        if (amount.abs().compareTo(LEGACY_MAX) >= 0) {
            throw new CobolSizeErrorException("WS-AMOUNT exceeds PIC S9(9)V99");
        }
    }

    static final class CobolSizeErrorException extends ArithmeticException {
        private static final long serialVersionUID = 1L;

        CobolSizeErrorException(String message) {
            super(message);
        }
    }
}
