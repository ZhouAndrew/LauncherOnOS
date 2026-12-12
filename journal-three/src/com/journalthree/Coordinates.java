package com.journalthree;

import android.net.Uri;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class Coordinates {
    private static final String NUMBER = "([+-]?(?:\\d+(?:\\.\\d+)?|\\.\\d+))";
    private static final String COMMA = "(?:\\s*[,，]\\s*|%2c)";
    private static final Pattern PLAIN = Pattern.compile("^\\s*\\(?\\s*" + NUMBER
        + "(?:" + COMMA + "|\\s+)" + NUMBER + "\\s*\\)?\\s*$", Pattern.CASE_INSENSITIVE);
    private static final Pattern URL = Pattern.compile("https://[^\\s<>\"\\u3000]+");
    private static final Pattern PIN = Pattern.compile("!3d" + NUMBER + "!4d" + NUMBER + "(?![\\d.])");
    private static final Pattern QUERY = Pattern.compile(
        "(?:[?&](?:q|query|ll|center|destination)=|/maps/(?:place|search)/|#map=\\d+/)"
            + NUMBER + "(?:" + COMMA + "|/)" + NUMBER + "(?![\\d.])", Pattern.CASE_INSENSITIVE);
    private static final Pattern GEO = Pattern.compile("^geo:" + NUMBER + COMMA + NUMBER + "(?:[;?#].*)?$",
        Pattern.CASE_INSENSITIVE);
    private static final Pattern CAMERA = Pattern.compile("@" + NUMBER + COMMA + NUMBER + "(?![\\d.])",
        Pattern.CASE_INSENSITIVE);

    final double latitude;
    final double longitude;

    private Coordinates(double latitude, double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    static Coordinates parse(CharSequence input) {
        if (input == null || input.length() > 4096) return null;
        String value = input.toString().trim();
        Matcher plain = PLAIN.matcher(value);
        if (plain.matches()) return from(plain);

        if (value.startsWith("geo:")) {
            Coordinates query = find(QUERY, value);
            if (query != null) return query;
            Matcher geo = GEO.matcher(value);
            if (!geo.matches()) return null;
            Coordinates result = from(geo);
            if (result != null && result.latitude == 0 && result.longitude == 0 && value.contains("?q=")) return null;
            return result;
        }
        String link = mapLink(value);
        if (link == null) return null;
        String decoded = Uri.decode(link);
        Coordinates pin = find(PIN, decoded);
        if (pin != null) return pin;
        Coordinates query = find(QUERY, decoded);
        return query != null ? query : find(CAMERA, decoded);
    }

    static String mapLink(CharSequence input) {
        if (input == null || input.length() > 4096) return null;
        Matcher matches = URL.matcher(input);
        while (matches.find()) {
            String link = matches.group();
            Uri uri = Uri.parse(link);
            String host = uri.getHost();
            if (host == null || uri.getUserInfo() != null) continue;
            host = host.toLowerCase(Locale.ROOT);
            if (host.equals("maps.app.goo.gl") || host.equals("maps.apple.com") || host.equals("maps.google.com")
                    || host.equals("map.baidu.com") || host.equals("surl.amap.com") || host.equals("uri.amap.com")
                    || host.equals("www.amap.com") || host.equals("openstreetmap.org") || host.equals("www.openstreetmap.org")
                    || host.equals("osm.org") || host.equals("waze.com") || host.equals("www.waze.com")
                    || ((host.equals("www.google.com") || host.equals("google.com"))
                        && uri.getPath() != null && uri.getPath().startsWith("/maps"))
                    || (host.equals("goo.gl") && uri.getPath() != null && uri.getPath().startsWith("/maps/"))) {
                return link;
            }
        }
        return null;
    }

    static String attachmentValue(CharSequence input) {
        Coordinates point = parse(input);
        return point != null ? point.toString() : mapLink(input);
    }

    private static Coordinates find(Pattern pattern, String value) {
        Matcher match = pattern.matcher(value);
        return match.find() ? from(match) : null;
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
