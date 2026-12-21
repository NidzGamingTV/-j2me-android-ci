package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;
import android.view.View;

import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executor;

/**
 * Parent-loaded lifecycle coordinator for the worker manager and host router.
 *
 * The manifest Activity remains the Android owner and supplies HostCallbacks
 * plus an Executor that posts Android UI work to its main thread. This class
 * never accepts or exposes child-loaded J2ME objects.
 */
public final class SessionWorkerHostController
        implements SessionWorkerHostRouter.PlatformCallbacks {
    public interface HostCallbacks {
        default Context androidContext() { return null; }
        void updateTitle(String profileId, String title);
        void onRenderSurfaceChanged(String profileId, View surface);
        void reportFailure(String profileId, String message);
        void launchActivityForResult(Intent intent, int hostRequestCode);
        void requestWorkerPermissions(String[] permissions, int hostRequestCode);
        void onWorkerDestroyed(String profileId);
    }

    private final SessionWorkerManager manager;
    private final SessionWorkerHostRouter router;
    private final HostCallbacks host;
    private final Executor hostExecutor;
    private final Map<String, String> workerTitles = new LinkedHashMap<>();
    private boolean hostVisible = true;
    private String displayedProfileId;
    private boolean preservingShutdown;

    public SessionWorkerHostController(
            SessionWorkerManager manager, HostCallbacks host, Executor hostExecutor) {
        if (manager == null) throw new IllegalArgumentException("worker manager is null");
        if (host == null) throw new IllegalArgumentException("host callbacks are null");
        if (hostExecutor == null) throw new IllegalArgumentException("host executor is null");
        this.manager = manager;
        this.host = host;
        this.hostExecutor = hostExecutor;
        this.router = new SessionWorkerHostRouter(this);
    }

    /**
     * Create a worker through the exact child ClassLoader, bind this
     * controller's router as its parent Host SPI, then register and initialize.
     */
    public synchronized SessionWorkerHandle createAndRegisterWorker(
            ClassLoader workerClassLoader, SessionWorkerBridge.LaunchSpec spec)
            throws Exception {
        if (spec == null) throw new IllegalArgumentException("launch spec is null");
        String id = spec.profileId();
        if (manager.worker(id) != null || router.hasWorker(id)) {
            throw new IllegalStateException("worker profile is already registered: " + id);
        }
        SessionWorkerHandle worker = SessionWorkerBridge.createWorker(
            workerClassLoader, spec, router);
        registerAndInitialize(worker);
        return worker;
    }

    /**
     * Register routing and manager ownership before starting the worker so
     * any startup callback has a stable profile target. Failed initialization
     * attempts worker-local cleanup and removes the partial registration.
     */
    public synchronized void registerAndInitialize(SessionWorkerHandle worker) throws Exception {
        if (worker == null) throw new IllegalArgumentException("worker handle is null");
        String id = worker.profileId();
        if (router.hasWorker(id)) {
            throw new IllegalStateException("worker is already attached to the host router: " + id);
        }
        manager.register(worker);
        try {
            router.attachWorker(worker);
            worker.onHostVisibilityChanged(hostVisible);
            worker.initialize();
            if (manager.worker(id) != null) {
                SessionRestoreStore.markRunning(host.androidContext(), id);
            }
        } catch (Exception failure) {
            cleanupFailedInitialization(id, failure);
            throw failure;
        } catch (Error failure) {
            cleanupFailedInitialization(id, failure);
            throw failure;
        }
    }

    private void cleanupFailedInitialization(String profileId, Throwable cause) {
        try {
            if (manager.worker(profileId) != null) manager.stop(profileId);
        } catch (Throwable cleanupFailure) {
            cause.addSuppressed(cleanupFailure);
        } finally {
            router.detachWorker(profileId);
        }
    }

    /** Switch render and input focus together; inactive MIDlets stay alive. */
    public synchronized boolean select(String profileId) {
        boolean changed = manager.select(profileId);
        String active = manager.activeProfileId();
        router.setInputFocus(hostVisible ? active : null);
        if (hostVisible && active != null) renderActiveWorker(active);
        if (active != null) SessionRestoreStore.setActive(host.androidContext(), active);
        return changed;
    }

    /** Android host pause is broadcast to every live worker. */
    public synchronized void onHostPaused() {
        hostVisible = false;
        router.setInputFocus(null);
        manager.onHostPaused();
    }

    /** Android host resume is broadcast to every live worker. */
    public synchronized void onHostResumed() {
        manager.onHostResumed();
        hostVisible = true;
        String active = manager.activeProfileId();
        router.setInputFocus(active);
        if (active != null) renderActiveWorker(active);
    }

    /** User-requested worker-local teardown. */
    public synchronized boolean stop(String profileId) {
        String id = normalize(profileId);
        boolean stopped;
        boolean wasActive = id.equals(manager.activeProfileId());
        try {
            stopped = manager.stop(id);
            if (stopped && !preservingShutdown) {
                SessionRestoreStore.markStopped(host.androidContext(), id);
            }
        } finally {
            router.detachWorker(id);
            if (wasActive && !preservingShutdown) {
                List<String> remaining = manager.profileIds();
                if (!remaining.isEmpty()) {
                    try { select(remaining.get(0)); }
                    catch (RuntimeException ignored) {
                        router.setInputFocus(hostVisible ? manager.activeProfileId() : null);
                    }
                } else {
                    router.setInputFocus(null);
                }
            } else {
                router.setInputFocus(hostVisible ? manager.activeProfileId() : null);
            }
        }
        return stopped;
    }

    public synchronized void stopAll() {
        stopAllInternal(true);
    }

    /** Stop every worker as the :midlet host is being destroyed, preserving the last live-tab snapshot. */
    public synchronized void shutdownHostPreservingSnapshot() {
        preservingShutdown = true;
        stopAllInternal(false);
    }

    /** Close only the selected tab; other live workers remain registered. */
    public synchronized boolean closeActiveWorker() {
        String active = manager.activeProfileId();
        if (active == null || !stop(active)) return false;
        List<String> remaining = manager.profileIds();
        if (!remaining.isEmpty()) select(remaining.get(0));
        return true;
    }

    private synchronized void stopAllInternal(boolean clearRestoreSnapshot) {
        List<String> beforeStop = manager.profileIds();
        try {
            manager.stopAll();
        } finally {
            // Use the callback-free ID snapshot: manager.stopAll removes all entries.
            for (String id : beforeStop) {
                router.detachWorker(id);
            }
            router.setInputFocus(hostVisible ? manager.activeProfileId() : null);
            if (clearRestoreSnapshot && !preservingShutdown) {
                SessionRestoreStore.clearAll(host.androidContext());
            }
        }
    }

    public boolean dispatchKeyEvent(int action, int keyCode, int repeatCount, int metaState) {
        return router.dispatchKeyEvent(action, keyCode, repeatCount, metaState);
    }

    public boolean dispatchPointerEvent(
            int action, float x, float y, int pointerId, long eventTimeMillis) {
        return router.dispatchPointerEvent(action, x, y, pointerId, eventTimeMillis);
    }

    public boolean onActivityResult(int hostRequestCode, int resultCode, Intent data) {
        return router.onActivityResult(hostRequestCode, resultCode, data);
    }

    public boolean onRequestPermissionsResult(
            int hostRequestCode, String[] permissions, int[] grantResults) {
        return router.onRequestPermissionsResult(hostRequestCode, permissions, grantResults);
    }

    public String activeProfileId() {
        return manager.activeProfileId();
    }

    /** Parent-visible Android View (or null) for the currently selected worker. */
    public Object activeRenderSurface() {
        String active = manager.activeProfileId();
        return active == null ? null : manager.renderSurface(active);
    }

    public int workerCount() {
        return manager.workerCount();
    }

    public List<SessionWorkerManager.Snapshot> snapshot() {
        return manager.snapshot();
    }

    SessionWorkerHostRouter routerForTests() {
        return router;
    }

    @Override public Context androidContext() {
        return host.androidContext();
    }

    @Override public void updateTitle(String profileId, String title) {
        String id = normalize(profileId);
        synchronized (this) {
            workerTitles.put(id, title);
        }
        hostExecutor.execute(() -> {
            if (isActiveAndVisible(id)) host.updateTitle(id, title);
        });
    }

    @Override public void onRenderSurfaceChanged(String profileId, View surface) {
        String id = normalize(profileId);
        hostExecutor.execute(() -> {
            if (isActiveAndVisible(id)) {
                host.onRenderSurfaceChanged(id, surface);
                displayedProfileId = id;
            }
        });
    }

    private void renderActiveWorker(String profileId) {
        String id = normalize(profileId);
        Object candidate = manager.renderSurface(id);
        View surface = candidate instanceof View ? (View) candidate : null;
        String title;
        synchronized (this) {
            title = workerTitles.get(id);
        }
        hostExecutor.execute(() -> {
            if (!isActiveAndVisible(id)) return;
            if (title != null) host.updateTitle(id, title);
            host.onRenderSurfaceChanged(id, surface);
            displayedProfileId = id;
        });
    }

    private synchronized boolean isActiveAndVisible(String profileId) {
        return hostVisible && profileId.equals(manager.activeProfileId());
    }

    @Override public void reportFailure(String profileId, String message) {
        String id = normalize(profileId);
        hostExecutor.execute(() -> host.reportFailure(id, message));
    }

    @Override public void launchActivityForResult(Intent intent, int hostRequestCode) {
        hostExecutor.execute(() -> host.launchActivityForResult(intent, hostRequestCode));
    }

    @Override public void requestPermissions(String[] permissions, int hostRequestCode) {
        String[] copy = permissions == null ? null : permissions.clone();
        hostExecutor.execute(() -> host.requestWorkerPermissions(copy, hostRequestCode));
    }

    /**
     * Called after the router has already removed its request mappings. The
     * manager forgets natural termination without invoking worker.stop again.
     */
    @Override public void onWorkerDestroyed(String profileId) {
        String id = normalize(profileId);
        manager.forgetTerminatedWorker(id);
        if (!preservingShutdown) SessionRestoreStore.markStopped(host.androidContext(), id);
        synchronized (this) {
            workerTitles.remove(id);
        }
        hostExecutor.execute(() -> {
            if (id.equals(displayedProfileId)) {
                host.onRenderSurfaceChanged(id, null);
                displayedProfileId = null;
            }
            host.onWorkerDestroyed(id);
        });
    }

    private static String normalize(String profileId) {
        if (profileId == null || profileId.trim().isEmpty()) {
            throw new IllegalArgumentException("profile ID is empty");
        }
        return profileId.trim();
    }
}
