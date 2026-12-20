package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

public final class SessionMemoryPolicyTest {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;

    @Test public void lowRamDeviceKeepsOneLiveSession() {
        assertEquals(1, SessionMemoryPolicy.activeSessionLimit(
            2L * GB, 1200L * MB, false, true, 12));
    }

    @Test public void lowRamPriorityReducesConcurrentSessionsOnLargerDevices() {
        assertEquals(2, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, true, 12));
        assertEquals(3, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false, 12));
    }

    @Test public void legacyPolicyStillHonorsAvailableMemory() {
        assertEquals(1, SessionMemoryPolicy.activeSessionLimit(
            16L * GB, 600L * MB, false, false, 12));
    }

    @Test public void dynamicPssCanReduceAdditionalSessionAdmission() {
        int lightGame = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 1400L * MB, false, false, 12, 1, 120L * 1024L, 0);
        int heavyGame = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 1400L * MB, false, false, 12, 1, 384L * 1024L, 0);
        assertEquals(3, lightGame);
        assertEquals(2, heavyGame);
    }

    @Test public void thermalModerateReducesCapacity() {
        int normal = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false, 12, 0, 180L * 1024L, 0);
        int warm = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false, 12, 0, 180L * 1024L, 2);
        assertEquals(3, normal);
        assertEquals(2, warm);
    }

    @Test public void severeThermalStateBlocksNewSessionsButKeepsCurrentCount() {
        assertEquals(1, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false, 12, 1, 180L * 1024L, 3));
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false, 12, 0, 180L * 1024L, 3));
    }

    @Test public void lowMemoryDoesNotPretendExistingSessionWasClosed() {
        assertEquals(1, SessionMemoryPolicy.activeSessionLimit(
            4L * GB, 180L * MB, true, true, 12, 1, 180L * 1024L, 0));
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            4L * GB, 180L * MB, true, true, 12, 0, 180L * 1024L, 0));
    }

    @Test public void laneCountAlwaysCapsTheResult() {
        assertEquals(2, SessionMemoryPolicy.activeSessionLimit(
            16L * GB, 5L * GB, false, false, 2));
    }
}
