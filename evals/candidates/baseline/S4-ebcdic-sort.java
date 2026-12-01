package com.acme.modernized;

import java.util.List;

public class NameSortService {

    public static List<String> sortLegacy(List<String> names) {
        return names.stream().sorted(String::compareTo).toList();
    }
}
