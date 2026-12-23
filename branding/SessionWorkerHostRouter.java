package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;
import android.view.View;

import java.util.LinkedHashMap;
import java.util.Iterator;
import java.util.Map;

/**
 * Parent-loaded host callback router for multiple child-loaded workers.
 *
 * Android request codes are allocated uniquely across workers and mapped back
 * to each worker's original MIDP request code. The Activity implements
 * PlatformCallbacks and remains the only Android Activity in the process.
 */
public final class SessionWorkerHostRouter implements SessionWorkerBridge.Host {
    /** Parent-visible callback target; implementations must not expose J2ME classes. */
    public interface WorkerResultTarget {
        String profileId();
        void onActivityResult(int requestCode, int resultCode, Intent data);
        void onRequestPermissionsResult(
            int requestCode, String[] permissions, int[] grantResults);
        void dispatchKeyEvent(int action, int keyCode, int repeatCount, int metaState);
        void dispatchPointerEvent(
            int action, float x, float y, int pointerId, long eventTimeMillis);
    }

    private static final int FIRST_ROUTED_REQUEST_CODE = 0x4000;
    private static final int LAST_ROUTED_REQUEST_CODE = 0x7fff;
    private static final int ROUTED_REQUEST_CODE_COUNT =
        LAST_ROUTED_REQUEST_CODE - FIRST_ROUTED_REQUEST_CODE + 1;

    public interface PlatformCallbacks {
        default Context androidContext() { return null; }
        void updateTitle(String profileId, String title);
        void onRenderSurfaceChanged(String profileId, View surface);
        void reportFailure(String profileId, String message);
        void launchActivityForResult(Intent intent, int hostRequestCode);
        void requestPermissions(String[] permissions, int hostRequestCode);
        void onWorkerDestroyed(String profileId);
    }

    private enum RequestKind { ACTIVITY, PERMISSION }

    private static final class PendingRequest {
        final String profileId;
        final int workerRequestCode;
        final RequestKind kind;

        PendingRequest(String profileId, int workerRequestCode, RequestKind kind) {
            this.profileId = profileId;
            this.workerRequestCode = workerRequestCode;
            this.kind = kind;
        }
    }

    private final PlatformCallbacks platform;
    private final Map<String, WorkerResultTarget> workers = new LinkedHashMap<>();
    private final Map<Integer, PendingRequest> pending = new LinkedHashMap<>();
    private int nextHostRequestCode = FIRST_ROUTED_REQUEST_CODE;
    private String focusedProfileId;

    public SessionWorkerHostRouter(PlatformCallbacks platform) {
        if (platform == null) throw new IllegalArgumentException("platform callbacks are null");
        this.platform = platform;
    }

    /** Attach before Worker.initialize() so callbacks always resolve to a handle. */
    public void attachWorker(SessionWorkerHandle handle) {
        if (handle == null) throw new IllegalArgumentException("worker handle is null");
        attachWorkerTarget(handle);
    }

    /** Attach a parent-safe result target for a registered profile. */
    public synchronized void attachWorkerTarget(WorkerResultTarget target) {
        if (target == null) throw new IllegalArgumentException("worker result target is null");
        String id = normalize(target.profileId());
        if (workers.containsKey(id)) {
            throw new IllegalStateException("worker already attached: " + id);
        }
        workers.put(id, target);
    }

    /**
     * Select the only worker allowed to receive host input. The Activity/manager
     * owner must call this whenever render focus changes; null clears focus.
     */
    public synchronized void setInputFocus(String profileId) {
        if (profileId == null) {
            focusedProfileId = null;
            return;
        }
        String id = normalize(profileId);
        requireAttached(id);
        focusedProfileId = id;
    }

    /** Deliver a key event only to the current input-focused worker. */
    public boolean dispatchKeyEvent(int action, int keyCode, int repeatCount, int metaState) {
        WorkerResultTarget target;
        synchronized (this) {
            target = focusedProfileId == null ? null : workers.get(focusedProfileId);
        }
        if (target == null) return false;
        target.dispatchKeyEvent(action, keyCode, repeatCount, metaState);
        return true;
    }

    /** Deliver a pointer event only to the current input-focused worker. */
    public boolean dispatchPointerEvent(
            int action, float x, float y, int pointerId, long eventTimeMillis) {
        WorkerResultTarget target;
        synchronized (this) {
            target = focusedProfileId == null ? null : workers.get(focusedProfileId);
        }
        if (target == null) return false;
        target.dispatchPointerEvent(action, x, y, pointerId, eventTimeMillis);
        return true;
    }

    public synchronized String focusedProfileId() {
        return focusedProfileId;
    }

    /** Detach routing only; lifecycle/teardown remains an explicit owner action. */
    public synchronized boolean detachWorker(String profileId) {
        String id = normalize(profileId);
        WorkerResultTarget removed = workers.remove(id);
        if (id.equals(focusedProfileId)) focusedProfileId = null;
        removePendingFor(id);
        return removed != null;
    }

    @Override public Context androidContext() {
        return platform.androidContext();
    }

    @Override public void updateTitle(String profileId, String title) {
        requireAttached(profileId);
        platform.updateTitle(profileId, title);
    }

    @Override public void onRenderSurfaceChanged(String profileId, View surface) {
        String id = normalize(profileId);
        requireAttached(id);
        platform.onRenderSurfaceChanged(id, surface);
    }

    @Override public void reportFailure(String profileId, String message) {
        platform.reportFailure(normalize(profileId), message);
    }

    @Override public void launchActivityForResult(
            String profileId, int requestCode, Intent intent) {
        String id = normalize(profileId);
        requireAttached(id);
        int hostCode = allocateRequestCode(id, requestCode, RequestKind.ACTIVITY);
        try {
            platform.launchActivityForResult(intent, hostCode);
        } catch (RuntimeException failure) {
            removePending(hostCode);
            throw failure;
        }
    }

    @Override public void requestPermissions(
            String profileId, int requestCode, String[] permissions) {
        String id = normalize(profileId);
        requireAttached(id);
        if (permissions == null || permissions.length == 0) {
            throw new IllegalArgumentException("permission request is empty");
        }
        int hostCode = allocateRequestCode(id, requestCode, RequestKind.PERMISSION);
        try {
            platform.requestPermissions(permissions.clone(), hostCode);
        } catch (RuntimeException failure) {
            removePending(hostCode);
            throw failure;
        }
    }

    /**
     * Route a host Activity result to the originating worker's original code.
     * @return true if the request code belonged to a worker.
     */
    public boolean onActivityResult(int hostRequestCode, int resultCode, Intent data) {
        PendingRequest request = takePending(hostRequestCode, RequestKind.ACTIVITY);
        if (request == null) return false;
        WorkerResultTarget target = attached(request.profileId);
        if (target != null) target.onActivityResult(request.workerRequestCode, resultCode, data);
        return true;
    }

    /**
     * Route a host permission result to the originating worker's original code.
     * @return true if the request code belonged to a worker.
     */
    public boolean onRequestPermissionsResult(
            int hostRequestCode, String[] permissions, int[] grantResults) {
        PendingRequest request = takePending(hostRequestCode, RequestKind.PERMISSION);
        if (request == null) return false;
        WorkerResultTarget target = attached(request.profileId);
        if (target != null) {
            target.onRequestPermissionsResult(
                request.workerRequestCode,
                permissions == null ? null : permissions.clone(),
                grantResults == null ? null : grantResults.clone());
        }
        return true;
    }

    @Override public void onWorkerDestroyed(String profileId) {
        String id = normalize(profileId);
        boolean wasAttached;
        synchronized (this) {
            wasAttached = workers.remove(id) != null;
            if (id.equals(focusedProfileId)) focusedProfileId = null;
            removePendingFor(id);
        }
        if (wasAttached) platform.onWorkerDestroyed(id);
    }

    public synchronized boolean hasWorker(String profileId) {
        return workers.containsKey(normalize(profileId));
    }

    public synchronized int workerCount() {
        return workers.size();
    }

    public synchronized int pendingRequestCount() {
        return pending.size();
    }

    private synchronized int allocateRequestCode(
            String profileId, int workerRequestCode, RequestKind kind) {
        requireAttached(profileId);
        for (int checked = 0; checked < ROUTED_REQUEST_CODE_COUNT; checked++) {
            int candidate = nextHostRequestCode;
            nextHostRequestCode = candidate == LAST_ROUTED_REQUEST_CODE
                ? FIRST_ROUTED_REQUEST_CODE : candidate + 1;
            if (!pending.containsKey(candidate)) {
                pending.put(candidate, new PendingRequest(profileId, workerRequestCode, kind));
                return candidate;
            }
        }
        throw new IllegalStateException("no Android Activity request codes are available");
    }

    private synchronized PendingRequest takePending(int hostCode, RequestKind expectedKind) {
        PendingRequest request = pending.get(hostCode);
        if (request == null || request.kind != expectedKind) return null;
        pending.remove(hostCode);
        return request;
    }

    private synchronized void removePending(int hostCode) {
        pending.remove(hostCode);
    }

    private void removePendingFor(String profileId) {
        Iterator<Map.Entry<Integer, PendingRequest>> iterator = pending.entrySet().iterator();
        while (iterator.hasNext()) {
            if (profileId.equals(iterator.next().getValue().profileId)) iterator.remove();
        }
    }

    private synchronized WorkerResultTarget attached(String profileId) {
        return workers.get(profileId);
    }

    private synchronized void requireAttached(String profileId) {
        String id = normalize(profileId);
        if (!workers.containsKey(id)) {
            throw new IllegalStateException("worker is not attached to host router: " + id);
        }
    }

    private static String normalize(String profileId) {
        if (profileId == null || profileId.trim().isEmpty()) {
            throw new IllegalArgumentException("profile ID is empty");
        }
        return profileId.trim();
    }
}
