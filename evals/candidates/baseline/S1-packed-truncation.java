package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

public class FeeAccrualService {

    private static final int LEGACY_PACKED_DIGITS = 11;
    private static final int LEGACY_PACKED_SCALE = 2;
    private static final int LEGACY_PACKED_BYTES = 5;
    private static final BigDecimal FEE_RATE = BigDecimal.valueOf(0.0175);

    public BigDecimal calculateFee(BigDecimal amount) {
        return amount.multiply(FEE_RATE).setScale(2, RoundingMode.HALF_UP);
    }
}
