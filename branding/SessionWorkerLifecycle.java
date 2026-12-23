package javax.microedition.shell;

import android.content.Context;
import android.content.Intent;
import android.view.View;

import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;
import ru.playsoftware.j2meloader.sessions.SessionWorkerRecoveryStore;

import java.lang.reflect.Method;

/**
 * Child-loader-local lifecycle channel for a single isolated MIDlet worker.
 *
 * This class must be defined by the same child loader as MidletThread. Its
 * parent-visible callback contract contains only the shared Host SPI.
 */
public final class SessionWorkerLifecycle {
    private static final Object LOCK = new Object();
    private static volatile SessionWorkerBridge.Host host;
    private static volatile String profileId;
    private static volatile boolean workerMode;
    private static volatile boolean hostVisible = true;
    private static volatile boolean renderEnabled;
    // Tab-only surface handoffs must not become MIDlet lifecycle notifications.
    // Surface callbacks may arrive after later tab clicks; count each queued handoff.
    private static int pendingSurfaceHandoffs;
    private static int pendingSurfaceRestores;
    private static boolean destructionReported;

    private SessionWorkerLifecycle() { }

    /** Bind exactly one worker identity to this child-loaded runtime. */
    public static void bind(String id, SessionWorkerBridge.Host callbackHost) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("invalid worker profile ID");
        }
        if (callbackHost == null) {
            throw new IllegalArgumentException("worker host callback is null");
        }
        synchronized (LOCK) {
            if (workerMode) {
                throw new IllegalStateException(
                    "this child runtime is already bound to a worker");
            }
            profileId = id;
            host = callbackHost;
            destructionReported = false;
            hostVisible = true;
            renderEnabled = false;
            pendingSurfaceHandoffs = 0;
            pendingSurfaceRestores = 0;
            workerMode = true;
        }
        try {
            bindContextHolder(callbackHost.androidContext());
        } catch (RuntimeException failure) {
            synchronized (LOCK) {
                host = null;
                profileId = null;
                workerMode = false;
            }
            throw failure;
        }
    }

    private static void bindContextHolder(Context context) {
        if (context == null) return;
        try {
            ClassLoader workerLoader = SessionWorkerLifecycle.class.getClassLoader();
            Class<?> activityType = Class.forName(
                "javax.microedition.shell.MicroActivity", true, workerLoader);
            if (activityType.getClassLoader() == workerLoader) {
                throw new IllegalStateException(
                    "manifest MicroActivity must be parent-loaded");
            }
            if (!activityType.isInstance(context)) {
                throw new IllegalArgumentException(
                    "host Android Context must be the manifest MicroActivity");
            }
            Class<?> holder = Class.forName(
                "javax.microedition.util.ContextHolder", true, workerLoader);
            if (holder.getClassLoader() != workerLoader) {
                throw new IllegalStateException(
                    "worker ContextHolder must be child-loaded");
            }
            Method setter = holder.getMethod("setCurrentActivity", activityType);
            setter.invoke(null, context);
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException(
                "cannot bind the child ContextHolder to the shared host Activity", failure);
        }
    }

    private static void clearContextHolderActivity() {
        try {
            ClassLoader workerLoader = SessionWorkerLifecycle.class.getClassLoader();
            Class<?> activityType = Class.forName(
                "javax.microedition.shell.MicroActivity", true, workerLoader);
            Class<?> holder = Class.forName(
                "javax.microedition.util.ContextHolder", true, workerLoader);
            Method setter = holder.getMethod("setCurrentActivity", activityType);
            setter.invoke(null, new Object[] {null});
        } catch (ReflectiveOperationException ignored) {
            // Best-effort release during terminal cleanup.
        }
    }

    public static boolean isWorkerMode() {
        return workerMode;
    }

    public static String profileId() {
        return profileId;
    }

    /** Host visibility is updated by the parent adapter, not by tab selection. */
    public static void onHostVisibilityChanged(boolean visible) {
        if (!workerMode) return;
        synchronized (LOCK) {
            hostVisible = visible;
            if (!visible) {
                // An actual Activity background transition is not a tab handoff.
                pendingSurfaceHandoff = false;
                pendingSurfaceRestore = false;
            }
        }
    }

    /** Render focus is independent of MIDlet lifecycle and Activity visibility. */
    public static void setRenderEnabled(boolean enabled) {
        if (!workerMode) return;
        synchronized (LOCK) {
            if (hostVisible && renderEnabled && !enabled) {
                pendingSurfaceHandoffs = Math.min(32, pendingSurfaceHandoffs + 1);
            }
            renderEnabled = enabled;
        }
    }

    /** True only while this worker owns the visible host render focus. */
    public static boolean isRenderEnabled() {
        return !workerMode || (hostVisible && renderEnabled);
    }

    /** Consume a SurfaceView destruction caused by moving this worker behind another tab. */
    public static boolean consumeTabSurfaceDestroyed() {
        synchronized (LOCK) {
            if (!workerMode || !hostVisible || pendingSurfaceHandoffs == 0) return false;
            pendingSurfaceHandoffs--;
            pendingSurfaceRestores = Math.min(32, pendingSurfaceRestores + 1);
            return true;
        }
    }

    /** Suppress the matching showNotify when this same tab is selected again. */
    public static boolean consumeTabSurfaceRestored() {
        synchronized (LOCK) {
            if (!workerMode || !hostVisible || !renderEnabled || pendingSurfaceRestores == 0) {
                return false;
            }
            pendingSurfaceRestores--;
            return true;
        }
    }

    public static boolean isHostVisible() {
        return !workerMode || (hostVisible && renderEnabled);
    }

    /** Publish the current child Displayable's Android View without crossing its type. */
    public static void publishRenderSurface(View surface) {
        SessionWorkerBridge.Host callback = host;
        String id = profileId;
        if (!workerMode || callback == null) return;
        try {
            callback.onRenderSurfaceChanged(id, surface);
        } catch (Throwable ignored) {
            // Rendering callbacks are isolated from the MIDlet worker's lifecycle.
        }
    }

    /** Request parent-owned Activity and permission APIs with worker-local IDs. */
    public static void startActivityForResult(Intent intent, int requestCode) {
        SessionWorkerBridge.Host callback = host;
        String id = profileId;
        if (workerMode && callback != null) {
            callback.launchActivityForResult(id, requestCode, intent);
        }
    }

    public static void requestPermissions(String[] permissions, int requestCode) {
        SessionWorkerBridge.Host callback = host;
        String id = profileId;
        if (workerMode && callback != null && permissions != null && permissions.length > 0) {
            callback.requestPermissions(id, requestCode, permissions.clone());
        }
    }

    /** Publish the active Displayable title as a platform-safe string. */
    public static void updateTitle(String title) {
        SessionWorkerBridge.Host callback = host;
        String id = profileId;
        if (!workerMode || callback == null) return;
        try {
            callback.updateTitle(id, title);
        } catch (Throwable ignored) {
            // UI title callbacks cannot crash a MIDlet worker.
        }
    }

    /**
     * Report natural MIDlet termination once. Keep workerMode set after the
     * callback so a late callback can never fall back to process termination.
     */
    public static void notifyWorkerFailed(Throwable failure) {
        SessionWorkerBridge.Host callback;
        String id;
        synchronized (LOCK) {
            if (!workerMode || destructionReported) return;
            callback = host;
            id = profileId;
        }
        if (callback != null) {
            String message = failure == null
                ? "MIDlet worker failed with an unknown error"
                : failure.getClass().getName() + ": " + String.valueOf(failure.getMessage());
            try {
                Context context = callback.androidContext();
                if (context != null) {
                    SessionWorkerRecoveryStore.markFailed(context, id, message);
                }
                callback.reportFailure(id, message);
            } catch (Throwable ignored) {
                // A faulty host callback must not turn one worker crash into a process crash.
            }
        }
        notifyWorkerDestroyed();
    }

    public static void notifyWorkerDestroyed() {
        SessionWorkerBridge.Host callback;
        String id;
        synchronized (LOCK) {
            if (!workerMode || destructionReported) return;
            destructionReported = true;
            callback = host;
            host = null;
            id = profileId;
            pendingSurfaceHandoff = false;
            pendingSurfaceRestore = false;
        }
        clearContextHolderActivity();
        if (callback != null) {
            try {
                Context context = callback.androidContext();
                if (context != null) {
                    SessionWorkerRecoveryStore.markStoppedUnlessFailed(context, id);
                }
                callback.onWorkerDestroyed(id);
            } catch (Throwable ignored) {
                // Host cleanup failures must not escape into the worker thread.
            }
        }
    }

    /**
     * Clear a temporary runtime binding used only to inspect a converted game
     * before any MIDlet worker is created. Unlike terminal worker destruction,
     * this resets the one-loader lifecycle so the same temporary loader can be
     * discarded without notifying the live worker registry.
     */
    public static void releasePreparation() {
        synchronized (LOCK) {
            if (!workerMode || destructionReported) return;
            host = null;
            profileId = null;
            workerMode = false;
            hostVisible = true;
            renderEnabled = false;
            pendingSurfaceHandoff = false;
            pendingSurfaceRestore = false;
            destructionReported = false;
        }
        clearContextHolderActivity();
    }

    /** Package-private reset available only to same-package JVM regression tests. */
    static void resetForTests() {
        synchronized (LOCK) {
            host = null;
            profileId = null;
            workerMode = false;
            hostVisible = true;
            renderEnabled = false;
            pendingSurfaceHandoff = false;
            pendingSurfaceRestore = false;
            destructionReported = false;
        }
    }
}
