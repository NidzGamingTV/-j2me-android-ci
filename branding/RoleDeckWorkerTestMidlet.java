package test.worker;

import javax.microedition.lcdui.Canvas;
import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Graphics;
import javax.microedition.midlet.MIDlet;
import javax.microedition.midlet.MIDletStateChangeException;
import javax.microedition.media.Manager;
import javax.microedition.media.Player;
import javax.microedition.media.PlayerListener;
import javax.microedition.m3g.Graphics3D;
import javax.microedition.rms.RecordStore;
import javax.microedition.rms.RecordStoreException;
import javax.microedition.shell.MidletSystem;

import ru.playsoftware.j2meloader.config.Config;
import ru.playsoftware.j2meloader.sessions.SessionRuntimeContext;
import ru.playsoftware.j2meloader.sessions.SessionRuntimeScope;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

/**
 * Tiny real MIDlet embedded in the Android instrumentation APK and loaded
 * from a separate converted.dex test fixture by each worker ClassLoader.
 */
public final class RoleDeckWorkerTestMidlet extends MIDlet {
    public static volatile int startCount;
    public static volatile boolean startAppCompleted;
    public static volatile int pauseCount;
    public static volatile int destroyCount;
    public static volatile String rmsMarker;
    public static volatile String rmsFailure;
    public static volatile int midiReadyCount;
    public static volatile int midiStartCallbacks;
    public static volatile String midiFailure;
    public static volatile int m3gReadyCount;
    public static volatile String m3gFailure;
    public static volatile int paintCount;
    public static volatile int showNotifyCount;
    public static volatile int hideNotifyCount;
    public static volatile int gameTickCount;
    public static volatile int keyPressCount;
    public static volatile int pointerPressCount;
    public static volatile String runtimeProfileId;
    public static volatile String runtimeFsInternal;
    public static volatile String runtimeFsExternal;
    public static volatile String workerPropertyMarker;
    public static volatile String workerPropertyReadback;
    public static volatile String workerPropertyFailure;
    private static final String WORKER_PROPERTY_KEY = "roledeck.worker.isolation.marker";
    private Player midiPlayer;
    private volatile boolean gameLoopRunning;
    private Thread gameLoop;
    private ProbeCanvas canvas;

    public RoleDeckWorkerTestMidlet() { }

    @Override
    public void startApp() throws MIDletStateChangeException {
        startCount++;
        if (gameLoop == null) {
            gameLoopRunning = true;
            gameLoop = new Thread(() -> {
                while (gameLoopRunning) {
                    gameTickCount++;
                    try {
                        Thread.sleep(20L);
                    } catch (InterruptedException ignored) {
                        if (!gameLoopRunning) break;
                    }
                }
            }, "RoleDeckTestGameLoop");
            gameLoop.setDaemon(true);
            gameLoop.start();
        }
        try {
            SessionRuntimeContext context = SessionRuntimeScope.current();
            if (context == null) throw new IllegalStateException("worker runtime scope is missing");
            runtimeProfileId = context.profileId();
            runtimeFsInternal = Config.getFsInternalDir();
            runtimeFsExternal = Config.getFsExternalDir();
            workerPropertyMarker = UUID.randomUUID().toString();
            MidletSystem.setProperty(WORKER_PROPERTY_KEY, workerPropertyMarker);
            workerPropertyReadback = MidletSystem.getProperty(WORKER_PROPERTY_KEY);
        } catch (Throwable failure) {
            workerPropertyFailure = failure.toString();
        }
        if (canvas == null) {
            canvas = new ProbeCanvas();
            canvas.setTitle("RoleDeck worker " + startCount);
        }
        try {
            rmsMarker = UUID.randomUUID().toString();
            RecordStore store = RecordStore.openRecordStore("RoleDeckWorkerStore", true);
            byte[] record = rmsMarker.getBytes(StandardCharsets.UTF_8);
            store.addRecord(record, 0, record.length);
            store.closeRecordStore();
        } catch (RecordStoreException failure) {
            rmsFailure = failure.toString();
        }
        try {
            Graphics3D.getInstance();
            java.util.Hashtable properties = Graphics3D.getProperties();
            if (properties == null || properties.isEmpty()) {
                throw new IllegalStateException("M3G properties were not initialized");
            }
            m3gReadyCount++;
        } catch (Throwable failure) {
            m3gFailure = failure.toString();
        }
        try {
            midiPlayer = Manager.createPlayer(Manager.MIDI_DEVICE_LOCATOR);
            midiPlayer.addPlayerListener(new PlayerListener() {
                @Override public void playerUpdate(
                        Player player, String event, Object eventData) {
                    if (PlayerListener.STARTED.equals(event)) midiStartCallbacks++;
                    if (PlayerListener.ERROR.equals(event)) midiFailure = String.valueOf(eventData);
                }
            });
            midiPlayer.realize();
            midiPlayer.prefetch();
            midiPlayer.start();
            midiReadyCount++;
        } catch (Exception failure) {
            midiFailure = failure.toString();
        }
        Display.getDisplay(this).setCurrent(canvas);
        startAppCompleted = true;
    }

    @Override
    public void pauseApp() { pauseCount++; }

    @Override
    public void destroyApp(boolean unconditional) throws MIDletStateChangeException {
        destroyCount++;
        gameLoopRunning = false;
        if (gameLoop != null) {
            gameLoop.interrupt();
            gameLoop = null;
        }
        if (midiPlayer != null) {
            midiPlayer.close();
            midiPlayer = null;
        }
        canvas = null;
    }

    /** Canvas probe records real worker-local draw and input delivery. */
    private static final class ProbeCanvas extends Canvas {
        @Override
        protected void paint(Graphics graphics) {
            paintCount++;
        }

        @Override
        protected void showNotify() {
            showNotifyCount++;
        }

        @Override
        protected void hideNotify() {
            hideNotifyCount++;
        }

        @Override
        protected void keyPressed(int keyCode) {
            keyPressCount++;
        }

        @Override
        protected void pointerPressed(int x, int y) {
            pointerPressCount++;
        }
    }
}
