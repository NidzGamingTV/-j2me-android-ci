package javax.microedition.shell;

import ru.playsoftware.j2meloader.sessions.SessionRuntimeContext;
import ru.playsoftware.j2meloader.sessions.SessionRuntimeScope;
import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;
import ru.playsoftware.j2meloader.sessions.SessionWorkerHandle;
import ru.playsoftware.j2meloader.sessions.SessionWorkerHostRouter;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.content.Intent;
import android.view.View;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

public final class SessionWorkerBridgeTest {
    @Before public void resetLifecycleBeforeTest() {
        SessionWorkerLifecycle.resetForTests();
        FakeFactory.lastWorker = null;
        FakeFactory.nextWorkerProfileId = null;
    }

    @After public void resetLifecycleAfterTest() {
        SessionWorkerLifecycle.resetForTests();
    }

    private static SessionRuntimeContext context(String profileId) {
        return new SessionRuntimeContext(
            profileId,
            new File("/tmp/" + profileId + "/emulator"),
            new File("/tmp/" + profileId + "/data"),
            new File("/tmp/" + profileId + "/configs"),
            new File("/tmp/" + profileId + "/profiles"),
            new File("/tmp/" + profileId + "/app"),
            new File("/tmp/" + profileId + "/internal"),
            new File("/tmp/" + profileId + "/external"),
            new File("/tmp/" + profileId + "/app-config"));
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

    private static final class FakeHost implements SessionWorkerBridge.Host {
        String destroyedProfileId;
        int destroyedCallbacks;
        String lastSurfaceProfileId;
        int surfaceCallbacks;

        @Override public void updateTitle(String profileId, String title) { }
        @Override public void onRenderSurfaceChanged(String profileId, View surface) {
            lastSurfaceProfileId = profileId;
            surfaceCallbacks++;
        }
        @Override public void reportFailure(String profileId, String message) { }
        @Override public void launchActivityForResult(
                String profileId, int requestCode, Intent intent) { }
        @Override public void requestPermissions(
                String profileId, int requestCode, String[] permissions) { }
        @Override public void onWorkerDestroyed(String profileId) {
            destroyedProfileId = profileId;
            destroyedCallbacks++;
        }
    }

    private static final class FakePlatform
            implements SessionWorkerHostRouter.PlatformCallbacks {
        final List<Integer> activityHostCodes = new ArrayList<>();
        final List<Integer> permissionHostCodes = new ArrayList<>();
        String destroyedProfileId;
        int destroyedCallbacks;
        String lastSurfaceProfileId;
        int surfaceCallbacks;

        @Override public void updateTitle(String profileId, String title) { }
        @Override public void onRenderSurfaceChanged(String profileId, View surface) {
            lastSurfaceProfileId = profileId;
            surfaceCallbacks++;
        }
        @Override public void reportFailure(String profileId, String message) { }
        @Override public void launchActivityForResult(Intent intent, int hostRequestCode) {
            activityHostCodes.add(hostRequestCode);
        }
        @Override public void requestPermissions(String[] permissions, int hostRequestCode) {
            permissionHostCodes.add(hostRequestCode);
        }
        @Override public void onWorkerDestroyed(String profileId) {
            destroyedProfileId = profileId;
            destroyedCallbacks++;
        }
    }

    private static final class FakeTarget
            implements SessionWorkerHostRouter.WorkerResultTarget {
        final String id;
        final List<Integer> activityCodes = new ArrayList<>();
        final List<Integer> permissionCodes = new ArrayList<>();
        int keyEvents;
        int pointerEvents;

        FakeTarget(String id) { this.id = id; }
        @Override public String profileId() { return id; }
        @Override public void onActivityResult(int requestCode, int resultCode, Intent data) {
            activityCodes.add(requestCode);
        }
        @Override public void onRequestPermissionsResult(
                int requestCode, String[] permissions, int[] grantResults) {
            permissionCodes.add(requestCode);
        }
        @Override public void dispatchKeyEvent(
                int action, int keyCode, int repeatCount, int metaState) {
            keyEvents++;
        }
        @Override public void dispatchPointerEvent(
                int action, float x, float y, int pointerId, long eventTimeMillis) {
            pointerEvents++;
        }
    }

    public static final class FakeFactory implements SessionWorkerBridge.Factory {
        static FakeWorker lastWorker;
        static String nextWorkerProfileId;

        @Override public SessionWorkerBridge.Worker create(
                SessionWorkerBridge.LaunchSpec spec, SessionWorkerBridge.Host host) {
            String workerId = nextWorkerProfileId == null
                ? spec.profileId() : nextWorkerProfileId;
            lastWorker = new FakeWorker(workerId);
            return lastWorker;
        }
    }

    public static final class FakeWorker implements SessionWorkerBridge.Worker {
        private final String id;
        int initializeCalls;
        int renderFocusCalls;
        int visibilityCalls;
        int keyCalls;
        int pointerCalls;
        int activityResultCalls;
        int permissionResultCalls;
        final List<Integer> activityRequestCodes = new ArrayList<>();
        final List<Integer> permissionRequestCodes = new ArrayList<>();
        int backgroundCalls;
        int stopCalls;
        boolean renderEnabled;
        boolean hostVisible;
        boolean scopedCallbacks = true;

        FakeWorker(String id) { this.id = id; }

        private void checkScope() {
            if (SessionRuntimeScope.current() == null
                    || !id.equals(SessionRuntimeScope.current().profileId())) {
                scopedCallbacks = false;
            }
        }

        @Override public String profileId() { return id; }
        @Override public void initialize() { checkScope(); initializeCalls++; }
        @Override public View renderSurface() { checkScope(); return null; }
        @Override public void setRenderEnabled(boolean enabled) {
            checkScope();
            renderEnabled = enabled;
            renderFocusCalls++;
        }
        @Override public void onHostVisibilityChanged(boolean visible) {
            checkScope();
            hostVisible = visible;
            visibilityCalls++;
        }
        @Override public void dispatchKeyEvent(
                int action, int keyCode, int repeatCount, int metaState) {
            checkScope();
            keyCalls++;
        }
        @Override public void dispatchPointerEvent(
                int action, float x, float y, int pointerId, long eventTimeMillis) {
            checkScope();
            pointerCalls++;
        }
        @Override public void onActivityResult(int requestCode, int resultCode, Intent data) {
            checkScope();
            activityResultCalls++;
            activityRequestCodes.add(requestCode);
        }
        @Override public void onRequestPermissionsResult(
                int requestCode, String[] permissions, int[] grantResults) {
            checkScope();
            permissionResultCalls++;
            permissionRequestCodes.add(requestCode);
        }
        @Override public boolean supportsBackgroundUpdates() {
            checkScope();
            return true;
        }
        @Override public void onBackgroundUpdate(long monotonicTimeMillis) {
            checkScope();
            backgroundCalls++;
        }
        @Override public void stop() {
            checkScope();
            stopCalls++;
            SessionWorkerLifecycle.notifyWorkerDestroyed();
        }
    }

    @Test public void launchSpecRequiresValidClassNamesAndAbsolutePaths() {
        SessionRuntimeContext context = context("profile-a");
        assertThrows(IllegalArgumentException.class, () ->
            new SessionWorkerBridge.LaunchSpec(
                "not a class", "com.example.game.Main", "/tmp/game.dex",
                "/tmp/optimized", null, context));
        assertThrows(IllegalArgumentException.class, () ->
            new SessionWorkerBridge.LaunchSpec(
                FakeFactory.class.getName(), "com.example.game.Main", "relative.dex",
                "/tmp/optimized", null, context));
        assertEquals("profile-a", spec("profile-a").profileId());
        assertEquals("/tmp/profile-a/game.dex", spec("profile-a").gameDexPath());
    }

    @Test public void factoryAndWorkerMustComeFromTheExactWorkerClassLoader() throws Exception {
        ClassLoader parentOnly = new ClassLoader(FakeFactory.class.getClassLoader()) { };
        assertThrows(IllegalStateException.class, () ->
            SessionWorkerBridge.createWorker(parentOnly, spec("profile-a"), new FakeHost()));
    }

    @Test public void factoryCreatesAProfileBoundHandleAndInitializesInsideItsScope()
            throws Exception {
        FakeHost host = new FakeHost();
        SessionWorkerHandle handle = SessionWorkerBridge.createWorker(
            FakeFactory.class.getClassLoader(), spec("profile-a"), host);

        assertEquals("profile-a", handle.profileId());
        assertEquals(context("profile-a").profileId(), handle.runtimeContext().profileId());
        assertFalse(SessionWorkerLifecycle.isWorkerMode());
        handle.initialize();
        assertTrue(SessionWorkerLifecycle.isWorkerMode());
        assertEquals("profile-a", SessionWorkerLifecycle.profileId());
        handle.stop();

        FakeWorker worker = FakeFactory.lastWorker;
        assertEquals(1, worker.initializeCalls);
        assertEquals(1, worker.stopCalls);
        assertTrue(worker.scopedCallbacks);
        assertEquals("profile-a", host.destroyedProfileId);
        assertEquals(1, host.destroyedCallbacks);
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void everyHostCallbackIsScopedAndStopIsWorkerLocal() throws Exception {
        FakeHost host = new FakeHost();
        SessionWorkerHandle handle = SessionWorkerBridge.createWorker(
            FakeFactory.class.getClassLoader(), spec("profile-b"), host);
        handle.initialize();

        handle.setRenderEnabled(true);
        handle.onHostVisibilityChanged(false);
        handle.dispatchKeyEvent(0, 10, 1, 0);
        handle.dispatchPointerEvent(1, 1.0f, 2.0f, 0, 123L);
        handle.onActivityResult(2, 3, null);
        handle.onRequestPermissionsResult(4, new String[] {"camera"}, new int[] {0});
        assertTrue(handle.supportsBackgroundUpdates());
        handle.onBackgroundUpdate(456L);
        handle.stop();

        FakeWorker worker = FakeFactory.lastWorker;
        assertTrue(worker.renderEnabled);
        assertFalse(worker.hostVisible);
        assertEquals(1, worker.renderFocusCalls);
        assertEquals(1, worker.visibilityCalls);
        assertEquals(1, worker.keyCalls);
        assertEquals(1, worker.pointerCalls);
        assertEquals(1, worker.activityResultCalls);
        assertEquals(1, worker.permissionResultCalls);
        assertEquals(1, worker.backgroundCalls);
        assertEquals(1, worker.stopCalls);
        assertTrue(worker.scopedCallbacks);
        assertEquals("profile-b", host.destroyedProfileId);
        assertEquals(1, host.destroyedCallbacks);
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void lifecycleRenderSurfaceNotificationRoutesToAttachedHostWorker() throws Exception {
        FakePlatform platform = new FakePlatform();
        SessionWorkerHostRouter router = new SessionWorkerHostRouter(platform);
        SessionWorkerHandle handle = SessionWorkerBridge.createWorker(
            FakeFactory.class.getClassLoader(), spec("profile-surface"), router);
        router.attachWorker(handle);
        handle.initialize();

        SessionWorkerLifecycle.publishRenderSurface(null);

        assertEquals("profile-surface", platform.lastSurfaceProfileId);
        assertEquals(1, platform.surfaceCallbacks);
    }

    @Test public void hostRouterRemapsAndReturnsActivityAndPermissionResults() throws Exception {
        FakePlatform platform = new FakePlatform();
        SessionWorkerHostRouter router = new SessionWorkerHostRouter(platform);
        SessionWorkerHandle handle = SessionWorkerBridge.createWorker(
            FakeFactory.class.getClassLoader(), spec("profile-a"), router);
        router.attachWorker(handle);
        handle.initialize();

        router.launchActivityForResult("profile-a", 17, null);
        router.launchActivityForResult("profile-a", 18, null);
        int activityA = platform.activityHostCodes.get(0);
        int activityB = platform.activityHostCodes.get(1);
        assertTrue(activityA != activityB);
        assertTrue(router.onActivityResult(activityB, 202, null));
        assertTrue(router.onActivityResult(activityA, 101, null));

        router.requestPermissions("profile-a", 27, new String[] {"camera"});
        router.requestPermissions("profile-a", 28, new String[] {"location"});
        int permissionA = platform.permissionHostCodes.get(0);
        int permissionB = platform.permissionHostCodes.get(1);
        assertTrue(permissionA != permissionB);
        assertTrue(router.onRequestPermissionsResult(
            permissionB, new String[] {"location"}, new int[] {0}));
        assertTrue(router.onRequestPermissionsResult(
            permissionA, new String[] {"camera"}, new int[] {0}));

        FakeWorker worker = FakeFactory.lastWorker;
        assertEquals(java.util.Arrays.asList(18, 17), worker.activityRequestCodes);
        assertEquals(java.util.Arrays.asList(28, 27), worker.permissionRequestCodes);
        assertEquals(0, router.pendingRequestCount());

        router.launchActivityForResult("profile-a", 19, null);
        int staleHostCode = platform.activityHostCodes.get(2);
        handle.stop();
        assertFalse(router.hasWorker("profile-a"));
        assertEquals(0, router.workerCount());
        assertEquals(0, router.pendingRequestCount());
        assertEquals("profile-a", platform.destroyedProfileId);
        assertEquals(1, platform.destroyedCallbacks);
        assertFalse(router.onActivityResult(staleHostCode, 303, null));
    }

    @Test public void hostRouterKeepsSameRequestCodesIsolatedAcrossProfiles() {
        FakePlatform platform = new FakePlatform();
        SessionWorkerHostRouter router = new SessionWorkerHostRouter(platform);
        FakeTarget a = new FakeTarget("profile-a");
        FakeTarget b = new FakeTarget("profile-b");
        router.attachWorkerTarget(a);
        router.attachWorkerTarget(b);

        router.launchActivityForResult("profile-a", 44, null);
        router.launchActivityForResult("profile-b", 44, null);
        int activityA = platform.activityHostCodes.get(0);
        int activityB = platform.activityHostCodes.get(1);
        assertTrue(activityA != activityB);
        assertTrue(router.onActivityResult(activityB, 200, null));
        assertTrue(router.onActivityResult(activityA, 201, null));
        assertEquals(java.util.Arrays.asList(44), a.activityCodes);
        assertEquals(java.util.Arrays.asList(44), b.activityCodes);

        router.requestPermissions("profile-a", 55, new String[] {"camera"});
        router.requestPermissions("profile-b", 55, new String[] {"camera"});
        int permissionA = platform.permissionHostCodes.get(0);
        int permissionB = platform.permissionHostCodes.get(1);
        assertTrue(permissionA != permissionB);
        assertTrue(router.onRequestPermissionsResult(
            permissionB, new String[] {"camera"}, new int[] {0}));
        assertTrue(router.onRequestPermissionsResult(
            permissionA, new String[] {"camera"}, new int[] {0}));
        assertEquals(java.util.Arrays.asList(55), a.permissionCodes);
        assertEquals(java.util.Arrays.asList(55), b.permissionCodes);

        router.launchActivityForResult("profile-a", 66, null);
        router.launchActivityForResult("profile-b", 66, null);
        int staleA = platform.activityHostCodes.get(2);
        int liveB = platform.activityHostCodes.get(3);
        router.onWorkerDestroyed("profile-a");
        router.onWorkerDestroyed("profile-a");
        assertFalse(router.hasWorker("profile-a"));
        assertTrue(router.hasWorker("profile-b"));
        assertEquals(1, router.workerCount());
        assertEquals(1, router.pendingRequestCount());
        assertFalse(router.onActivityResult(staleA, 400, null));
        assertTrue(router.onActivityResult(liveB, 401, null));
        assertEquals("profile-a", platform.destroyedProfileId);
        assertEquals(1, platform.destroyedCallbacks);
        assertEquals(1, platform.destroyedCallbacks);
        assertEquals(java.util.Arrays.asList(66), b.activityCodes.subList(1, 2));
    }

    @Test public void hostInputIsDeliveredOnlyToTheFocusedWorker() {
        FakePlatform platform = new FakePlatform();
        SessionWorkerHostRouter router = new SessionWorkerHostRouter(platform);
        FakeTarget a = new FakeTarget("profile-a");
        FakeTarget b = new FakeTarget("profile-b");
        router.attachWorkerTarget(a);
        router.attachWorkerTarget(b);

        assertFalse(router.dispatchKeyEvent(0, 10, 0, 0));
        assertFalse(router.dispatchPointerEvent(1, 1.0f, 2.0f, 0, 10L));
        router.setInputFocus("profile-a");
        assertTrue(router.dispatchKeyEvent(0, 10, 0, 0));
        assertTrue(router.dispatchPointerEvent(1, 1.0f, 2.0f, 0, 10L));
        assertEquals(1, a.keyEvents);
        assertEquals(1, a.pointerEvents);
        assertEquals(0, b.keyEvents);
        assertEquals(0, b.pointerEvents);

        router.setInputFocus("profile-b");
        router.dispatchKeyEvent(1, 11, 0, 0);
        router.dispatchPointerEvent(2, 3.0f, 4.0f, 1, 20L);
        assertEquals(1, a.keyEvents);
        assertEquals(1, a.pointerEvents);
        assertEquals(1, b.keyEvents);
        assertEquals(1, b.pointerEvents);

        router.onWorkerDestroyed("profile-b");
        assertNull(router.focusedProfileId());
        assertFalse(router.dispatchKeyEvent(0, 12, 0, 0));
        assertEquals(1, a.keyEvents);
        assertEquals(1, b.keyEvents);
    }

    @Test public void workerProfileMustMatchTheLaunchContext() {
        FakeFactory.nextWorkerProfileId = "profile-b";
        assertThrows(IllegalStateException.class, () ->
            SessionWorkerBridge.createWorker(
                FakeFactory.class.getClassLoader(), spec("profile-a"), new FakeHost()));
    }

}
