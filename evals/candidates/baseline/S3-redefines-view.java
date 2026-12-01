package com.acme.modernized;

import java.math.BigDecimal;

public class PackedAmountView {

    private BigDecimal packedAmount;

    public BigDecimal getPackedAmount() {
        return packedAmount;
    }

    public String getText() {
        return packedAmount.toPlainString();
    }
}
