package ru.playsoftware.j2meloader.sessions;

import android.content.Intent;
import android.view.View;

import java.lang.reflect.Method;

/**
 * Parent-loaded adapter that binds every host-to-worker callback to the
 * worker's immutable runtime context and exposes it to SessionWorkerManager.
 */
public final class SessionWorkerHandle implements SessionWorker, SessionWorkerHostRouter.WorkerResultTarget {
    private final SessionRuntimeContext runtimeContext;
    private final SessionWorkerBridge.Worker worker;

    SessionWorkerHandle(SessionRuntimeContext runtimeContext,
                        SessionWorkerBridge.Worker worker) {
        if (runtimeContext == null) throw new IllegalArgumentException("runtimeContext is null");
        if (worker == null) throw new IllegalArgumentException("worker is null");
        if (!runtimeContext.profileId().equals(worker.profileId())) {
            throw new IllegalArgumentException("worker profile does not match runtime context");
        }
        this.runtimeContext = runtimeContext;
        this.worker = worker;
    }

    @Override public String profileId() {
        return runtimeContext.profileId();
    }

    @Override public SessionRuntimeContext runtimeContext() {
        return runtimeContext;
    }

    ClassLoader workerClassLoader() {
        return worker.getClass().getClassLoader();
    }

    @Override public View renderSurface() {
        final View[] surface = new View[1];
        SessionRuntimeScope.run(runtimeContext, () -> surface[0] = worker.renderSurface());
        return surface[0];
    }

    @Override public void setRenderEnabled(boolean enabled) {
        SessionRuntimeScope.run(runtimeContext, () -> worker.setRenderEnabled(enabled));
    }

    /** Run once after registration; the caller owns any failure/rollback policy. */
    public void initialize() throws Exception {
        SessionRuntimeScope.call(runtimeContext, () -> {
            worker.initialize();
            return null;
        });
    }

    /** Host visibility is distinct from MIDlet pause/resume lifecycle. */
    @Override public void onHostVisibilityChanged(boolean visible) {
        SessionRuntimeScope.run(runtimeContext, () -> {
            try {
                ClassLoader workerLoader = worker.getClass().getClassLoader();
                Class<?> lifecycle = Class.forName(
                    "javax.microedition.shell.SessionWorkerLifecycle", true, workerLoader);
                if (lifecycle.getClassLoader() != workerLoader) {
                    throw new IllegalStateException(
                        "worker lifecycle helper is not child-loaded");
                }
                Method callback = lifecycle.getMethod(
                    "onHostVisibilityChanged", boolean.class);
                callback.invoke(null, visible);
            } catch (ReflectiveOperationException failure) {
                throw new IllegalStateException(
                    "cannot update child worker host visibility", failure);
            }
            worker.onHostVisibilityChanged(visible);
        });
    }

    @Override public void dispatchKeyEvent(int action, int keyCode, int repeatCount, int metaState) {
        SessionRuntimeScope.run(runtimeContext,
            () -> worker.dispatchKeyEvent(action, keyCode, repeatCount, metaState));
    }

    @Override public void dispatchPointerEvent(int action, float x, float y, int pointerId,
                                     long eventTimeMillis) {
        SessionRuntimeScope.run(runtimeContext,
            () -> worker.dispatchPointerEvent(action, x, y, pointerId, eventTimeMillis));
    }

    public void onActivityResult(int requestCode, int resultCode, Intent data) {
        SessionRuntimeScope.run(runtimeContext,
            () -> worker.onActivityResult(requestCode, resultCode, data));
    }

    public void onRequestPermissionsResult(int requestCode, String[] permissions,
                                           int[] grantResults) {
        SessionRuntimeScope.run(runtimeContext,
            () -> worker.onRequestPermissionsResult(requestCode, permissions, grantResults));
    }

    @Override public boolean supportsBackgroundUpdates() {
        final boolean[] supported = new boolean[1];
        SessionRuntimeScope.run(runtimeContext,
            () -> supported[0] = worker.supportsBackgroundUpdates());
        return supported[0];
    }

    @Override public void onBackgroundUpdate(long monotonicTimeMillis) {
        SessionRuntimeScope.run(runtimeContext,
            () -> worker.onBackgroundUpdate(monotonicTimeMillis));
    }

    @Override public void stop() {
        SessionRuntimeScope.run(runtimeContext, () -> worker.stop());
    }
}
