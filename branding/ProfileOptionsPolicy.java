package ru.playsoftware.j2meloader.sessions;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/** Validation rules for per-profile network routing and explicitly invoked input macros. */
public final class ProfileOptionsPolicy {
    public static final int MAX_MACRO_KEYS = 16;
    public static final int MIN_MACRO_DELAY_MS = 80;
    public static final int MAX_MACRO_DELAY_MS = 500;

    private ProfileOptionsPolicy() { }

    public static String normalizeNetworkMode(String mode) {
        String value = mode == null ? "DIRECT" : mode.trim().toUpperCase(Locale.ROOT);
        if (!"DIRECT".equals(value) && !"HTTP".equals(value) && !"SOCKS".equals(value)) {
            throw new IllegalArgumentException("Network mode must be DIRECT, HTTP or SOCKS.");
        }
        return value;
    }

    public static String normalizeProxyHost(String host) {
        String value = host == null ? "" : host.trim();
        if (value.length() > 253 || value.indexOf('@') >= 0 || value.contains("://")
                || !value.matches("[A-Za-z0-9._:-]*") || value.startsWith(".")
                || value.endsWith(".") || value.contains("..")) {
            throw new IllegalArgumentException("Enter a host name or IP address without a scheme or credentials.");
        }
        return value;
    }

    public static boolean isValidProxy(String mode, String host, int port) {
        try {
            String normalizedMode = normalizeNetworkMode(mode);
            String normalizedHost = normalizeProxyHost(host);
            if ("DIRECT".equals(normalizedMode)) return true;
            return !normalizedHost.isEmpty() && port >= 1 && port <= 65535;
        } catch (IllegalArgumentException ignored) {
            return false;
        }
    }

    public static String normalizeMacro(String sequence) {
        if (sequence == null || sequence.trim().isEmpty()) return "";
        String[] parts = sequence.split(",", -1);
        if (parts.length > MAX_MACRO_KEYS) {
            throw new IllegalArgumentException("A macro can contain at most " + MAX_MACRO_KEYS + " key presses.");
        }
        List<String> normalized = new ArrayList<>();
        for (String part : parts) {
            String token = part.trim().toUpperCase(Locale.ROOT);
            if (!isSupportedMacroKey(token)) {
                throw new IllegalArgumentException("Unsupported macro key: " + part.trim());
            }
            normalized.add(token);
        }
        return join(normalized);
    }

    public static List<String> parseMacro(String sequence) {
        String normalized = normalizeMacro(sequence);
        if (normalized.isEmpty()) return Collections.emptyList();
        String[] values = normalized.split(",");
        List<String> result = new ArrayList<>(values.length);
        Collections.addAll(result, values);
        return Collections.unmodifiableList(result);
    }

    public static boolean isSupportedMacroKey(String key) {
        if (key == null) return false;
        switch (key) {
            case "UP":
            case "DOWN":
            case "LEFT":
            case "RIGHT":
            case "FIRE":
            case "A":
            case "B":
            case "SOFT_LEFT":
            case "SOFT_RIGHT":
                return true;
            default:
                return key.length() == 1 && key.charAt(0) >= '0' && key.charAt(0) <= '9';
        }
    }

    public static int normalizeMacroDelay(int delayMs) {
        if (delayMs < MIN_MACRO_DELAY_MS || delayMs > MAX_MACRO_DELAY_MS) {
            throw new IllegalArgumentException("Macro delay must be between 80 and 500 milliseconds.");
        }
        return delayMs;
    }

    private static String join(List<String> values) {
        StringBuilder result = new StringBuilder();
        for (String value : values) {
            if (result.length() > 0) result.append(',');
            result.append(value);
        }
        return result.toString();
    }
}
