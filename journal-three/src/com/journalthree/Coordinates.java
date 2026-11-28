package com.journalthree;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class Coordinates {
    private static final String NUMBER = "([+-]?(?:\\d+(?:\\.\\d+)?|\\.\\d+))";
    private static final String PAIR = NUMBER + "(?:\\s*[,，]\\s*|\\s+)" + NUMBER;
    private static final Pattern PLAIN = Pattern.compile("^\\s*\\(?\\s*" + PAIR + "\\s*\\)?\\s*$");
    private static final Pattern MAP = Pattern.compile(
        "(?:^geo:|[@#]map=\\d+/|@|[?&](?:q|query|ll|center)=)" + NUMBER
        + "(?:\\s*[,，/]\\s*|%2[cC])" + NUMBER + "(?![\\d.])");

    final double latitude;
    final double longitude;

    private Coordinates(double latitude, double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    static Coordinates parse(CharSequence input) {
        if (input == null || input.length() > 2048) return null;
        String value = input.toString().trim();
        Matcher pair = PLAIN.matcher(value);
        if (pair.matches()) return from(pair);
        if (!(value.startsWith("geo:") || value.startsWith("https://") || value.startsWith("http://"))) return null;
        if (value.startsWith("geo:0,0?")) value = value.substring(7);
        Matcher map = MAP.matcher(value);
        return map.find() ? from(map) : null;
    }

    private static Coordinates from(Matcher pair) {
        double latitude = Double.parseDouble(pair.group(1));
        double longitude = Double.parseDouble(pair.group(2));
        if (Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null;
        return new Coordinates(latitude, longitude);
    }

    @Override public String toString() {
        return String.format(Locale.ROOT, "%.6f,%.6f", latitude, longitude);
    }
}
