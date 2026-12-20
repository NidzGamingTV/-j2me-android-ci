package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionRecoveryPolicyTest {
    @Test public void startingSessionGetsTwentySecondGracePeriod() {
        assertTrue(SessionRecoveryPolicy.shouldWaitForEvidence(
            SessionRecoveryPolicy.STARTING, 1000L, 0L, 0L, 20_999L));
        assertFalse(SessionRecoveryPolicy.shouldWaitForEvidence(
            SessionRecoveryPolicy.STARTING, 1000L, 0L, 0L, 21_000L));
    }

    @Test public void recentlySeenRunningSessionGetsGracePeriod() {
        assertTrue(SessionRecoveryPolicy.shouldWaitForEvidence(
            SessionRecoveryPolicy.RUNNING, 0L, 10_000L, 0L, 19_999L));
        assertFalse(SessionRecoveryPolicy.shouldWaitForEvidence(
            SessionRecoveryPolicy.RUNNING, 0L, 10_000L, 0L, 20_000L));
    }

    @Test public void oneMissingObservationIsNotEnoughToMarkInterrupted() {
        assertFalse(SessionRecoveryPolicy.shouldConfirmInterrupted(0L, 50_000L));
        assertFalse(SessionRecoveryPolicy.shouldConfirmInterrupted(50_000L, 54_499L));
        assertTrue(SessionRecoveryPolicy.shouldConfirmInterrupted(50_000L, 54_500L));
    }

    @Test public void clockRollbackDoesNotConfirmInterruption() {
        assertTrue(SessionRecoveryPolicy.shouldWaitForEvidence(
            SessionRecoveryPolicy.RUNNING, 0L, 20_000L, 30_000L, 29_000L));
        assertFalse(SessionRecoveryPolicy.shouldConfirmInterrupted(30_000L, 29_000L));
    }
}
