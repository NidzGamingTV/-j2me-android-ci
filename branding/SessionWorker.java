package ru.playsoftware.j2meloader.sessions;

/**
 * Parent-loaded contract between the Android host/session manager and one
 * isolated J2ME runtime worker.
 *
 * Implementations must keep their MIDlet, Display, event queue, render state,
 * properties and RMS access inside their worker runtime. The host should only
 * exchange profile IDs, display metadata and Android View surfaces through
 * this interface.
 */
public interface SessionWorker {
    /** Stable profile ID; never use a tab index as worker identity. */
    String profileId();

    /** Parent-visible Android View (or another host-approved render surface). */
    Object renderSurface();

    /**
     * Changes render focus only. It must not call MIDlet.pauseApp(),
     * destroyApp(), release RMS data or terminate a worker thread.
     */
    void setRenderEnabled(boolean enabled);

    /** Whether this MIDlet/runtime supports bounded inactive background ticks. */
    boolean supportsBackgroundUpdates();

    /** One bounded update tick; must not render to the visible host surface. */
    void onBackgroundUpdate(long monotonicTimeMillis);

    /** Explicit user-requested stop of this worker only. */
    void stop();
}
