package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionMemoryPolicyTest {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;

    @Test public void screenshotClassDeviceIsNotFixedAtTwoSessions() {
        // 7.4 GiB total, about 1.8 GiB available, Android low-memory signal,
        // Low RAM Priority enabled, 2 live sessions and 34 MiB measured PSS.
        int limit = SessionMemoryPolicy.activeSessionLimit(
            7_577L * MB, 1_843L * MB, true, true,
            32, 2, 34L * 1024L, 0);
        assertEquals(7, limit);
        assertTrue(limit > 2);
    }

    @Test public void lowRamPriorityDoesNotCreateAHardTwoSessionCeiling() {
        int limit = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, true,
            32, 2, 34L * 1024L, 0);
        assertTrue(limit > 2);
        assertTrue(limit <= 32);
    }

    @Test public void lowMemorySignalAddsReserveButDoesNotAlwaysBlockLaunches() {
        int withPressure = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 1_843L * MB, true, true,
            32, 2, 34L * 1024L, 0);
        int withoutPressure = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 1_843L * MB, false, true,
            32, 2, 34L * 1024L, 0);
        assertTrue(withPressure > 2);
        assertTrue(withPressure < withoutPressure);
    }

    @Test public void heavierGamePssReducesTheNumberOfAdditionalSessions() {
        int lightGame = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 1_400L * MB, false, true,
            32, 1, 34L * 1024L, 0);
        int heavyGame = SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 1_400L * MB, false, true,
            32, 1, 384L * 1024L, 0);
        assertTrue(lightGame > heavyGame);
    }

    @Test public void severeThermalStateBlocksNewSessionsButKeepsCurrentCount() {
        assertEquals(2, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false,
            32, 2, 180L * 1024L, 3));
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 4L * GB, false, false,
            32, 0, 180L * 1024L, 3));
    }

    @Test public void exhaustedMemoryBlocksOnlyNewLaunches() {
        assertEquals(2, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 250L * MB, true, true,
            32, 2, 160L * 1024L, 0));
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 250L * MB, true, true,
            32, 0, 160L * 1024L, 0));
    }

    @Test public void lowRamPriorityProtectsMoreSystemMemoryThanBalancedMode() {
        assertTrue(SessionMemoryPolicy.protectedSystemReserveMb(8L * GB, true)
            > SessionMemoryPolicy.protectedSystemReserveMb(8L * GB, false));
    }

    @Test public void extremelyLargePssSaturatesInsteadOfOverflowing() {
        assertEquals(768L, SessionMemoryPolicy.projectedSessionCostMb(Long.MAX_VALUE, false));
        assertEquals(768L, SessionMemoryPolicy.projectedSessionCostMb(Long.MAX_VALUE, true));
    }

    @Test public void negativePssUsesTheConservativeFallbackEstimate() {
        assertEquals(256L, SessionMemoryPolicy.projectedSessionCostMb(-1L, false));
        assertEquals(256L, SessionMemoryPolicy.projectedSessionCostMb(0L, true));
    }

    @Test public void thirtyTwoLanesAreTheTechnicalUpperBound() {
        assertEquals(32, SessionMemoryPolicy.activeSessionLimit(
            16L * GB, 7L * GB, false, false,
            32, 0, 64L * 1024L, 0));
    }

    @Test public void activeSessionCountIsClampedToAvailableProcessLanes() {
        assertEquals(32, SessionMemoryPolicy.activeSessionLimit(
            8L * GB, 5L * GB, false, false,
            32, 40, 64L * 1024L, 0));
    }

    @Test public void invalidMemoryDataPreservesKnownActiveCountAndBlocksNewLaunches() {
        assertEquals(0, SessionMemoryPolicy.activeSessionLimit(
            0L, 1L * GB, false, false, 32, 0, 0L, 0));
        assertEquals(3, SessionMemoryPolicy.activeSessionLimit(
            -1L, 1L * GB, false, false, 32, 3, 0L, 0));
    }
}
