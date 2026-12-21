package javax.microedition.shell;

import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;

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
            workerMode = true;
        }
    }

    public static boolean isWorkerMode() {
        return workerMode;
    }

    public static String profileId() {
        return profileId;
    }

    /**
     * Report natural MIDlet termination once. Keep workerMode set after the
     * callback so a late callback can never fall back to process termination.
     */
    public static void notifyWorkerDestroyed() {
        SessionWorkerBridge.Host callback;
        String id;
        synchronized (LOCK) {
            if (!workerMode || destructionReported) return;
            destructionReported = true;
            callback = host;
            host = null;
            id = profileId;
        }
        if (callback != null) {
            callback.onWorkerDestroyed(id);
        }
    }

    /** Package-private reset available only to same-package JVM regression tests. */
    static void resetForTests() {
        synchronized (LOCK) {
            host = null;
            profileId = null;
            workerMode = false;
            destructionReported = false;
        }
    }
}
