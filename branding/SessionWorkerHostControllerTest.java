package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.assertThrows;

import android.content.Intent;
import android.view.View;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;

import java.io.File;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import javax.microedition.shell.SessionWorkerLifecycle;

public final class SessionWorkerHostControllerTest {
    private static SessionRuntimeContext context(String id) {
        return new SessionRuntimeContext(
            id,
            new File("/tmp/" + id + "/emulator"),
            new File("/tmp/" + id + "/data"),
            new File("/tmp/" + id + "/configs"),
            new File("/tmp/" + id + "/profiles"),
            new File("/tmp/" + id + "/app"),
            new File("/tmp/" + id + "/internal"),
            new File("/tmp/" + id + "/external"),
            new File("/tmp/" + id + "/app-config"));
    }

    private static SessionWorkerBridge.LaunchSpec spec(String id) {
        return new SessionWorkerBridge.LaunchSpec(
            FakeFactory.class.getName(),
            "com.example.game.Main",
            "/tmp/" + id + "/game.dex",
            "/tmp/" + id + "/optimized",
            null,
            context(id));
    }

    private static void resetLifecycle() throws Exception {
        Method reset = SessionWorkerLifecycle.class.getDeclaredMethod("resetForTests");
        reset.setAccessible(true);
        reset.invoke(null);
    }

    @Before public void setUp() throws Exception {
        resetLifecycle();
        FakeFactory.lastWorker = null;
        FakeFactory.failInitialize = false;
    }

    @After public void tearDown() throws Exception {
        resetLifecycle();
        FakeFactory.lastWorker = null;
        FakeFactory.failInitialize = false;
    }

    private static final class FakeHost implements SessionWorkerHostController.HostCallbacks {
        final List<String> titles = new ArrayList<>();
        final List<String> failures = new ArrayList<>();
        final List<String> surfaces = new ArrayList<>();
        final List<Integer> activityCodes = new ArrayList<>();
        final List<Integer> permissionCodes = new ArrayList<>();
        final List<String> destroyed = new ArrayList<>();

        @Override public void updateTitle(String profileId, String title) {
            titles.add(profileId + ":" + title);
        }
        @Override public void onRenderSurfaceChanged(
                String profileId, View surface) {
            surfaces.add(profileId);
        }
        @Override public void reportFailure(String profileId, String message) {
            failures.add(profileId + ":" + message);
        }
        @Override public void launchActivityForResult(Intent intent, int hostRequestCode) {
            activityCodes.add(hostRequestCode);
        }
        @Override public void requestWorkerPermissions(String[] permissions, int hostRequestCode) {
            permissionCodes.add(hostRequestCode);
        }
        @Override public void onWorkerDestroyed(String profileId) {
            destroyed.add(profileId);
        }
    }

    private static final class FakeWorker implements SessionWorkerBridge.Worker {
        final String id;
        final SessionWorkerBridge.Host host;
        int initializeCalls;
        int stopCalls;
        int keyCalls;
        int pointerCalls;
        int activityResultCalls;
        int permissionResultCalls;
        int visibilityCalls;
        boolean hostVisible = true;
        boolean renderEnabled;
        boolean failInitialize;

        FakeWorker(String id, SessionWorkerBridge.Host host) {
            this.id = id;
            this.host = host;
        }

        @Override public String profileId() { return id; }
        @Override public void initialize() throws Exception {
            initializeCalls++;
            host.updateTitle(id, "Started");
            if (failInitialize) throw new IllegalStateException("startup failed");
        }
        @Override public View renderSurface() { return null; }
        @Override public void setRenderEnabled(boolean enabled) { renderEnabled = enabled; }
        @Override public void onHostVisibilityChanged(boolean visible) {
            hostVisible = visible;
            visibilityCalls++;
        }
        @Override public void dispatchKeyEvent(
                int action, int keyCode, int repeatCount, int metaState) {
            keyCalls++;
        }
        @Override public void dispatchPointerEvent(
                int action, float x, float y, int pointerId, long eventTimeMillis) {
            pointerCalls++;
        }
        @Override public void onActivityResult(int requestCode, int resultCode, Intent data) {
            activityResultCalls++;
        }
        @Override public void onRequestPermissionsResult(
                int requestCode, String[] permissions, int[] grantResults) {
            permissionResultCalls++;
        }
        @Override public boolean supportsBackgroundUpdates() { return false; }
        @Override public void onBackgroundUpdate(long monotonicTimeMillis) { }
        @Override public void stop() {
            stopCalls++;
            SessionWorkerLifecycle.notifyWorkerDestroyed();
        }
    }

    public static final class FakeFactory implements SessionWorkerBridge.Factory {
        static FakeWorker lastWorker;
        static boolean failInitialize;

        @Override public SessionWorkerBridge.Worker create(
                SessionWorkerBridge.LaunchSpec spec, SessionWorkerBridge.Host host) {
            lastWorker = new FakeWorker(spec.profileId(), host);
            lastWorker.failInitialize = failInitialize;
            return lastWorker;
        }
    }

    private static SessionWorkerHandle createRegisteredWorker(
            SessionWorkerHostController controller, String id) throws Exception {
        return controller.createAndRegisterWorker(FakeFactory.class.getClassLoader(), spec(id));
    }

    @Test public void controllerCoordinatesInitializationFocusInputAndHostLifecycle()
            throws Exception {
        FakeHost host = new FakeHost();
        SessionWorkerManager manager = new SessionWorkerManager();
        SessionWorkerHostController controller = new SessionWorkerHostController(
            manager, host, Runnable::run);
        createRegisteredWorker(controller, "profile-a");
        FakeWorker worker = FakeFactory.lastWorker;

        assertEquals(1, controller.workerCount());
        assertEquals(1, worker.initializeCalls);
        assertTrue(worker.hostVisible);
        assertEquals(1, worker.visibilityCalls);
        assertTrue(host.titles.isEmpty());

        assertTrue(controller.select("profile-a"));
        assertEquals("profile-a", controller.activeProfileId());
        assertEquals(java.util.Arrays.asList("profile-a:Started"), host.titles);
        assertEquals(java.util.Arrays.asList("profile-a"), host.surfaces);
        assertTrue(controller.dispatchKeyEvent(0, 42, 0, 0));
        assertTrue(controller.dispatchPointerEvent(1, 5.0f, 6.0f, 0, 99L));
        assertEquals(1, worker.keyCalls);
        assertEquals(1, worker.pointerCalls);

        controller.onHostPaused();
        assertFalse(worker.hostVisible);
        assertFalse(controller.dispatchKeyEvent(0, 42, 0, 0));
        controller.onHostResumed();
        assertTrue(worker.hostVisible);
        assertTrue(controller.dispatchKeyEvent(0, 42, 0, 0));
        assertEquals(3, worker.visibilityCalls);
        assertEquals(2, worker.keyCalls);

        assertTrue(controller.stop("profile-a"));
        assertEquals(1, worker.stopCalls);
        assertEquals(0, controller.workerCount());
        assertNull(controller.activeProfileId());
        assertEquals(java.util.Arrays.asList("profile-a"), host.destroyed);
        assertFalse(controller.dispatchKeyEvent(0, 43, 0, 0));
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void transientFocusLossSuspendsRenderingWithoutPausingWorkers()
            throws Exception {
        FakeHost host = new FakeHost();
        SessionWorkerManager manager = new SessionWorkerManager();
        SessionWorkerHostController controller = new SessionWorkerHostController(
            manager, host, Runnable::run);
        createRegisteredWorker(controller, "profile-focus");
        FakeWorker worker = FakeFactory.lastWorker;
        controller.select("profile-focus");

        int visibilityCallsBeforeFocusLoss = worker.visibilityCalls;
        controller.onHostFocusLost();

        assertFalse("transient focus loss must suspend active rendering", worker.renderEnabled);
        assertTrue("transient focus loss must preserve host-visible state", worker.hostVisible);
        assertEquals("transient focus loss must not invoke MIDlet visibility lifecycle",
            visibilityCallsBeforeFocusLoss, worker.visibilityCalls);
        assertEquals("transient focus loss must preserve selected profile",
            "profile-focus", controller.activeProfileId());
        assertEquals(0, worker.stopCalls);

        controller.onHostResumed();

        assertTrue("render focus must return when the Activity resumes", worker.renderEnabled);
        assertTrue(worker.hostVisible);
        assertEquals(visibilityCallsBeforeFocusLoss + 1, worker.visibilityCalls);
        assertEquals(0, worker.stopCalls);
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void stopAllCleansRouterAndManagerRegistrations() throws Exception {
        FakeHost host = new FakeHost();
        SessionWorkerManager manager = new SessionWorkerManager();
        SessionWorkerHostController controller = new SessionWorkerHostController(
            manager, host, Runnable::run);
        createRegisteredWorker(controller, "profile-stop-all");
        FakeWorker worker = FakeFactory.lastWorker;
        controller.select("profile-stop-all");

        controller.stopAll();

        assertEquals(1, worker.stopCalls);
        assertEquals(0, controller.workerCount());
        assertFalse(controller.routerForTests().hasWorker("profile-stop-all"));
        assertNull(controller.activeProfileId());
        assertEquals(java.util.Arrays.asList("profile-stop-all"), host.destroyed);
    }

    @Test public void failedInitializationCleansOnlyThePartialWorker() throws Exception {
        FakeHost host = new FakeHost();
        SessionWorkerManager manager = new SessionWorkerManager();
        SessionWorkerHostController controller = new SessionWorkerHostController(
            manager, host, Runnable::run);
        FakeFactory.failInitialize = true;

        assertThrows(IllegalStateException.class,
            () -> createRegisteredWorker(controller, "profile-fail"));
        FakeWorker worker = FakeFactory.lastWorker;

        assertEquals(1, worker.initializeCalls);
        assertEquals(1, worker.stopCalls);
        assertEquals(0, controller.workerCount());
        assertFalse(controller.routerForTests().hasWorker("profile-fail"));
        assertEquals(java.util.Arrays.asList("profile-fail"), host.destroyed);
        assertNull(SessionRuntimeScope.current());
    }
}
