package ru.playsoftware.j2meloader.sessions;

/** Small, deterministic policy for the RoleDeck background-session service. */
public final class RoleDeckKeepAlivePolicy {
    public static final int REQUIRED_EMPTY_SNAPSHOTS = 2;

    private RoleDeckKeepAlivePolicy() { }

    public static int nextEmptySnapshots(boolean processInfoAvailable,
                                         int activeSessions,
                                         int previousEmptySnapshots) {
        if (!processInfoAvailable || activeSessions > 0) return 0;
        return Math.max(0, previousEmptySnapshots) + 1;
    }

    public static boolean shouldStop(boolean processInfoAvailable,
                                     int activeSessions,
                                     int emptySnapshots) {
        return processInfoAvailable && activeSessions <= 0
            && emptySnapshots >= REQUIRED_EMPTY_SNAPSHOTS;
    }
}
