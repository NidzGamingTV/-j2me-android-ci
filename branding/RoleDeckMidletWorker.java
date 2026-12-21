package javax.microedition.shell;

import android.content.Intent;
import android.graphics.Rect;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import java.io.File;
import java.util.LinkedHashMap;
import java.util.Map;

import javax.microedition.lcdui.Canvas;
import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Displayable;
import javax.microedition.lcdui.keyboard.VirtualKeyboard;
import javax.microedition.lcdui.overlay.OverlayView;
import javax.microedition.location.LocationProviderImpl;
import javax.microedition.util.ContextHolder;

import ru.playsoftware.j2meloader.sessions.SessionRuntimeContext;
import ru.playsoftware.j2meloader.sessions.SessionRuntimeScope;
import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;

/**
 * One live MIDlet session, owned entirely by one child Runtime ClassLoader.
 * The parent Activity sees only the root Android View through SessionWorkerBridge.
 */
public final class RoleDeckMidletWorker implements SessionWorkerBridge.Worker {
    private static volatile RoleDeckMidletWorker instance;

    private final SessionWorkerBridge.LaunchSpec spec;
    private final SessionWorkerBridge.Host host;
    private final SessionRuntimeContext runtimeContext;
    private MicroActivity activity;
    private MicroLoader loader;
    private FrameLayout root;
    private OverlayView overlay;
    private Displayable current;
    private VirtualKeyboard keyboard;
    private volatile boolean renderEnabled;
    private volatile boolean stopped;

    RoleDeckMidletWorker(
            SessionWorkerBridge.LaunchSpec spec, SessionWorkerBridge.Host host) {
        if (spec == null || host == null) throw new IllegalArgumentException("missing worker launch input");
        this.spec = spec;
        this.host = host;
        this.runtimeContext = spec.runtimeContext();
    }

    @Override public String profileId() { return spec.profileId(); }
    public SessionRuntimeContext runtimeContext() { return runtimeContext; }

    @Override
    public void initialize() throws Exception {
        String stage = "validate host context";
        try {
            if (!(host.androidContext() instanceof MicroActivity)) {
                throw new IllegalStateException("worker host must be the parent MicroActivity");
            }
            stage = "bind worker Activity context";
            activity = (MicroActivity) host.androidContext();
            if (activity == null) throw new IllegalStateException("worker Activity context is null");
            ContextHolder.setCurrentActivity(activity);

            stage = "create worker render surface";
            root = new FrameLayout(activity);
            root.setFocusable(true);
            root.setFocusableInTouchMode(true);
            root.setClipChildren(true);
            overlay = new OverlayView(activity, null);
            overlay.setVisibility(true);

            stage = "validate converted game directory";
            File gameDirectory = new File(spec.gameDexPath()).getParentFile();
            if (gameDirectory == null || !gameDirectory.isDirectory()) {
                throw new IllegalStateException("profile converted-game directory is missing");
            }

            stage = "construct MicroLoader";
            loader = new MicroLoader(activity, gameDirectory.getAbsolutePath());

            stage = "load profile configuration";
            if (!loader.init()) {
                throw new IllegalStateException("could not initialize the selected game's configuration");
            }

            stage = "apply profile configuration";
            loader.applyConfiguration();

            stage = "attach virtual keyboard and overlay";
            keyboard = ContextHolder.getVk();
            if (keyboard != null) {
                keyboard.setView(overlay);
                overlay.addLayer(keyboard);
            }
            SessionWorkerLifecycle.setOverlayView(overlay);
            instance = this;

            stage = "read converted MIDlet descriptor";
            LinkedHashMap<String, String> midlets = loader.loadMIDletList();
            if (midlets.isEmpty()) {
                throw new IllegalStateException("the selected game contains no MIDlet entry");
            }

            stage = "select MIDlet entry point";
            String mainClass = chooseMainClass(midlets, spec.mainClassName());

            stage = "create MIDlet thread";
            MidletThread.create(loader, mainClass);
            MidletThread.resumeApp();

            // The child MIDlet thread posts INIT asynchronously. The host's onResume
            // will deliver the first START signal after this worker has registered.
            stage = "publish MIDlet title";
            SessionWorkerLifecycle.updateTitle(midlets.get(mainClass));
        } catch (Exception failure) {
            throw new IllegalStateException(
                "worker initialization stage '" + stage + "' failed: " + failure,
                failure);
        }
    }

    private static String chooseMainClass(Map<String, String> entries, String requested) {
        if (requested == null || requested.isEmpty() || "__auto__".equals(requested)) {
            return entries.keySet().iterator().next();
        }
        if (!entries.containsKey(requested)) {
            throw new IllegalArgumentException("saved MIDlet class is no longer present in the converted game");
        }
        return requested;
    }

    /** Called by the child-loaded Display when the MIDP current Displayable changes. */
    public static void onDisplayChanged(Displayable displayable) {
        RoleDeckMidletWorker worker = instance;
        if (worker == null || worker.stopped || worker.root == null) return;
        SessionRuntimeContext context = SessionRuntimeScope.current();
        MicroActivity hostActivity = worker.activity;
        if (hostActivity == null) return;
        hostActivity.runOnUiThread(SessionRuntimeScope.wrapIfBound(context, () -> {
            if (worker.stopped || worker.root == null) return;
            worker.current = displayable;
            worker.root.removeAllViews();
            if (displayable != null) {
                View gameView = displayable.getDisplayableView();
                detachFromParent(gameView);
                worker.root.addView(gameView, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.MATCH_PARENT));
            }
            detachFromParent(worker.overlay);
            worker.root.addView(worker.overlay, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
            worker.overlay.bringToFront();
            worker.root.requestLayout();
            worker.root.invalidate();
            SessionWorkerLifecycle.publishRenderSurface(worker.root);
            if (worker.renderEnabled && displayable instanceof Canvas) {
                ((Canvas) displayable).setRenderingEnabled(true);
            }
        }));
    }

    private static void detachFromParent(View view) {
        if (view != null && view.getParent() instanceof ViewGroup) {
            ((ViewGroup) view.getParent()).removeView(view);
        }
    }

    @Override public View renderSurface() { return root; }

    @Override
    public void setRenderEnabled(boolean enabled) {
        renderEnabled = enabled;
        Display display = Display.getDisplay(null);
        Displayable active = display == null ? null : display.getCurrent();
        if (active instanceof Canvas) ((Canvas) active).setRenderingEnabled(enabled);
    }

    @Override
    public void onHostVisibilityChanged(boolean visible) {
        SessionWorkerLifecycle.onHostVisibilityChanged(visible);
        if (visible && !stopped) MidletThread.resumeApp();
    }

    @Override
    public void dispatchKeyEvent(int action, int keyCode, int repeatCount, int metaState) {
        FrameLayout surface = root;
        if (surface == null || stopped) return;
        long now = android.os.SystemClock.uptimeMillis();
        surface.dispatchKeyEvent(new KeyEvent(now, now, action, keyCode, repeatCount, metaState));
    }

    @Override
    public void dispatchPointerEvent(
            int action, float x, float y, int pointerId, long eventTimeMillis) {
        FrameLayout surface = root;
        if (surface == null || stopped) return;
        MotionEvent event = MotionEvent.obtain(
            eventTimeMillis, eventTimeMillis, action, x, y, 1.0f, 1.0f, 0,
            1.0f, 1.0f, 0, 0);
        try { surface.dispatchTouchEvent(event); }
        finally { event.recycle(); }
    }

    @Override
    public void onActivityResult(int requestCode, int resultCode, Intent data) {
        ContextHolder.notifyOnActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onRequestPermissionsResult(
            int requestCode, String[] permissions, int[] grantResults) {
        if (requestCode == 1) {
            synchronized (LocationProviderImpl.permissionLock) {
                LocationProviderImpl.permissionResult =
                    grantResults != null && grantResults.length > 0
                    && grantResults[0] == android.content.pm.PackageManager.PERMISSION_GRANTED;
                LocationProviderImpl.permissionLock.notifyAll();
            }
        }
    }

    @Override public boolean supportsBackgroundUpdates() { return false; }
    @Override public void onBackgroundUpdate(long monotonicTimeMillis) { }

    @Override
    public void stop() {
        if (stopped) return;
        stopped = true;
        setRenderEnabled(false);
        MidletThread.destroyApp();
    }

    /** Called only by this child ClassLoader's lifecycle helper after host detachment. */
    static void releaseWorkerReferences() {
        RoleDeckMidletWorker worker = instance;
        instance = null;
        if (worker == null) return;
        worker.stopped = true;
        try {
            Display.shutdownWorkerRuntime();
        } catch (RuntimeException ignored) {
            // A partially initialized display must not retain the worker ClassLoader.
        }
        try {
            if (worker.keyboard != null) worker.keyboard.release();
        } catch (RuntimeException ignored) {
            // Keyboard cleanup is isolated from other profile workers.
        }
        try {
            ContextHolder.setVk(null);
        } catch (RuntimeException ignored) {
            // The worker context holder may already be clearing during failure.
        }
        worker.current = null;
        worker.root = null;
        worker.overlay = null;
        worker.loader = null;
        worker.keyboard = null;
        worker.activity = null;
    }
}
