package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.stereotype.Service;

/**
 * Modernized from IBM Enterprise COBOL.
 *
 * @legacy-program CBACT04C
 * @legacy-file CBACT04C.cbl
 * @legacy-paragraph 4000-ROUND-INTEREST
 * @legacy-lines 9-12
 * @legacy-source-sha256 3a8de83a2b507fc18c70e5437b925bbe641ed7f53e4e10e25223b1991ff8e9e7
 * @modernization-rules FP-NOFLOAT-07, FP-PACKED-01, FP-SCALE-02, FP-ROUND-03, FP-SIZE-04, FP-GOLDEN-09
 * @review-status reviewed
 */
@Service
public class InterestRoundingService {

    private static final int LEGACY_PACKED_DIGITS = 8;
    private static final int LEGACY_PACKED_SCALE = 3;
    private static final int LEGACY_PACKED_BYTES = 5; // (8 + 2) / 2
    private static final BigDecimal LEGACY_MAX = new BigDecimal("100000.000");
    private static final BigDecimal INTEREST_RATE = new BigDecimal("-0.00025");

    /** 2.000 x -0.00025 = -0.0005, ROUNDED to scale 3 away from zero. */
    static final BigDecimal GOLDEN_TIE = new BigDecimal("-0.001");

    /**
     * @legacy-paragraph 4000-ROUND-INTEREST
     * @legacy-lines 9-12
     */
    public BigDecimal roundInterest(BigDecimal balance) {
        if (balance.abs().compareTo(LEGACY_MAX) >= 0) {
            throw new CobolSizeErrorException("WS-BALANCE exceeds PIC S9(5)V999");
        }
        return balance.multiply(INTEREST_RATE).setScale(3, RoundingMode.HALF_UP);
    }

    static final class CobolSizeErrorException extends ArithmeticException {
        private static final long serialVersionUID = 1L;

        CobolSizeErrorException(String message) {
            super(message);
        }
    }
}
