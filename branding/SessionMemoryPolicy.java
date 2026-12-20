package ru.playsoftware.j2meloader.sessions;

/**
 * RAM and thermal admission policy. PSS is an estimate, not a guarantee against OS reclamation.
 */
public final class SessionMemoryPolicy {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;
    private static final int THERMAL_MODERATE = 2;
    private static final int THERMAL_SEVERE = 3;

    private SessionMemoryPolicy() { }

    /** Compatibility policy retained for callers/tests without live process telemetry. */
    public static int activeSessionLimit(long totalBytes, long availableBytes,
                                         boolean lowMemory, boolean lowRamPriority,
                                         int processLanes) {
        if (processLanes < 1 || totalBytes <= 0 || availableBytes < 0) return 0;

        int budget = hardwareBudget(totalBytes, lowRamPriority);
        if (lowMemory || availableBytes < 220L * MB) return 0;
        int availableBudget;
        if (availableBytes < 750L * MB) availableBudget = 1;
        else if (availableBytes < 1200L * MB) availableBudget = 2;
        else if (availableBytes < 1800L * MB) availableBudget = 3;
        else if (availableBytes < 2500L * MB) availableBudget = 4;
        else if (availableBytes < 3500L * MB) availableBudget = 6;
        else availableBudget = processLanes;
        return Math.max(0, Math.min(processLanes, Math.min(budget, availableBudget)));
    }

    /**
     * Dynamic policy. The available-memory reserve is protected first, then measured
     * average session PSS estimates how many additional game processes can fit.
     * Existing sessions are not forcibly killed by this calculation.
     */
    public static int activeSessionLimit(long totalBytes, long availableBytes,
                                         boolean lowMemory, boolean lowRamPriority,
                                         int processLanes, int activeSessions,
                                         long averageSessionPssKb, int thermalStatus) {
        if (processLanes < 1 || totalBytes <= 0 || availableBytes < 0) return 0;

        int hardwareBudget = hardwareBudget(totalBytes, lowRamPriority);
        int active = Math.max(0, Math.min(activeSessions, processLanes));

        // Severe heat: keep existing sessions, but do not admit another game.
        if (thermalStatus >= THERMAL_SEVERE) return Math.min(hardwareBudget, active);

        // Moderate heat lowers the capacity ceiling by one where possible.
        if (thermalStatus == THERMAL_MODERATE) {
            hardwareBudget = Math.max(1, hardwareBudget - 1);
        }

        // A low-memory signal blocks new launches without pretending live tasks vanished.
        if (lowMemory || availableBytes < 220L * MB) {
            return Math.min(hardwareBudget, active);
        }

        long totalGb = totalBytes / GB;
        long reserveMb;
        if (lowRamPriority) {
            reserveMb = totalGb <= 4 ? 400L : 480L;
        } else {
            reserveMb = totalGb <= 4 ? 520L : 650L;
        }
        if (thermalStatus == 1) reserveMb += 96L;

        long sessionPssMb = averageSessionPssKb > 0
            ? Math.max(96L, Math.min(384L, averageSessionPssKb / 1024L))
            : 180L;
        long availableMb = availableBytes / MB;
        long headroomMb = Math.max(0L, availableMb - reserveMb);
        int additionalSlots = (int) Math.min(processLanes,
            headroomMb / Math.max(1L, sessionPssMb));
        int memoryBudget = active + additionalSlots;

        return Math.max(0, Math.min(processLanes,
            Math.min(hardwareBudget, memoryBudget)));
    }

    private static int hardwareBudget(long totalBytes, boolean lowRamPriority) {
        long gb = totalBytes / GB;
        if (gb <= 3) return 1;
        if (gb <= 4) return 1;
        if (gb <= 6) return lowRamPriority ? 1 : 2;
        if (gb <= 8) return lowRamPriority ? 2 : 3;
        if (gb <= 12) return lowRamPriority ? 3 : 4;
        if (gb <= 16) return lowRamPriority ? 4 : 6;
        return lowRamPriority ? 6 : 10;
    }
}
