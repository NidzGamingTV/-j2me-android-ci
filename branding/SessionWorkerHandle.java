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
    private final SessionWorkerBridge.Host lifecycleHost;
    private boolean initializationAttempted;

    SessionWorkerHandle(SessionRuntimeContext runtimeContext,
                        SessionWorkerBridge.Worker worker,
                        SessionWorkerBridge.Host lifecycleHost) {
        if (runtimeContext == null) throw new IllegalArgumentException("runtimeContext is null");
        if (worker == null) throw new IllegalArgumentException("worker is null");
        if (!runtimeContext.profileId().equals(worker.profileId())) {
            throw new IllegalArgumentException("worker profile does not match runtime context");
        }
        if (lifecycleHost == null) throw new IllegalArgumentException("lifecycleHost is null");
        this.runtimeContext = runtimeContext;
        this.worker = worker;
        this.lifecycleHost = lifecycleHost;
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

    /**
     * Bind the child-loaded lifecycle to its parent host exactly once, before
     * any worker implementation can initialize J2ME runtime state. Centralizing
     * this here prevents test workers and alternate factories from bypassing
     * host completion routing or process-safe teardown.
     */
    public synchronized void initialize() throws Exception {
        if (initializationAttempted) {
            throw new IllegalStateException("worker initialization was already attempted");
        }
        initializationAttempted = true;
        SessionRuntimeScope.call(runtimeContext, () -> {
            bindWorkerLifecycle();
            worker.initialize();
            return null;
        });
    }

    private void bindWorkerLifecycle() throws Exception {
        ClassLoader workerLoader = worker.getClass().getClassLoader();
        Class<?> lifecycle = Class.forName(
            "javax.microedition.shell.SessionWorkerLifecycle", true, workerLoader);
        if (lifecycle.getClassLoader() != workerLoader) {
            throw new IllegalStateException("worker lifecycle helper is not child-loaded");
        }
        Method bind = lifecycle.getMethod(
            "bind", String.class, SessionWorkerBridge.Host.class);
        try {
            bind.invoke(null, profileId(), lifecycleHost);
        } catch (java.lang.reflect.InvocationTargetException failure) {
            Throwable cause = failure.getCause();
            if (cause instanceof Exception) throw (Exception) cause;
            if (cause instanceof Error) throw (Error) cause;
            throw new IllegalStateException("worker lifecycle binding failed", cause);
        }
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
