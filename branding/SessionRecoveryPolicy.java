package ru.playsoftware.j2meloader.sessions;

/** Conservative timing rules for detecting an Android-reclaimed RoleDeck session. */
public final class SessionRecoveryPolicy {
    public static final String STARTING = "starting";
    public static final String RUNNING = "running";
    public static final String STOPPED = "stopped";
    public static final String INTERRUPTED = "interrupted";

    public static final long STARTUP_GRACE_MS = 20_000L;
    public static final long LAST_SEEN_GRACE_MS = 10_000L;
    public static final long MISSING_CONFIRMATION_MS = 4_500L;

    private SessionRecoveryPolicy() { }

    public static boolean shouldWaitForEvidence(String state, long laneAssignedAt,
                                                long lastSeenAt, long missingSinceAt,
                                                long now) {
        if (STARTING.equals(state) && laneAssignedAt > 0
            && now >= laneAssignedAt
            && now - laneAssignedAt < STARTUP_GRACE_MS) return true;

        if (RUNNING.equals(state) && lastSeenAt > 0
            && now >= lastSeenAt
            && now - lastSeenAt < LAST_SEEN_GRACE_MS) return true;

        return missingSinceAt > 0
            && (now < missingSinceAt
                || now - missingSinceAt < MISSING_CONFIRMATION_MS);
    }

    public static boolean shouldConfirmInterrupted(long missingSinceAt, long now) {
        return missingSinceAt > 0
            && now >= missingSinceAt
            && now - missingSinceAt >= MISSING_CONFIRMATION_MS;
    }
}
