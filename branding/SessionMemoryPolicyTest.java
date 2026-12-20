package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

public final class SessionMemoryPolicyTest {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;

    @Test public void lowRamDeviceKeepsOneLiveSessionAndUnlimitedSavedProfiles() {
        assertEquals(1, SessionMemoryPolicy.activeSessionLimit(
            2L * GB, 1200L * MB, false, true, 12));
    }

    @Test public void lowRamPriorityReducesConcurrentSessionsOnLargerDevices() {
        assertEquals(2, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, true, 12));
        assertEquals(3, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false, 12));
    }

    @Test public void balancedModeStillRespectsAvailableMemory() {
        assertEquals(1, SessionMemoryPolicy.activeSessionLimit(
            16L * GB, 600L * MB, false, false, 12));
    }

    @Test public void criticalMemoryPressureBlocksNewSessions() {
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            4L * GB, 180L * MB, false, true, 12));
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 2L * GB, true, false, 12));
    }

    @Test public void laneCountAlwaysCapsTheResult() {
        assertEquals(2, SessionMemoryPolicy.activeSessionLimit(
            16L * GB, 5L * GB, false, false, 2));
    }
}
