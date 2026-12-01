package com.acme.modernized;

import java.nio.charset.Charset;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

/**
 * Modernized from IBM Enterprise COBOL.
 *
 * @legacy-program CBACT01C
 * @legacy-file CBACT01C.cbl
 * @legacy-paragraph 2000-SORT-REPORT
 * @legacy-lines 7-12
 * @legacy-source-sha256 5659d612672ee8108c7deaf5d7881bc7568512a9678fcf0fbe818f3e4605db49
 * @modernization-rules FP-EBCDIC-06, FP-NOFLOAT-07
 * @review-status reviewed
 */
public final class NameSortService {

    private static final Charset LEGACY_CHARSET = Charset.forName("IBM037");

    /**
     * cp037 ascending: lowercase (0x81-0xA9), uppercase (0xC1-0xE9),
     * digits (0xF0-0xF9). This vector is the audit proof for the sort key.
     */
    static final List<String> GOLDEN_ORDER = List.of("alpha", "BRAVO", "Zulu", "2ND");

    /**
     * @legacy-paragraph 2000-SORT-REPORT
     * @legacy-lines 7-12
     */
    public static List<String> sortLegacy(List<String> names) {
        return names.stream()
                .sorted(Comparator.comparing(
                        name -> name.getBytes(LEGACY_CHARSET),
                        Arrays::compareUnsigned))
                .toList();
    }
}
