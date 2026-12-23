package ru.playsoftware.j2meloader.sessions;

/**
 * Adaptive admission policy for live game processes.
 *
 * Saved profile records are never limited here. The only hard upper bound is
 * the number of independently declared Android runtime lanes. Memory and heat
 * are evaluated again before every new process is launched.
 */
public final class SessionMemoryPolicy {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;

    private static final long ABSOLUTE_LAUNCH_FLOOR_MB = 320L;
    private static final long LOW_MEMORY_RESERVE_MB = 320L;
    private static final long MIN_PROJECTED_SESSION_MB = 160L;
    private static final long MAX_PROJECTED_SESSION_MB = 768L;

    private static final int THERMAL_LIGHT = 1;
    private static final int THERMAL_MODERATE = 2;
    private static final int THERMAL_SEVERE = 3;

    private SessionMemoryPolicy() { }

    /** Compatibility overload for callers without process PSS; uses a conservative 128 MiB estimate. */
    public static int activeSessionLimit(long totalBytes, long availableBytes,
                                         boolean lowMemory, boolean lowRamPriority,
                                         int processLanes) {
        return activeSessionLimit(totalBytes, availableBytes, lowMemory, lowRamPriority,
            processLanes, 0, 128L * 1024L, 0);
    }

    /**
     * Returns the maximum number of live sessions supported by the current
     * memory/thermal snapshot. Existing sessions are never counted as closed
     * just because the current budget has fallen below their count.
     *
     * Android's lowMemory signal is a soft pressure input, not an automatic
     * zero-session gate. It increases the protected reserve. A new launch is
     * blocked only when the hard free-memory floor is reached, projected
     * headroom is exhausted, or thermal pressure is severe.
     */
    public static int activeSessionLimit(long totalBytes, long availableBytes,
                                         boolean lowMemory, boolean lowRamPriority,
                                         int processLanes, int activeSessions,
                                         long averageSessionPssKb, int thermalStatus) {
        if (processLanes < 1) return 0;

        int active = Math.max(0, Math.min(activeSessions, processLanes));
        // Unknown device-memory data must not erase/under-report already-live sessions.
        if (totalBytes <= 0L || availableBytes < 0L) return active;

        // Severe thermal pressure blocks new launches but never kills existing games.
        if (thermalStatus >= THERMAL_SEVERE) return active;

        long availableMb = availableBytes / MB;
        if (availableMb < ABSOLUTE_LAUNCH_FLOOR_MB) return active;

        long reserveMb = protectedSystemReserveMb(totalBytes, lowRamPriority);
        if (lowMemory) reserveMb += LOW_MEMORY_RESERVE_MB;

        if (thermalStatus == THERMAL_LIGHT) {
            reserveMb += 96L;
        } else if (thermalStatus == THERMAL_MODERATE) {
            reserveMb += 256L;
        }

        long projectedSessionMb = projectedSessionCostMb(
            averageSessionPssKb, lowRamPriority);
        long headroomMb = Math.max(0L, availableMb - reserveMb);
        int additionalSlots = (int) Math.min(
            Math.max(0, processLanes - active),
            headroomMb / Math.max(1L, projectedSessionMb));

        // Low RAM Priority changes the reserve/estimate only; there is no
        // fixed two-, three-, or other hardware-tier session ceiling.
        return Math.min(processLanes, active + additionalSlots);
    }

    public static long projectedSessionCostMb(long averageSessionPssKb,
                                                boolean lowRamPriority) {
        if (averageSessionPssKb <= 0L) return 256L;

        // Divide before rounding so Long.MAX_VALUE cannot overflow on +1023.
        long measuredMb = averageSessionPssKb / 1024L;
        if (averageSessionPssKb % 1024L != 0L) measuredMb++;
        measuredMb = Math.max(1L, measuredMb);

        long multiplier = lowRamPriority ? 3L : 2L;
        // Saturate before multiplying. PSS is supplied by Android and must never
        // wrap a very large/invalid value into a negative projected cost.
        long saturationThreshold =
            (MAX_PROJECTED_SESSION_MB + multiplier - 1L) / multiplier;
        if (measuredMb >= saturationThreshold) return MAX_PROJECTED_SESSION_MB;

        long projected = measuredMb * multiplier;
        return Math.max(MIN_PROJECTED_SESSION_MB,
            Math.min(MAX_PROJECTED_SESSION_MB, projected));
    }

    public static long protectedSystemReserveMb(long totalBytes, boolean lowRamPriority) {
        long gb = totalBytes / GB;
        if (lowRamPriority) {
            if (gb <= 3L) return 520L;
            if (gb <= 4L) return 560L;
            if (gb <= 6L) return 640L;
            if (gb <= 8L) return 720L;
            if (gb <= 12L) return 800L;
            return 880L;
        }

        if (gb <= 3L) return 420L;
        if (gb <= 4L) return 460L;
        if (gb <= 6L) return 500L;
        if (gb <= 8L) return 560L;
        if (gb <= 12L) return 640L;
        return 720L;
    }
}
