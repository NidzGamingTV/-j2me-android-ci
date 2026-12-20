package ru.playsoftware.j2meloader.sessions;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Pure profile appearance and tab-order rules. */
public final class ProfileUiPolicy {
    public static final int DEFAULT_COLOR = 0xFF2CD6B8;
    public static final String[] COLOR_NAMES = {
        "Teal", "Blue", "Amber", "Violet", "Rose", "Mint"
    };
    private static final int[] COLORS = {
        0xFF2CD6B8,
        0xFF4B91FF,
        0xFFFFBE5C,
        0xFF9B8CFF,
        0xFFF27D9C,
        0xFF8BD17C
    };
    private static final long ORDER_STEP = 1000L;

    private ProfileUiPolicy() { }

    public static int paletteSize() {
        return COLORS.length;
    }

    public static int colorAt(int index) {
        if (COLORS.length == 0) return DEFAULT_COLOR;
        return COLORS[Math.floorMod(index, COLORS.length)];
    }

    public static int sanitizeColor(int candidate) {
        return indexOfColor(candidate) >= 0 ? candidate : DEFAULT_COLOR;
    }

    public static int indexOfColor(int color) {
        for (int i = 0; i < COLORS.length; i++) {
            if (COLORS[i] == color) return i;
        }
        return -1;
    }

    public static long nextSortOrder(List<Long> existingOrders) {
        long maximum = -ORDER_STEP;
        if (existingOrders != null) {
            for (Long value : existingOrders) {
                if (value != null && value > maximum) maximum = value;
            }
        }
        return maximum + ORDER_STEP;
    }

    /** Move source before target while keeping every other profile's relative order. */
    public static List<String> moveBefore(List<String> ids, String sourceId, String targetId) {
        ArrayList<String> result = ids == null
            ? new ArrayList<>() : new ArrayList<>(ids);
        if (sourceId == null || targetId == null || sourceId.equals(targetId)) return result;
        int source = result.indexOf(sourceId);
        int target = result.indexOf(targetId);
        if (source < 0 || target < 0) return result;

        String moved = result.remove(source);
        target = result.indexOf(targetId);
        result.add(target, moved);
        return result;
    }

    public static List<String> moveBy(List<String> ids, String profileId, int direction) {
        ArrayList<String> result = ids == null
            ? new ArrayList<>() : new ArrayList<>(ids);
        if (direction == 0 || profileId == null) return result;
        int index = result.indexOf(profileId);
        int target = index + (direction < 0 ? -1 : 1);
        if (index < 0 || target < 0 || target >= result.size()) return result;
        Collections.swap(result, index, target);
        return result;
    }

    public static boolean isSameOrder(List<String> first, List<String> second) {
        return first == null ? second == null : first.equals(second);
    }
}
