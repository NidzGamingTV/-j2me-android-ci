package ru.playsoftware.j2meloader.sessions;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * NRO-style process-local session manager foundation.
 *
 * Switching active profiles changes render focus only; it does not stop or
 * pause the inactive MIDlet. Every worker callback runs inside that worker's
 * immutable SessionRuntimeContext. Newly-created child threads inherit the
 * creating worker scope; pre-existing executor threads still use wrap(...).
 */
public final class SessionWorkerManager {
    public enum State {
        INACTIVE,
        ACTIVE,
        FAILED
    }

    public static final class Snapshot {
        public final String profileId;
        public final State state;
        public final boolean selected;
        public final Object renderSurface;

        private Snapshot(String profileId, State state, boolean selected,
                         Object renderSurface) {
            this.profileId = profileId;
            this.state = state;
            this.selected = selected;
            this.renderSurface = renderSurface;
        }
    }

    private static final class Entry {
        final SessionWorker worker;
        final SessionRuntimeContext runtimeContext;
        State state = State.INACTIVE;

        Entry(SessionWorker worker, SessionRuntimeContext runtimeContext) {
            this.worker = worker;
            this.runtimeContext = runtimeContext;
        }
    }

    private final Map<String, Entry> workers = new LinkedHashMap<>();
    private String activeProfileId;
    private boolean hostVisible = true;

    /**
     * Register a fully initialized worker without disturbing the current one.
     * The worker ID and immutable runtime context ID must agree.
     */
    public synchronized void register(SessionWorker worker) {
        if (worker == null) throw new IllegalArgumentException("worker is null");
        String id = normalize(worker.profileId());
        if (workers.containsKey(id)) {
            throw new IllegalStateException("worker already registered for profile " + id);
        }
        SessionRuntimeContext context = worker.runtimeContext();
        if (context == null || !id.equals(normalize(context.profileId()))) {
            throw new IllegalArgumentException("worker runtime context does not match profile " + id);
        }
        Entry entry = new Entry(worker, context);
        runScoped(entry, () -> worker.setRenderEnabled(false));
        workers.put(id, entry);
    }

    /**
     * Select an existing worker. Both workers stay registered; only render
     * focus changes. A failed activation attempts to restore the previous
     * worker's render focus and leaves the failed entry available for diagnosis.
     *
     * @return true when the active worker changed; false when it was already selected
     */
    public synchronized boolean select(String profileId) {
        String id = normalize(profileId);
        Entry next = workers.get(id);
        if (next == null) throw new IllegalArgumentException("unknown profile worker: " + id);
        if (next.state == State.FAILED) {
            throw new IllegalStateException("worker has failed: " + id);
        }
        if (id.equals(activeProfileId)) {
            if (hostVisible) runScoped(next, () -> next.worker.setRenderEnabled(true));
            return false;
        }

        String previousId = activeProfileId;
        Entry previous = previousId == null ? null : workers.get(previousId);
        if (previous != null) {
            runScoped(previous, () -> previous.worker.setRenderEnabled(false));
            previous.state = State.INACTIVE;
        }

        try {
            runScoped(next, () -> next.worker.setRenderEnabled(hostVisible));
            next.state = State.ACTIVE;
            activeProfileId = id;
            return true;
        } catch (RuntimeException failure) {
            next.state = State.FAILED;
            activeProfileId = null;
            if (previous != null) {
                try {
                    runScoped(previous, () -> previous.worker.setRenderEnabled(hostVisible));
                    previous.state = State.ACTIVE;
                    activeProfileId = previousId;
                } catch (RuntimeException restoreFailure) {
                    previous.state = State.FAILED;
                    failure.addSuppressed(restoreFailure);
                }
            }
            throw new IllegalStateException("could not activate profile worker " + id, failure);
        }
    }

    /**
     * Activity.onPause can be caused by a permission or recording overlay while
     * this host is still visible. Suspend only the selected renderer; do not
     * change host visibility or deliver MIDlet pauseApp().
     */
    public synchronized void onHostFocusLost() {
        Entry active = activeEntry();
        if (active == null || active.state == State.FAILED) return;
        runScoped(active, () -> active.worker.setRenderEnabled(false));
    }

    /**
     * Notify every live runtime that the Android host is no longer visible.
     * Tab selection is deliberately unchanged; only the active surface loses
     * render focus, while every worker receives the host lifecycle signal.
     */
    public synchronized void onHostPaused() {
        hostVisible = false;
        RuntimeException firstFailure = null;
        Entry active = activeEntry();
        if (active != null && active.state != State.FAILED) {
            try {
                runScoped(active, () -> active.worker.setRenderEnabled(false));
            } catch (RuntimeException failure) {
                active.state = State.FAILED;
                activeProfileId = null;
                firstFailure = failure;
            }
        }
        for (Map.Entry<String, Entry> item : workers.entrySet()) {
            Entry entry = item.getValue();
            if (entry.state == State.FAILED) continue;
            try {
                runScoped(entry, () -> entry.worker.onHostVisibilityChanged(false));
            } catch (RuntimeException failure) {
                entry.state = State.FAILED;
                if (item.getKey().equals(activeProfileId)) activeProfileId = null;
                if (firstFailure == null) firstFailure = failure;
                else firstFailure.addSuppressed(failure);
            }
        }
        if (firstFailure != null) {
            throw new IllegalStateException("one or more workers failed during host pause", firstFailure);
        }
    }

    /**
     * Notify every live runtime that the host is visible again, then restore
     * render focus only to the selected worker. This does not create/relaunch
     * any MIDlet and does not change the selected profile.
     */
    public synchronized void onHostResumed() {
        hostVisible = true;
        RuntimeException firstFailure = null;
        for (Map.Entry<String, Entry> item : workers.entrySet()) {
            Entry entry = item.getValue();
            if (entry.state == State.FAILED) continue;
            try {
                runScoped(entry, () -> entry.worker.onHostVisibilityChanged(true));
            } catch (RuntimeException failure) {
                entry.state = State.FAILED;
                if (item.getKey().equals(activeProfileId)) activeProfileId = null;
                if (firstFailure == null) firstFailure = failure;
                else firstFailure.addSuppressed(failure);
            }
        }
        Entry active = activeEntry();
        if (active != null && active.state != State.FAILED) {
            try {
                runScoped(active, () -> active.worker.setRenderEnabled(true));
            } catch (RuntimeException failure) {
                active.state = State.FAILED;
                activeProfileId = null;
                if (firstFailure == null) firstFailure = failure;
                else firstFailure.addSuppressed(failure);
            }
        }
        if (firstFailure != null) {
            throw new IllegalStateException("one or more workers failed during host resume", firstFailure);
        }
    }

    /**
     * Invoke one bounded update tick on each inactive worker that advertises
     * support. The caller controls cadence and must not run this during process
     * shutdown. No inactive worker is allowed to render to the active surface.
     */
    public synchronized int runBackgroundUpdateTick(long monotonicTimeMillis) {
        int[] updated = {0};
        for (Map.Entry<String, Entry> item : workers.entrySet()) {
            Entry entry = item.getValue();
            if (item.getKey().equals(activeProfileId) || entry.state == State.FAILED) continue;
            runScoped(entry, () -> {
                if (!entry.worker.supportsBackgroundUpdates()) return;
                entry.worker.onBackgroundUpdate(monotonicTimeMillis);
                updated[0]++;
            });
        }
        return updated[0];
    }

    /** Explicitly stop one selected worker; every other registered worker is untouched. */
    public synchronized boolean stop(String profileId) {
        String id = normalize(profileId);
        Entry entry = workers.get(id);
        if (entry == null) return false;
        if (id.equals(activeProfileId)) {
            runScoped(entry, () -> entry.worker.setRenderEnabled(false));
            activeProfileId = null;
        }
        try {
            runScoped(entry, entry.worker::stop);
            workers.remove(id);
            return true;
        } catch (RuntimeException failure) {
            entry.state = State.FAILED;
            throw new IllegalStateException("could not stop profile worker " + id, failure);
        }
    }

    /** Explicit global Stop-all operation; not used by tab switching. */
    public synchronized void stopAll() {
        List<String> ids = new ArrayList<>(workers.keySet());
        RuntimeException firstFailure = null;
        for (String id : ids) {
            try {
                stop(id);
            } catch (RuntimeException failure) {
                if (firstFailure == null) firstFailure = failure;
                else firstFailure.addSuppressed(failure);
            }
        }
        if (firstFailure != null) throw firstFailure;
    }

    /**
     * Forget a worker that has already terminated itself and reported completion.
     * This does not invoke stop() again or touch any other worker.
     */
    public synchronized boolean forgetTerminatedWorker(String profileId) {
        String id = normalize(profileId);
        Entry removed = workers.remove(id);
        if (removed == null) return false;
        if (id.equals(activeProfileId)) activeProfileId = null;
        return true;
    }

    /** Snapshot stable profile IDs without invoking worker callbacks. */
    public synchronized List<String> profileIds() {
        return Collections.unmodifiableList(new ArrayList<>(workers.keySet()));
    }

    public synchronized int workerCount() {
        return workers.size();
    }

    /** Read one worker's Android render surface inside its runtime scope. */
    public synchronized Object renderSurface(String profileId) {
        Entry entry = workers.get(normalize(profileId));
        if (entry == null || entry.state == State.FAILED) return null;
        Object[] surface = new Object[1];
        runScoped(entry, () -> surface[0] = entry.worker.renderSurface());
        return surface[0];
    }

    public synchronized String activeProfileId() {
        return activeProfileId;
    }

    public synchronized State stateOf(String profileId) {
        Entry entry = workers.get(normalize(profileId));
        return entry == null ? null : entry.state;
    }

    public synchronized SessionWorker worker(String profileId) {
        Entry entry = workers.get(normalize(profileId));
        return entry == null ? null : entry.worker;
    }

    public synchronized List<Snapshot> snapshot() {
        List<Snapshot> result = new ArrayList<>(workers.size());
        for (Map.Entry<String, Entry> item : workers.entrySet()) {
            Entry entry = item.getValue();
            Object[] surface = new Object[1];
            runScoped(entry, () -> surface[0] = entry.worker.renderSurface());
            result.add(new Snapshot(item.getKey(), entry.state,
                item.getKey().equals(activeProfileId), surface[0]));
        }
        return Collections.unmodifiableList(result);
    }

    private static void runScoped(Entry entry, Runnable operation) {
        SessionRuntimeScope.run(entry.runtimeContext, operation);
    }

    private Entry activeEntry() {
        return activeProfileId == null ? null : workers.get(activeProfileId);
    }

    private static String normalize(String profileId) {
        if (profileId == null || profileId.trim().isEmpty()) {
            throw new IllegalArgumentException("profile ID is empty");
        }
        return profileId.trim();
    }
}
