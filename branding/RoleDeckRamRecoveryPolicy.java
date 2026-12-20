package ru.playsoftware.j2meloader.sessions;

/** Pure policy for low-stutter, pressure-aware RoleDeck heap recovery. */
public final class RoleDeckRamRecoveryPolicy {
    public static final int DEFAULT_COOLDOWN_MINUTES = 5;
    public static final int MIN_COOLDOWN_MINUTES = 1;
    public static final int MAX_COOLDOWN_MINUTES = 30;

    // Android ComponentCallbacks2 levels, kept literal for framework-independent tests.
    public static final int TRIM_MEMORY_RUNNING_CRITICAL = 15;
    public static final int TRIM_MEMORY_UI_HIDDEN = 20;
    public static final int TRIM_MEMORY_BACKGROUND = 40;

    private static final long MINUTE_MS = 60_000L;

    private RoleDeckRamRecoveryPolicy() { }

    /**
     * Never collect just because the user switches tabs or leaves the UI.
     * Trigger only on critical foreground pressure or more severe background pressure.
     */
    public static boolean shouldRecoverAutomatically(boolean enabled, int trimLevel) {
        if (!enabled || trimLevel == TRIM_MEMORY_UI_HIDDEN) return false;
        return trimLevel >= TRIM_MEMORY_RUNNING_CRITICAL;
    }

    public static int clampCooldownMinutes(int minutes) {
        return Math.max(MIN_COOLDOWN_MINUTES, Math.min(MAX_COOLDOWN_MINUTES, minutes));
    }

    public static long cooldownMillis(int minutes) {
        return clampCooldownMinutes(minutes) * MINUTE_MS;
    }

    /** Monotonic-clock cooldown check. A clock rollback must not trigger recovery. */
    public static boolean cooldownElapsed(long nowElapsedMs, long lastElapsedMs,
                                          long cooldownMs) {
        if (lastElapsedMs <= 0L) return true;
        if (nowElapsedMs < lastElapsedMs) return false;
        return nowElapsedMs - lastElapsedMs >= Math.max(0L, cooldownMs);
    }
}
