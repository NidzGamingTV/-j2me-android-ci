package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.util.Arrays;
import java.util.List;

import org.junit.Test;

public final class SessionRestoreQueueTest {
    @Test public void restoresInStableOrderAndIgnoresDuplicateIds() {
        SessionRestoreQueue queue = new SessionRestoreQueue(
            Arrays.asList("profile-a", "profile-b", "profile-a", "../bad", "profile-c"));
        List<String> started = new java.util.ArrayList<>();

        assertEquals(SessionRestoreQueue.Result.STARTED,
            queue.launchNext(true, started::add));
        assertEquals(SessionRestoreQueue.Result.STARTED,
            queue.launchNext(true, started::add));
        assertEquals(SessionRestoreQueue.Result.STARTED,
            queue.launchNext(true, started::add));
        assertEquals(SessionRestoreQueue.Result.COMPLETE,
            queue.launchNext(true, started::add));
        assertEquals(Arrays.asList("profile-a", "profile-b", "profile-c"), started);
        assertEquals(3, queue.startedProfileIds().size());
    }

    @Test public void resourceDenialLeavesTheNextProfilePending() {
        SessionRestoreQueue queue = new SessionRestoreQueue(Arrays.asList("profile-a", "profile-b"));
        assertEquals(SessionRestoreQueue.Result.WAITING_FOR_RESOURCES,
            queue.launchNext(false, id -> { throw new AssertionError("must not launch"); }));
        assertEquals(2, queue.pendingCount());
        assertEquals("profile-a", queue.pendingProfileIds().get(0));
    }

    @Test public void failedRestoreRetainsOriginalExceptionAndStackTrace() {
        SessionRestoreQueue queue = new SessionRestoreQueue(Arrays.asList("profile-bad"));
        assertEquals(SessionRestoreQueue.Result.FAILED,
            queue.launchNext(true, id -> {
                throw new IllegalStateException("missing converted game config");
            }));
        String detail = queue.failureDetail("profile-bad");
        assertTrue(detail.contains("IllegalStateException"));
        assertTrue(detail.contains("missing converted game config"));
        assertTrue(detail.contains("SessionRestoreQueueTest"));
        assertEquals(1, queue.failureDetails().size());
    }

    @Test public void oneWorkerFailureDoesNotBlockLaterTabs() {
        SessionRestoreQueue queue = new SessionRestoreQueue(Arrays.asList("profile-a", "profile-b"));
        assertEquals(SessionRestoreQueue.Result.FAILED,
            queue.launchNext(true, id -> { throw new IllegalStateException("fixture"); }));
        assertEquals(SessionRestoreQueue.Result.STARTED,
            queue.launchNext(true, id -> { }));
        assertEquals(Arrays.asList("profile-a"), queue.failedProfileIds());
        assertEquals(Arrays.asList("profile-b"), queue.startedProfileIds());
        assertFalse(queue.hasPending());
        assertTrue(queue.launchNext(true, id -> { }) == SessionRestoreQueue.Result.COMPLETE);
    }
}
