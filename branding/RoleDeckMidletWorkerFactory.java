package javax.microedition.shell;

import android.content.Context;
import android.content.Intent;
import android.view.View;

import java.io.File;
import java.util.LinkedHashMap;

import javax.microedition.lcdui.Canvas;
import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Displayable;
import javax.microedition.util.ContextHolder;

import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;

/**
 * J2ME worker factory for one isolated RoleDeck Profile/Session tab.
 *
 * This class is child-loaded together with MIDP/J2ME runtime classes. Each
 * Session owns its MIDlet lifecycle, runtime state, Canvas and overlay View.
 * Android host interaction crosses the boundary only through the parent-safe
 * SessionWorkerBridge contract.
 */
public final class RoleDeckMidletWorkerFactory implements SessionWorkerBridge.Factory {
    public RoleDeckMidletWorkerFactory() { }

    @Override
    public SessionWorkerBridge.Worker create(
            SessionWorkerBridge.LaunchSpec spec,
            SessionWorkerBridge.Host host) {
        if (spec == null) throw new IllegalArgumentException("launch spec is null");
        if (host == null) throw new IllegalArgumentException("worker host is null");
        return new MidletWorker(spec, host);
    }

    /**
     * Read MIDlet descriptor entries without initializing Display, Graphics3D,
     * ContextHolder, or starting a worker lifecycle.
     */
    public static String[] listMidlets(
            String gameDirectory,
            Context context,
            ru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext)
            throws Exception {
        if (gameDirectory == null || context == null || runtimeContext == null) {
            throw new IllegalArgumentException("MIDlet inspection arguments are incomplete");
        }
        File directory = new File(gameDirectory);
        if (!directory.isDirectory()) {
            throw new IllegalArgumentException("converted game directory is missing");
        }
        return ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.call(
            runtimeContext, () -> {
                MicroLoader loader = new MicroLoader(context, directory.getAbsolutePath());
                LinkedHashMap<String, String> midlets = loader.loadMIDletList();
                String[] result = new String[midlets.size() * 2];
                int index = 0;
                for (java.util.Map.Entry<String, String> item : midlets.entrySet()) {
                    result[index++] = item.getKey();
                    result[index++] = item.getValue();
                }
                return result;
            });
    }

    private static final class MidletWorker implements SessionWorkerBridge.Worker {
        private final SessionWorkerBridge.LaunchSpec spec;
        private final SessionWorkerBridge.Host host;
        private MicroLoader microLoader;
        private boolean initialized;
        private boolean stopped;
        private boolean pausedForHiddenHost;
        private boolean pendingInitialStart;

        MidletWorker(SessionWorkerBridge.LaunchSpec spec, SessionWorkerBridge.Host host) {
            this.spec = spec;
            this.host = host;
        }

        @Override public String profileId() {
            return spec.profileId();
        }

        @Override public void initialize() throws Exception {
            if (initialized) throw new IllegalStateException("worker already initialized");
            if (stopped) throw new IllegalStateException("worker was already stopped");

            Context context = host.androidContext();
            if (!(context instanceof MicroActivity)) {
                throw new IllegalStateException(
                    "worker host must be the parent-loaded MicroActivity");
            }

            File dexFile = new File(spec.gameDexPath());
            File gameDirectory = dexFile.getParentFile();
            if (gameDirectory == null || !gameDirectory.isDirectory()) {
                throw new IllegalArgumentException(
                    "converted game directory is missing for profile " + profileId());
            }

            // MicroLoader.init() creates the game's data directories before
            // MidletThread constructs AppClassLoader. Prime the worker-local
            // AppClassLoader data root now, while this worker's runtime scope is
            // bound, so init() never reads its still-null static dataDir.
            AppClassLoader.setDataDir(gameDirectory);
            microLoader = new MicroLoader(context, gameDirectory.getAbsolutePath());
            if (!microLoader.init()) {
                throw new IllegalStateException(
                    "game configuration could not be loaded for profile " + profileId());
            }
            microLoader.applyConfiguration();

            LinkedHashMap<String, String> midlets = microLoader.loadMIDletList();
            if (!midlets.containsKey(spec.mainClassName())) {
                throw new IllegalArgumentException(
                    "selected MIDlet class is not present in the assigned game: "
                        + spec.mainClassName());
            }

            initialized = true;
            MidletThread.create(microLoader, spec.mainClassName());
            boolean hostVisible = context instanceof MicroActivity
                && ((MicroActivity) context).isVisible();
            if (hostVisible) {
                MidletThread.resumeApp();
            } else {
                // Host intents are processed from Activity.onCreate(), before
                // MicroActivity.onResume() marks the window visible. Queue the
                // first start until the host controller receives onHostResumed().
                pendingInitialStart = true;
            }
        }

        @Override public View renderSurface() {
            Display display = Display.getDisplay(null);
            if (display == null) return null;
            Displayable current = display.getCurrent();
            return current == null ? null : current.getDisplayableView();
        }

        @Override public void setRenderEnabled(boolean enabled) {
            SessionWorkerLifecycle.setRenderEnabled(enabled);
            if (enabled) {
                Canvas canvas = activeCanvas();
                if (canvas != null) canvas.repaint();
            }
        }

        @Override public void onHostVisibilityChanged(boolean visible) {
            // This callback is Activity/background visibility only. Selecting another
            // Session tab changes render focus but never pauses this MIDlet.
            boolean keepPlaying = spec.runtimeContext().backgroundAllowed();
            if (visible && pendingInitialStart && initialized && !stopped) {
                pendingInitialStart = false;
                pausedForHiddenHost = false;
                MidletThread.resumeApp();
            } else if (!visible && !keepPlaying && !pausedForHiddenHost) {
                MidletThread.pauseApp();
                pausedForHiddenHost = true;
            } else if (visible && pausedForHiddenHost) {
                pausedForHiddenHost = false;
                MidletThread.resumeApp();
            }
        }

        @Override public void dispatchKeyEvent(
                int action, int keyCode, int repeatCount, int metaState) {
            Canvas canvas = activeCanvas();
            if (canvas == null) return;
            if (action == 0) {
                if (repeatCount > 0) canvas.postKeyRepeated(keyCode);
                else canvas.postKeyPressed(keyCode);
            } else if (action == 1) {
                canvas.postKeyReleased(keyCode);
            }
        }

        @Override public void dispatchPointerEvent(
                int action, float x, float y, int pointerId, long eventTimeMillis) {
            Canvas canvas = activeCanvas();
            if (canvas == null) return;
            if (action == 0) {
                canvas.pointerPressed(pointerId, x, y);
            } else if (action == 1) {
                canvas.pointerReleased(pointerId, x, y);
            } else if (action == 2) {
                canvas.pointerDragged(pointerId, x, y);
            }
        }

        private Canvas activeCanvas() {
            Display display = Display.getDisplay(null);
            if (display == null) return null;
            Displayable current = display.getCurrent();
            return current instanceof Canvas ? (Canvas) current : null;
        }

        @Override public void onActivityResult(int requestCode, int resultCode, Intent data) {
            ContextHolder.notifyOnActivityResult(requestCode, resultCode, data);
        }

        @Override public void onRequestPermissionsResult(
                int requestCode, String[] permissions, int[] grantResults) {
            // The current J2ME-Loader worker bridge has no worker-local permission
            // result API. Permission requests remain routed through the host gate.
        }

        @Override public boolean supportsBackgroundUpdates() {
            return false;
        }

        @Override public void onBackgroundUpdate(long monotonicTimeMillis) {
            // Explicitly opt out until game timers/network callbacks are audited.
        }

        @Override public void stop() {
            if (stopped) return;
            stopped = true;
            MidletThread.destroyApp();
        }
    }
}
