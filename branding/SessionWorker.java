package ru.playsoftware.j2meloader.sessions;

/**
 * Parent-loaded contract between the Android host/session manager and one
 * isolated J2ME runtime worker.
 *
 * Implementations keep MIDlet/runtime objects inside their worker runtime.
 * Every lifecycle/render callback is invoked with runtimeContext() bound to
 * the current thread. Worker-created asynchronous tasks must use
 * SessionRuntimeScope.wrap(...) explicitly.
 */
public interface SessionWorker {
    /** Stable profile ID; never use a tab index as worker identity. */
    String profileId();

    /** Immutable per-profile path/configuration context. */
    SessionRuntimeContext runtimeContext();

    /** Parent-visible Android View (or another host-approved render surface). */
    Object renderSurface();

    /**
     * Changes render focus only. It must not call MIDlet.pauseApp(),
     * destroyApp(), release RMS data or terminate a worker thread.
     */
    void setRenderEnabled(boolean enabled);

    /**
     * Notifies this worker that the single Android host Activity is pausing
     * or resuming. This is not a tab-switch signal; all live workers receive it.
     */
    default void onHostVisibilityChanged(boolean visible) { }

    /** Whether this MIDlet/runtime supports bounded inactive background ticks. */
    boolean supportsBackgroundUpdates();

    /** One bounded update tick; must not render to the active host surface. */
    void onBackgroundUpdate(long monotonicTimeMillis);

    /** Explicit user-requested stop of this worker only. */
    void stop();
}
