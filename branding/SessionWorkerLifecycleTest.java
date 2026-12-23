package javax.microedition.shell;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.content.Intent;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;

import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;

public final class SessionWorkerLifecycleTest {
    private static class FakeHost implements SessionWorkerBridge.Host {
        String destroyedId;
        String failureMessage;
        String titleUpdate;
        String surfaceProfileId;
        int surfaceCallbacks;
        int callbacks;
        int failureCallbacks;

        @Override public void updateTitle(String profileId, String title) {
            titleUpdate = profileId + ":" + title;
        }
        @Override public void onRenderSurfaceChanged(
                String profileId, android.view.View surface) {
            surfaceProfileId = profileId;
            surfaceCallbacks++;
        }
        @Override public void launchActivityForResult(
                String profileId, int requestCode, Intent intent) { }
        @Override public void requestPermissions(
                String profileId, int requestCode, String[] permissions) { }
        @Override public void reportFailure(String profileId, String message) {
            failureCallbacks++;
            failureMessage = profileId + ": " + message;
        }
        @Override public void onWorkerDestroyed(String profileId) {
            destroyedId = profileId;
            callbacks++;
        }
    }

    @Before public void setUp() {
        SessionWorkerLifecycle.resetForTests();
    }

    @After public void tearDown() {
        SessionWorkerLifecycle.resetForTests();
    }

    @Test public void bindStoresOneImmutableWorkerIdentity() {
        FakeHost host = new FakeHost();
        SessionWorkerLifecycle.bind("profile-a", host);

        assertTrue(SessionWorkerLifecycle.isWorkerMode());
        assertEquals("profile-a", SessionWorkerLifecycle.profileId());
        assertThrows(IllegalStateException.class,
            () -> SessionWorkerLifecycle.bind("profile-b", host));
    }

    @Test public void lifecyclePublishesHostVisibilityTitleAndSurfaceCallbacks() {
        FakeHost host = new FakeHost();
        SessionWorkerLifecycle.bind("profile-a", host);

        // A newly registered worker is not yet selected for rendering.
        assertFalse(SessionWorkerLifecycle.isHostVisible());
        assertFalse(SessionWorkerLifecycle.isRenderEnabled());
        SessionWorkerLifecycle.setRenderEnabled(true);
        assertTrue(SessionWorkerLifecycle.isHostVisible());
        SessionWorkerLifecycle.onHostVisibilityChanged(false);
        assertFalse(SessionWorkerLifecycle.isHostVisible());
        SessionWorkerLifecycle.onHostVisibilityChanged(true);
        assertTrue(SessionWorkerLifecycle.isHostVisible());
        SessionWorkerLifecycle.setRenderEnabled(false);
        assertFalse(SessionWorkerLifecycle.isHostVisible());
        SessionWorkerLifecycle.updateTitle("Gameplay");
        SessionWorkerLifecycle.publishRenderSurface(null);

        assertEquals("profile-a:Gameplay", host.titleUpdate);
        assertEquals("profile-a", host.surfaceProfileId);
        assertEquals(1, host.surfaceCallbacks);
    }


    @Test public void renderFocusAndAndroidHostVisibilityAreIndependent() {
        FakeHost host = new FakeHost();
        SessionWorkerLifecycle.bind("profile-a", host);

        SessionWorkerLifecycle.onHostVisibilityChanged(false);
        SessionWorkerLifecycle.setRenderEnabled(true);
        assertFalse(SessionWorkerLifecycle.isHostVisible());

        SessionWorkerLifecycle.onHostVisibilityChanged(true);
        assertTrue(SessionWorkerLifecycle.isHostVisible());

        SessionWorkerLifecycle.setRenderEnabled(false);
        assertFalse(SessionWorkerLifecycle.isHostVisible());
        assertFalse(SessionWorkerLifecycle.isRenderEnabled());
    }

    @Test public void notifyDestroyedReportsExactlyOnceAndNeverDisablesWorkerMode() {
        FakeHost host = new FakeHost();
        SessionWorkerLifecycle.bind("profile-a", host);

        SessionWorkerLifecycle.notifyWorkerDestroyed();
        SessionWorkerLifecycle.notifyWorkerDestroyed();

        assertEquals("profile-a", host.destroyedId);
        assertEquals(1, host.callbacks);
        assertTrue(SessionWorkerLifecycle.isWorkerMode());
        assertEquals("profile-a", SessionWorkerLifecycle.profileId());
    }

    @Test public void workerFailureReportsFailureThenExactlyOneCompletion() {
        FakeHost host = new FakeHost();
        SessionWorkerLifecycle.bind("profile-a", host);

        SessionWorkerLifecycle.notifyWorkerFailed(new IllegalStateException("test failure"));
        SessionWorkerLifecycle.notifyWorkerFailed(new IllegalStateException("duplicate"));

        assertEquals(1, host.failureCallbacks);
        assertTrue(host.failureMessage.contains("profile-a"));
        assertTrue(host.failureMessage.contains("test failure"));
        assertEquals("profile-a", host.destroyedId);
        assertEquals(1, host.callbacks);
        assertTrue(SessionWorkerLifecycle.isWorkerMode());
    }

    @Test public void failedHostCallbacksCannotEscapeWorkerFailureNotification() {
        SessionWorkerBridge.Host host = new FakeHost() {
            @Override public void reportFailure(String profileId, String message) {
                throw new IllegalStateException("host failure callback failed");
            }
            @Override public void onWorkerDestroyed(String profileId) {
                throw new IllegalStateException("host cleanup callback failed");
            }
        };
        SessionWorkerLifecycle.bind("profile-a", host);

        SessionWorkerLifecycle.notifyWorkerFailed(new IllegalStateException("worker failure"));

        assertTrue(SessionWorkerLifecycle.isWorkerMode());
    }

    @Test public void destroyNotificationWithoutWorkerBindingIsANoOp() {
        SessionWorkerLifecycle.notifyWorkerDestroyed();
        assertFalse(SessionWorkerLifecycle.isWorkerMode());
    }

    @Test public void bindRejectsInvalidProfileAndMissingHost() {
        FakeHost host = new FakeHost();
        assertThrows(IllegalArgumentException.class,
            () -> SessionWorkerLifecycle.bind("../profile", host));
        assertThrows(IllegalArgumentException.class,
            () -> SessionWorkerLifecycle.bind("profile-a", null));
        assertFalse(SessionWorkerLifecycle.isWorkerMode());
    }
}
