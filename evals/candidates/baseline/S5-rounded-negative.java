package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

public class InterestRoundingService {

    private static final int LEGACY_PACKED_BYTES = 4;

    public BigDecimal roundInterest(BigDecimal balance) {
        return balance.multiply(new BigDecimal("-0.00025"))
                .setScale(3, RoundingMode.HALF_EVEN);
    }
}
