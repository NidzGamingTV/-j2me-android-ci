package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class RoleDeckRamRecoveryPolicyTest {
    @Test public void normalMemoryAndTabHiddenDoNotTriggerAutomaticGc() {
        assertFalse(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(true, 0));
        assertFalse(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(true, 5));
        assertFalse(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(true,
            RoleDeckRamRecoveryPolicy.TRIM_MEMORY_UI_HIDDEN));
    }

    @Test public void criticalAndSevereBackgroundPressureCanTriggerRecovery() {
        assertTrue(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(true,
            RoleDeckRamRecoveryPolicy.TRIM_MEMORY_RUNNING_CRITICAL));
        assertTrue(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(true,
            RoleDeckRamRecoveryPolicy.TRIM_MEMORY_BACKGROUND));
        assertTrue(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(true, 80));
    }

    @Test public void disabledAutomaticRecoveryNeverTriggers() {
        assertFalse(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(false, 15));
        assertFalse(RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(false, 80));
    }

    @Test public void cooldownIsClampedToOneThroughThirtyMinutes() {
        assertEquals(1, RoleDeckRamRecoveryPolicy.clampCooldownMinutes(-5));
        assertEquals(1, RoleDeckRamRecoveryPolicy.clampCooldownMinutes(1));
        assertEquals(5, RoleDeckRamRecoveryPolicy.clampCooldownMinutes(5));
        assertEquals(30, RoleDeckRamRecoveryPolicy.clampCooldownMinutes(90));
        assertEquals(300_000L, RoleDeckRamRecoveryPolicy.cooldownMillis(5));
    }

    @Test public void monotonicCooldownRequiresFullInterval() {
        assertTrue(RoleDeckRamRecoveryPolicy.cooldownElapsed(1_000L, 0L, 300_000L));
        assertFalse(RoleDeckRamRecoveryPolicy.cooldownElapsed(10_000L, 5_000L, 10_000L));
        assertTrue(RoleDeckRamRecoveryPolicy.cooldownElapsed(15_000L, 5_000L, 10_000L));
        assertFalse(RoleDeckRamRecoveryPolicy.cooldownElapsed(4_000L, 5_000L, 1_000L));
    }
}
