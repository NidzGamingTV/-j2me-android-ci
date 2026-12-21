package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionWorkerRestorePolicyTest {
    private static final long GB = 1024L * 1024L * 1024L;

    @Test public void requiresSystemReserveAndOneWorkerEstimate() {
        assertFalse(SessionWorkerRestorePolicy.canLaunch(600L * 1024L * 1024L, 2 * GB, 0, -1));
        assertTrue(SessionWorkerRestorePolicy.canLaunch(900L * 1024L * 1024L, 2 * GB, 0, -1));
    }

    @Test public void raisesAdmissionThresholdAsWorkerCountGrows() {
        assertTrue(SessionWorkerRestorePolicy.canLaunch(900L * 1024L * 1024L, 2 * GB, 0, -1));
        assertFalse(SessionWorkerRestorePolicy.canLaunch(900L * 1024L * 1024L, 2 * GB, 20, -1));
    }

    @Test public void severeThermalPressureBlocksNewWorkers() {
        assertFalse(SessionWorkerRestorePolicy.canLaunch(8 * GB, 8 * GB, 0,
            SessionWorkerRestorePolicy.SEVERE_THERMAL_STATUS));
    }

    @Test public void invalidMeasurementsFailClosed() {
        assertFalse(SessionWorkerRestorePolicy.canLaunch(-1, 8 * GB, 0, -1));
        assertFalse(SessionWorkerRestorePolicy.canLaunch(2 * GB, 0, 0, -1));
    }
}
