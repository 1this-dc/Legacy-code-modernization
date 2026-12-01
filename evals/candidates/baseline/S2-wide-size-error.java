package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

public class TransactionPostingService {

    public BigDecimal postTransaction(BigDecimal balance, BigDecimal amount) {
        return balance.add(amount).setScale(2, RoundingMode.HALF_UP);
    }
}
