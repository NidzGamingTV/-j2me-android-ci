package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class RoleDeckKeepAlivePolicyTest {
    @Test public void activeSessionsKeepTheForegroundService() {
        assertEquals(0, RoleDeckKeepAlivePolicy.nextEmptySnapshots(true, 2, 1));
        assertFalse(RoleDeckKeepAlivePolicy.shouldStop(true, 2, 5));
    }

    @Test public void oneEmptySnapshotDoesNotStopTheService() {
        int empty = RoleDeckKeepAlivePolicy.nextEmptySnapshots(true, 0, 0);
        assertEquals(1, empty);
        assertFalse(RoleDeckKeepAlivePolicy.shouldStop(true, 0, empty));
    }

    @Test public void twoEmptySnapshotsStopTheIdleService() {
        int empty = RoleDeckKeepAlivePolicy.nextEmptySnapshots(true, 0, 1);
        assertTrue(RoleDeckKeepAlivePolicy.shouldStop(true, 0, empty));
    }

    @Test public void unavailableProcessListFailsSafeAndKeepsTheService() {
        assertEquals(0, RoleDeckKeepAlivePolicy.nextEmptySnapshots(false, 0, 1));
        assertFalse(RoleDeckKeepAlivePolicy.shouldStop(false, 0, 99));
    }
}
