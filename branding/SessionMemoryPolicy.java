package ru.playsoftware.j2meloader.sessions;

/**
 * Pure RAM admission policy. Profiles are unlimited; this only bounds live game processes.
 */
public final class SessionMemoryPolicy {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;

    private SessionMemoryPolicy() { }

    public static int activeSessionLimit(long totalBytes, long availableBytes,
                                         boolean lowMemory, boolean lowRamPriority,
                                         int processLanes) {
        if (processLanes < 1 || totalBytes <= 0 || availableBytes < 0) return 0;

        int hardwareBudget;
        if (totalBytes <= 3L * GB) hardwareBudget = 1;
        else if (totalBytes <= 4L * GB) hardwareBudget = 1;
        else if (totalBytes <= 6L * GB) hardwareBudget = lowRamPriority ? 1 : 2;
        else if (totalBytes <= 8L * GB) hardwareBudget = lowRamPriority ? 2 : 3;
        else if (totalBytes <= 12L * GB) hardwareBudget = lowRamPriority ? 3 : 4;
        else if (totalBytes <= 16L * GB) hardwareBudget = lowRamPriority ? 4 : 6;
        else hardwareBudget = lowRamPriority ? 6 : 10;

        if (lowMemory || availableBytes < 220L * MB) return 0;

        int availableBudget;
        if (availableBytes < 750L * MB) availableBudget = 1;
        else if (availableBytes < 1200L * MB) availableBudget = 2;
        else if (availableBytes < 1800L * MB) availableBudget = 3;
        else if (availableBytes < 2500L * MB) availableBudget = 4;
        else if (availableBytes < 3500L * MB) availableBudget = 6;
        else availableBudget = processLanes;

        return Math.max(0, Math.min(processLanes,
            Math.min(hardwareBudget, availableBudget)));
    }
}
