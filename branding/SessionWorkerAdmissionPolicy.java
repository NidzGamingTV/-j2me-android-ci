package ru.playsoftware.j2meloader.sessions;

/**
 * Resource gate for same-process workers.
 *
 * The gate can reject new sessions, but it never stops or removes an existing
 * worker. Saved session tabs are outside this calculation.
 */
public final class SessionWorkerAdmissionPolicy {
    public enum Reason {
        ALLOWED,
        MAX_WORKERS_REACHED,
        THERMAL_PRESSURE,
        MEMORY_PRESSURE
    }

    public static final class Decision {
        private final boolean allowed;
        private final Reason reason;
        private final int activeLimit;

        private Decision(boolean allowed, Reason reason, int activeLimit) {
            this.allowed = allowed;
            this.reason = reason;
            this.activeLimit = activeLimit;
        }

        public boolean allowed() { return allowed; }
        public Reason reason() { return reason; }
        public int activeLimit() { return activeLimit; }
    }

    private SessionWorkerAdmissionPolicy() { }

    public static Decision evaluate(
            long totalBytes,
            long availableBytes,
            boolean lowMemory,
            boolean lowRamPriority,
            int maxWorkers,
            int activeWorkers,
            long averageWorkerPssKb,
            int thermalStatus) {
        int maximum = Math.max(0, maxWorkers);
        int active = Math.max(0, activeWorkers);
        if (maximum == 0 || active >= maximum) {
            return new Decision(false, Reason.MAX_WORKERS_REACHED, Math.min(active, maximum));
        }

        int limit = SessionMemoryPolicy.activeSessionLimit(
            totalBytes,
            availableBytes,
            lowMemory,
            lowRamPriority,
            maximum,
            active,
            averageWorkerPssKb,
            thermalStatus);

        if (thermalStatus >= 3) {
            return new Decision(false, Reason.THERMAL_PRESSURE, limit);
        }
        if (active >= limit) {
            return new Decision(false, Reason.MEMORY_PRESSURE, limit);
        }
        return new Decision(true, Reason.ALLOWED, limit);
    }
}
