package ru.playsoftware.j2meloader.sessions;

import android.app.Instrumentation;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.view.View;
import android.view.ViewGroup;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.os.SystemClock;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

import javax.microedition.shell.MicroActivity;

import ru.playsoftware.j2meloader.config.Config;
import ru.playsoftware.j2meloader.config.ProfileModel;
import ru.playsoftware.j2meloader.config.ProfilesManager;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNotSame;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

/**
 * End-to-end Android ART integration gate. It creates two converted-game
 * fixtures backed by this instrumentation APK, starts a real MIDlet in each
 * child runtime, switches focus repeatedly, then stops only one worker.
 */
@RunWith(AndroidJUnit4.class)
public final class RoleDeckTwoWorkerInstrumentationTest {
    private static final String FACTORY_CLASS =
        "javax.microedition.shell.RoleDeckMidletWorkerFactory";
    private static final String MIDLET_CLASS_A = "test.worker.RoleDeckWorkerTestMidlet";
    private static final String MIDLET_CLASS_B = "test.worker.RoleDeckWorkerTestMidletB";
    private static final String CONFIG_FILE = "config.json";
    private static final String DESCRIPTOR_FILE = "converted.dex.conf";

    @Test
    public void hostSessionIntentLaunchesAndDisplaysCanvas() throws Exception {
        Instrumentation instrumentation = InstrumentationRegistry.getInstrumentation();
        Context target = instrumentation.getTargetContext();
        Context testContext = instrumentation.getContext();
        RoleDeckHostActivity host = null;
        File root = new File(Config.getEmulatorDir());
        File game = null;
        SessionWorkerProfilePaths paths = null;
        String profileId = "host-" + UUID.randomUUID().toString().substring(0, 8);
        SharedPreferences sessionPreferences = target.getSharedPreferences(
            "roledeck_cleanroom_tabs_v1", Context.MODE_PRIVATE);
        String previousSessions = sessionPreferences.getString("tabs", "[]");
        String previousSelection = sessionPreferences.getString("selected", "");
        try {
            File convertedRoot = new File(root, "converted");
            if (!convertedRoot.isDirectory() && !convertedRoot.mkdirs()) {
                throw new IllegalStateException("could not create converted-game test directory");
            }
            game = createGameFixture(root,
                "roledeck-host-" + UUID.randomUUID().toString().substring(0, 8),
                testContext, MIDLET_CLASS_A);
            paths = resolve(profileId, root, game, false);

            Intent launchIntent = RoleDeckHostActivity.createSessionIntent(
                target, profileId, "RoleDeck Host Launch Fixture", game.getAbsolutePath());
            launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            host = (RoleDeckHostActivity) instrumentation.startActivitySync(launchIntent);
            assertNotNull("RoleDeck host Activity did not open", host);

            SessionWorkerHostController controller = host.controllerForIntegrationTests();
            assertNotNull(controller);
            assertTrue("host launch did not register the requested worker; status: "
                    + readHostStatus(host),
                awaitWorkerRegistered(controller, profileId));

            Class<?> midlet = awaitWorkerMidletClass(controller, profileId, MIDLET_CLASS_A);
            assertTrue("host launch did not complete MIDlet startApp; status: "
                    + readHostStatus(host),
                awaitWorkerInitialization(midlet));
            assertEquals("host launch must start the MIDlet exactly once",
                1, readStartCount(midlet));
            assertTrue("MIDlet Canvas never painted after host launch; status: "
                    + readHostStatus(host),
                awaitIntField(midlet, "paintCount", 1));

            View surface = awaitHostSurface(host, controller, profileId);
            assertSame("host display must present the worker's actual Displayable View",
                controller.activeRenderSurface(), surface);
            assertSame("worker View must belong to the host display container",
                host.binding.displayableContainer, surface.getParent());
            assertEquals("one active game surface must be displayed",
                1, host.binding.displayableContainer.getChildCount());
            assertSame("the visible game area must contain the worker surface",
                surface, host.binding.displayableContainer.getChildAt(0));
            assertEquals("a normal launch must not pause the new MIDlet",
                0, readPauseCount(midlet));
        } finally {
            sessionPreferences.edit()
                .putString("tabs", previousSessions)
                .putString("selected", previousSelection)
                .commit();
            if (host != null) {
                RoleDeckHostActivity finalHost = host;
                instrumentation.runOnMainSync(() -> {
                    try {
                        SessionWorkerHostController controller =
                            finalHost.controllerForIntegrationTests();
                        if (controller != null) controller.stopAll();
                    } catch (RuntimeException ignored) {
                        // Cleanup is best-effort after preserving the launch assertions.
                    }
                    finalHost.finish();
                });
            }
            if (paths != null) {
                deleteRecursively(new File(paths.runtimeContext().appConfigDir()));
                deleteRecursively(paths.midletDataDirectory());
                deleteRecursively(new File(root, "fs/c/roles/" + profileId));
                deleteRecursively(new File(root, "fs/e/roles/" + profileId));
            }
            if (game != null) {
                Thread.sleep(250L);
                deleteRecursively(game);
            }
        }
    }

    @Test
    public void twoRealMidletsShareOneHostProcessAndStopIndependently() throws Exception {
        Instrumentation instrumentation = InstrumentationRegistry.getInstrumentation();
        Context target = InstrumentationRegistry.getInstrumentation().getTargetContext();
        Context testContext = instrumentation.getContext();

        RoleDeckHostActivity host = null;
        File root = null;
        SharedPreferences sessionPreferences = target.getSharedPreferences(
            "roledeck_cleanroom_tabs_v1", Context.MODE_PRIVATE);
        String previousSessions = sessionPreferences.getString("tabs", "[]");
        String previousSelection = sessionPreferences.getString("selected", "");
        try {
            Intent hostIntent = RoleDeckHostActivity.createHostIntent(target);
            hostIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            host = (RoleDeckHostActivity) instrumentation.startActivitySync(hostIntent);
            assertNotNull(host);

            SessionWorkerHostController controller = host.controllerForIntegrationTests();
            assertNotNull(controller);
            int hostPid = host.hostProcessIdForIntegrationTests();
            assertEquals(target.getPackageName(), target.getApplicationInfo().processName);

            root = new File(target.getCacheDir(), "roledeck-two-worker-" + UUID.randomUUID());
            createRoot(root);
            File gameA = createGameFixture(root, "game-a", testContext, MIDLET_CLASS_A);
            File gameB = createGameFixture(root, "game-b", testContext, MIDLET_CLASS_B);

            // Session A uses the safe foreground-only default. Session B opts
            // into background play so the test verifies both lifecycle modes.
            SessionWorkerProfilePaths pathsA = resolve("session-a", root, gameA, false);
            SessionWorkerProfilePaths pathsB = resolve("session-b", root, gameB, true);
            File nativeA = SessionNativeLibraryStore.prepare(
                host, host.getCodeCacheDir(), "session-a", "test-worker-a");
            File nativeB = SessionNativeLibraryStore.prepare(
                host, host.getCodeCacheDir(), "session-b", "test-worker-b");
            assertNotEquals(nativeA.getCanonicalPath(), nativeB.getCanonicalPath());
            SessionWorkerClassLoader loaderA = createLoader(host, pathsA, nativeA);
            SessionWorkerClassLoader loaderB = createLoader(host, pathsB, nativeB);
            SessionWorkerBridge.LaunchSpec specA = launchSpec(host, pathsA, nativeA, MIDLET_CLASS_A);
            SessionWorkerBridge.LaunchSpec specB = launchSpec(host, pathsB, nativeB, MIDLET_CLASS_B);

            instrumentation.runOnMainSync(() -> {
                try {
                    controller.createAndRegisterWorker(loaderA, specA);
                    controller.select("session-a");
                    controller.createAndRegisterWorker(loaderB, specB);
                    controller.select("session-b");
                } catch (Exception failure) {
                    throw new RuntimeException(failure);
                }
            });

            assertTrue("first real MIDlet did not start", awaitMidletStart(controller, "session-a"));
            assertTrue("second real MIDlet did not start", awaitMidletStart(controller, "session-b"));

            ClassLoader workerLoaderA = controller.workerClassLoader("session-a");
            ClassLoader workerLoaderB = controller.workerClassLoader("session-b");
            assertNotNull(workerLoaderA);
            assertNotNull(workerLoaderB);
            assertNotSame("workers must use different ClassLoader instances",
                workerLoaderA, workerLoaderB);

            // Canvas and its private SoftBar helper must resolve through one
            // worker loader. The old nested AppClassLoader could define a
            // second same-named OverlayView and trigger ART VerifyError.
            Class<?> canvasA = Class.forName(
                "javax.microedition.lcdui.Canvas", false, workerLoaderA);
            Class<?> softBarA = Class.forName(
                "javax.microedition.lcdui.Canvas$SoftBar", false, workerLoaderA);
            Class<?> overlayA = Class.forName(
                "javax.microedition.lcdui.overlay.OverlayView", false, workerLoaderA);
            Class<?> canvasB = Class.forName(
                "javax.microedition.lcdui.Canvas", false, workerLoaderB);
            Class<?> softBarB = Class.forName(
                "javax.microedition.lcdui.Canvas$SoftBar", false, workerLoaderB);
            Class<?> overlayB = Class.forName(
                "javax.microedition.lcdui.overlay.OverlayView", false, workerLoaderB);
            assertSame(workerLoaderA, canvasA.getClassLoader());
            assertSame(workerLoaderA, softBarA.getClassLoader());
            assertSame(workerLoaderA, overlayA.getClassLoader());
            assertSame(workerLoaderB, canvasB.getClassLoader());
            assertSame(workerLoaderB, softBarB.getClassLoader());
            assertSame(workerLoaderB, overlayB.getClassLoader());
            assertNotSame(canvasA, canvasB);
            assertNotSame(softBarA, softBarB);
            assertNotSame(overlayA, overlayB);

            Class<?> midletA = loadedMidletClass(workerLoaderA, MIDLET_CLASS_A);
            Class<?> midletB = loadedMidletClass(workerLoaderB, MIDLET_CLASS_B);
            assertTrue("Session A did not finish startApp initialization",
                awaitWorkerInitialization(midletA));
            assertTrue("Session B did not finish startApp initialization",
                awaitWorkerInitialization(midletB));
            ClassLoader gameLoaderA = midletA.getClassLoader();
            ClassLoader gameLoaderB = midletB.getClassLoader();
            assertSame("Session A AppClassLoader must be a child of its worker runtime",
                workerLoaderA, gameLoaderA.getParent());
            assertSame("Session B AppClassLoader must be a child of its worker runtime",
                workerLoaderB, gameLoaderB.getParent());

            // Verify the *actual nested game loaders*, not only direct worker
            // lookups. This is the class boundary used by a real MIDlet's Canvas.
            Class<?> nestedCanvasA = Class.forName(
                "javax.microedition.lcdui.Canvas", false, gameLoaderA);
            Class<?> nestedSoftBarA = Class.forName(
                "javax.microedition.lcdui.Canvas$SoftBar", false, gameLoaderA);
            Class<?> nestedOverlayA = Class.forName(
                "javax.microedition.lcdui.overlay.OverlayView", false, gameLoaderA);
            Class<?> nestedCanvasB = Class.forName(
                "javax.microedition.lcdui.Canvas", false, gameLoaderB);
            Class<?> nestedSoftBarB = Class.forName(
                "javax.microedition.lcdui.Canvas$SoftBar", false, gameLoaderB);
            Class<?> nestedOverlayB = Class.forName(
                "javax.microedition.lcdui.overlay.OverlayView", false, gameLoaderB);
            assertSame(workerLoaderA, nestedCanvasA.getClassLoader());
            assertSame(workerLoaderA, nestedSoftBarA.getClassLoader());
            assertSame(workerLoaderA, nestedOverlayA.getClassLoader());
            assertSame(workerLoaderB, nestedCanvasB.getClassLoader());
            assertSame(workerLoaderB, nestedSoftBarB.getClassLoader());
            assertSame(workerLoaderB, nestedOverlayB.getClassLoader());
            assertEquals(MIDLET_CLASS_A, midletA.getName());
            assertEquals(MIDLET_CLASS_B, midletB.getName());
            assertNotSame("different workers must use distinct MIDlet AppClassLoader instances",
                midletA.getClassLoader(), midletB.getClassLoader());
            assertNotSame("different MIDlet entry classes must have distinct ART Class identities",
                midletA, midletB);
            Class<?> configA = Class.forName(
                "ru.playsoftware.j2meloader.config.Config", false, midletA.getClassLoader());
            Class<?> configB = Class.forName(
                "ru.playsoftware.j2meloader.config.Config", false, midletB.getClassLoader());
            assertNotSame("MIDlet A and B must resolve different Config class identities",
                configA, configB);
            assertSame(workerLoaderA, configA.getClassLoader());
            assertSame(workerLoaderB, configB.getClassLoader());
            Class<?> hostConfig = Class.forName(
                "ru.playsoftware.j2meloader.config.Config", false, host.getClassLoader());
            assertNotSame("host Config must remain separate from worker Config", hostConfig, configA);
            assertEquals("Session A runtime scope must be bound before startApp",
                "session-a", readStringField(midletA, "runtimeProfileId"));
            assertEquals("Session B runtime scope must be bound before startApp",
                "session-b", readStringField(midletB, "runtimeProfileId"));
            assertNotEquals("worker internal file-system roots must differ",
                readStringField(midletA, "runtimeFsInternal"),
                readStringField(midletB, "runtimeFsInternal"));
            assertNotEquals("worker external file-system roots must differ",
                readStringField(midletA, "runtimeFsExternal"),
                readStringField(midletB, "runtimeFsExternal"));
            assertEquals(null, readStringField(midletA, "workerPropertyFailure"));
            assertEquals(null, readStringField(midletB, "workerPropertyFailure"));
            String propertyA = readStringField(midletA, "workerPropertyMarker");
            String propertyB = readStringField(midletB, "workerPropertyMarker");
            assertNotNull(propertyA);
            assertNotNull(propertyB);
            assertNotEquals("worker property overlays must be classloader-local", propertyA, propertyB);
            assertEquals(propertyA, readStringField(midletA, "workerPropertyReadback"));
            assertEquals(propertyB, readStringField(midletB, "workerPropertyReadback"));
            assertEquals("worker property must not leak into process-global Java properties",
                null, System.getProperty("roledeck.worker.isolation.marker"));
            assertEquals(1, readStartCount(midletA));
            assertEquals(1, readStartCount(midletB));
            assertEquals("Session A MIDI setup failed: " + readStringField(midletA, "midiFailure"),
                1, readIntField(midletA, "midiReadyCount"));
            assertEquals("Session B MIDI setup failed: " + readStringField(midletB, "midiFailure"),
                1, readIntField(midletB, "midiReadyCount"));
            assertEquals(1, readIntField(midletA, "m3gReadyCount"));
            assertEquals(1, readIntField(midletB, "m3gReadyCount"));
            assertEquals(null, readStringField(midletA, "m3gFailure"));
            assertEquals(null, readStringField(midletB, "m3gFailure"));
            assertTrue("first worker MIDI STARTED callback not delivered", awaitIntField(midletA, "midiStartCallbacks", 1));
            assertTrue("second worker MIDI STARTED callback not delivered", awaitIntField(midletB, "midiStartCallbacks", 1));
            assertEquals(null, readStringField(midletA, "midiFailure"));
            assertEquals(null, readStringField(midletB, "midiFailure"));
            assertEquals(2, controller.workerCount());
            assertRmsIsolated(workerLoaderA, midletA);
            assertRmsIsolated(workerLoaderB, midletB);
            assertTrue("active MIDlet should publish an Android render surface",
                awaitRenderSurface(controller));

            // The selected worker alone must paint and receive input. The test
            // MIDlet exposes a real Canvas so the assertion covers the worker
            // runtime, EventQueue and the parent-safe input router together.
            assertTrue("initial active worker did not paint",
                awaitIntField(midletB, "paintCount", 1));
            Thread.sleep(300L);
            int sessionBPaintsBeforeSwitch = readIntField(midletB, "paintCount");
            instrumentation.runOnMainSync(() -> {
                controller.select("session-a");
                assertTrue("focused worker did not accept key input",
                    controller.dispatchKeyEvent(KeyEvent.ACTION_DOWN,
                        KeyEvent.KEYCODE_DPAD_UP, 0, 0));
                assertTrue("focused worker did not accept pointer input",
                    controller.dispatchPointerEvent(MotionEvent.ACTION_DOWN,
                        18f, 24f, 0, SystemClock.uptimeMillis()));
            });
            assertTrue("Session A did not receive routed key input",
                awaitIntField(midletA, "keyPressCount", 1));
            assertTrue("Session A did not receive routed pointer input",
                awaitIntField(midletA, "pointerPressCount", 1));
            assertTrue("selected Session A did not repaint",
                awaitIntField(midletA, "paintCount", 1));
            Thread.sleep(300L);
            assertEquals("inactive Session B must not render over Session A",
                sessionBPaintsBeforeSwitch, readIntField(midletB, "paintCount"));

            int sessionAPaints = readIntField(midletA, "paintCount");
            int sessionBPaints = readIntField(midletB, "paintCount");
            instrumentation.runOnMainSync(() -> {
                controller.select("session-b");
                assertTrue("Session B key routing was not accepted",
                    controller.dispatchKeyEvent(KeyEvent.ACTION_DOWN,
                        KeyEvent.KEYCODE_DPAD_DOWN, 0, 0));
                assertTrue("Session B pointer routing was not accepted",
                    controller.dispatchPointerEvent(MotionEvent.ACTION_DOWN,
                        32f, 41f, 0, SystemClock.uptimeMillis()));
            });
            assertTrue("Session B did not receive routed key input",
                awaitIntField(midletB, "keyPressCount", 1));
            assertTrue("Session B did not receive routed pointer input",
                awaitIntField(midletB, "pointerPressCount", 1));
            assertTrue("selected Session B did not repaint",
                awaitIntField(midletB, "paintCount", sessionBPaints + 1));
            Thread.sleep(300L);
            assertEquals("inactive Session A must not render over Session B",
                sessionAPaints, readIntField(midletA, "paintCount"));

            // Exercise the actual in-host horizontal rail, not only its controller.
            JSONArray savedSessions = new JSONArray();
            savedSessions.put(sessionRecord("session-a", "Session A", gameA, false));
            savedSessions.put(sessionRecord("session-b", "Session B", gameB, true));
            sessionPreferences.edit()
                .putString("tabs", savedSessions.toString())
                .putString("selected", "session-a")
                .commit();
            RoleDeckHostActivity railHost = host;
            instrumentation.runOnMainSync(() -> refreshHostSessionTabs(railHost));
            instrumentation.runOnMainSync(() -> {
                View tabB = findHostSessionTab(railHost, "Switch to Session B");
                assertNotNull("Session B must be visible in the host tab rail", tabB);
                assertTrue("Session B tab click was not handled", tabB.performClick());
            });
            assertEquals("session-b", controller.activeProfileId());
            assertEquals(2, controller.workerCount());
            assertEquals(hostPid, host.hostProcessIdForIntegrationTests());
            instrumentation.runOnMainSync(() -> {
                View tabA = findHostSessionTab(railHost, "Switch to Session A");
                assertNotNull("Session A must remain in the host tab rail", tabA);
                assertTrue("Session A tab click was not handled", tabA.performClick());
            });
            assertEquals("session-a", controller.activeProfileId());
            assertEquals(2, controller.workerCount());
            assertEquals(hostPid, host.hostProcessIdForIntegrationTests());

            int startsBeforeTransientFocusLoss = readStartCount(midletA);
            int pausesBeforeTransientFocusLoss = readPauseCount(midletA);
            int ticksBeforeTransientFocusLoss = readIntField(midletA, "gameTickCount");
            instrumentation.runOnMainSync(controller::onHostFocusLost);
            Thread.sleep(250L);
            assertEquals("transient Activity focus loss must not call pauseApp",
                pausesBeforeTransientFocusLoss, readPauseCount(midletA));
            assertEquals("transient Activity focus loss must not call startApp again",
                startsBeforeTransientFocusLoss, readStartCount(midletA));
            assertTrue("game logic must continue behind a transient system overlay",
                readIntField(midletA, "gameTickCount") > ticksBeforeTransientFocusLoss);
            instrumentation.runOnMainSync(controller::onHostResumed);
            assertEquals("restoring transient focus must not relaunch the MIDlet",
                startsBeforeTransientFocusLoss, readStartCount(midletA));

            instrumentation.runOnMainSync(controller::onHostPaused);
            Thread.sleep(250L);
            assertEquals("true host backgrounding pauses the foreground-only Session",
                pausesBeforeTransientFocusLoss + 1, readPauseCount(midletA));
            assertEquals("opt-in background Session continues when host is hidden",
                0, readPauseCount(midletB));
            instrumentation.runOnMainSync(controller::onHostResumed);
            assertTrue("Session A must complete startApp after a true host return",
                awaitIntField(midletA, "startCount", startsBeforeTransientFocusLoss + 1));
            assertEquals("background-opt-in Session B must not be restarted",
                1, readStartCount(midletB));

            int sessionAStartsBeforeTabCycles = readIntField(midletA, "startCount");
            int sessionAHideBeforeTabCycles = readIntField(midletA, "hideNotifyCount");
            int sessionAShowBeforeTabCycles = readIntField(midletA, "showNotifyCount");
            int sessionATicksBeforeTabCycles = readIntField(midletA, "gameTickCount");
            int sessionAPausesBeforeTabCycles = readPauseCount(midletA);
            int sessionADestroysBeforeTabCycles = readDestroyCount(midletA);

            final ViewGroup activeContainer = host.binding.displayableContainer;
            View previousSurface = awaitHostSurface(host, controller, "session-a");
            String previousSurfaceProfile = "session-a";

            for (int i = 0; i < 100; i++) {
                final String selected = (i & 1) == 0 ? "session-a" : "session-b";
                instrumentation.runOnMainSync(() -> controller.select(selected));
                assertEquals(selected, controller.activeProfileId());
                assertEquals(2, controller.workerCount());

                View activeSurface = awaitHostSurface(host, controller, selected);
                assertSame("active surface must be the selected worker's Displayable",
                    findWorkerSurface(controller, selected), activeSurface);
                assertSame("only the selected surface belongs to the host container",
                    activeContainer, activeSurface.getParent());
                assertEquals("host must display exactly one game surface",
                    1, activeContainer.getChildCount());
                assertSame("the selected game's surface must be the only visible child",
                    activeSurface, activeContainer.getChildAt(0));
                if (!selected.equals(previousSurfaceProfile)) {
                    assertNotSame("switching profiles must replace the displayed surface",
                        previousSurface, activeSurface);
                }
                previousSurface = activeSurface;
                previousSurfaceProfile = selected;

                assertEquals("tab switching must not add a pause to Session A",
                    1, readPauseCount(midletA));
                assertEquals("tab switching must not pause background-enabled Session B",
                    0, readPauseCount(midletB));
            }
            Thread.sleep(350L);
            assertEquals("tab switching must not call startApp again",
                sessionAStartsBeforeTabCycles, readIntField(midletA, "startCount"));
            assertEquals("tab switching must not deliver hideNotify to inactive MIDlet",
                sessionAHideBeforeTabCycles, readIntField(midletA, "hideNotifyCount"));
            assertEquals("returning to a tab must not deliver showNotify to MIDlet",
                sessionAShowBeforeTabCycles, readIntField(midletA, "showNotifyCount"));
            assertTrue("inactive game logic must continue advancing its own state",
                readIntField(midletA, "gameTickCount") > sessionATicksBeforeTabCycles);
            assertEquals("tab switching must not pause MIDlet logic",
                sessionAPausesBeforeTabCycles, readPauseCount(midletA));
            assertEquals("tab switching must not destroy MIDlet",
                sessionADestroysBeforeTabCycles, readDestroyCount(midletA));

            instrumentation.runOnMainSync(() -> {
                controller.select("session-b");
                controller.stop("session-a");
            });

            assertTrue("second MIDlet should remain active after stopping the first",
                awaitMidletStart(controller, "session-b"));
            assertEquals(1, controller.workerCount());
            assertTrue(controller.containsWorker("session-b"));
            assertNotNull(controller.workerClassLoader("session-b"));
            assertEquals("session-b", controller.activeProfileId());
            assertEquals(1, readStartCount(loadedMidletClass(
                controller.workerClassLoader("session-b"), MIDLET_CLASS_B)));
            assertEquals("host process must not change while sessions are switching",
                hostPid, host.hostProcessIdForIntegrationTests());
            assertTrue("stopped worker did not complete destroyApp", awaitDestroyCount(midletA));
            assertEquals("the second worker must not be destroyed", 0, readDestroyCount(
                loadedMidletClass(controller.workerClassLoader("session-b"), MIDLET_CLASS_B)));
            assertRmsIsolated(controller.workerClassLoader("session-b"),
                loadedMidletClass(controller.workerClassLoader("session-b"), MIDLET_CLASS_B));
        } finally {
            sessionPreferences.edit()
                .putString("tabs", previousSessions)
                .putString("selected", previousSelection)
                .commit();
            if (host != null) {
                RoleDeckHostActivity finalHost = host;
                instrumentation.runOnMainSync(() -> {
                    try {
                        SessionWorkerHostController controller =
                            finalHost.controllerForIntegrationTests();
                        if (controller != null) controller.stopAll();
                    } catch (RuntimeException ignored) {
                        // Cleanup is best-effort after preserving assertions above.
                    }
                    finalHost.finish();
                });
            }
            if (root != null) {
                Thread.sleep(250L);
                deleteRecursively(root);
            }
        }
    }


    private static JSONObject sessionRecord(
            String id, String name, File game, boolean backgroundAllowed) throws Exception {
        JSONObject item = new JSONObject();
        item.put("id", id);
        item.put("name", name);
        item.put("gamePath", game.getAbsolutePath());
        item.put("gameTitle", name);
        item.put("networkMode", "DIRECT");
        item.put("proxyHost", "");
        item.put("proxyPort", 0);
        item.put("maxFps", 0);
        item.put("backgroundAllowed", backgroundAllowed);
        return item;
    }

    private static void refreshHostSessionTabs(RoleDeckHostActivity host) {
        try {
            Method refresh = RoleDeckHostActivity.class.getDeclaredMethod(
                "refreshSessionTabRail");
            refresh.setAccessible(true);
            refresh.invoke(host);
        } catch (Exception failure) {
            throw new AssertionError("Unable to refresh host Session tabs", failure);
        }
    }

    private static View findHostSessionTab(RoleDeckHostActivity host, String description) {
        try {
            Field rowField = RoleDeckHostActivity.class.getDeclaredField("sessionTabRow");
            rowField.setAccessible(true);
            LinearLayout row = (LinearLayout) rowField.get(host);
            if (row == null) return null;
            for (int i = 0; i < row.getChildCount(); i++) {
                View child = row.getChildAt(i);
                if (description.contentEquals(child.getContentDescription())) return child;
            }
            return null;
        } catch (Exception failure) {
            throw new AssertionError("Unable to inspect host Session rail", failure);
        }
    }

    private static void createRoot(File root) throws Exception {
        assertTrue(root.mkdirs());
        for (String child : new String[]{"converted", "configs", "data", "templates"}) {
            assertTrue(new File(root, child).mkdirs());
        }
    }

    private static File createGameFixture(
            File root, String name, Context testContext, String mainClassName)
            throws Exception {
        File game = new File(new File(root, "converted"), name);
        assertTrue(game.mkdirs());

        File testApk = new File(testContext.getApplicationInfo().sourceDir);
        File convertedDex = new File(game, "converted.dex");
        Files.copy(testApk.toPath(), convertedDex.toPath(), StandardCopyOption.REPLACE_EXISTING);

        String descriptor =
            "Manifest-Version: 1.0\n"
            + "MIDlet-Name: RoleDeck Worker Test\n"
            + "MIDlet-Vendor: RoleDeck CI\n"
            + "MIDlet-Version: 1.0\n"
            + "MIDlet-1: " + name + ",," + mainClassName + "\n";
        File descriptorFile = new File(game, DESCRIPTOR_FILE);
        try (FileOutputStream output = new FileOutputStream(descriptorFile)) {
            output.write(descriptor.getBytes(StandardCharsets.UTF_8));
        }
        return game;
    }

    private static SessionWorkerProfilePaths resolve(
            String id, File root, File game, boolean backgroundAllowed) throws Exception {
        SessionWorkerProfilePaths paths = SessionWorkerProfilePaths.resolve(
            id, root, game, "DIRECT", "", 0, 0, backgroundAllowed);
        File configDir = new File(paths.runtimeContext().appConfigDir());
        assertTrue(configDir.mkdirs());

        ProfileModel defaults = new ProfileModel(configDir);
        assertTrue("test game config could not be saved",
            ProfilesManager.saveConfig(defaults));
        assertTrue(new File(configDir, CONFIG_FILE).isFile());
        return paths;
    }

    private static SessionWorkerClassLoader createLoader(
            RoleDeckHostActivity host, SessionWorkerProfilePaths paths,
            File nativeDirectory) throws Exception {
        File optimized = paths.optimizedDirectory(host.getCodeCacheDir());
        return SessionWorkerClassLoader.forProfile(
            host, paths.gameDexFile(), optimized, nativeDirectory,
            host.getClassLoader(), paths.profileId());
    }

    private static SessionWorkerBridge.LaunchSpec launchSpec(
            RoleDeckHostActivity host, SessionWorkerProfilePaths paths,
            File workerNativeDirectory, String mainClassName) throws Exception {
        File optimized = paths.optimizedDirectory(host.getCodeCacheDir());
        return paths.launchSpec(
            FACTORY_CLASS,
            mainClassName,
            optimized,
            workerNativeDirectory.getAbsolutePath());
    }

    private static boolean awaitMidletStart(
            SessionWorkerHostController controller, String profileId) throws Exception {
        long deadline = SystemClock.uptimeMillis() + 20_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            ClassLoader loader = controller.workerClassLoader(profileId);
            if (loader != null) {
                try {
                    String mainClassName = "session-a".equals(profileId)
                        ? MIDLET_CLASS_A : MIDLET_CLASS_B;
                    if (readStartCount(loadedMidletClass(loader, mainClassName)) > 0) return true;
                } catch (ClassNotFoundException | IllegalStateException ignored) {
                    // AppClassLoader is created by the MIDlet bootstrap thread.
                }
            }
            Thread.sleep(50L);
        }
        return false;
    }

    private static boolean awaitWorkerInitialization(Class<?> midletClass)
            throws Exception {
        long deadline = SystemClock.uptimeMillis() + 15_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            String profile = readStringField(midletClass, "runtimeProfileId");
            String marker = readStringField(midletClass, "workerPropertyMarker");
            String readback = readStringField(midletClass, "workerPropertyReadback");
            if (profile != null && marker != null && readback != null
                    && readBooleanField(midletClass, "startAppCompleted")) {
                return true;
            }
            Thread.sleep(25L);
        }
        return false;
    }


    private static Class<?> loadedMidletClass(ClassLoader workerLoader, String mainClassName) throws Exception {
        Class<?> appLoaderType = Class.forName(
            "javax.microedition.shell.AppClassLoader", true, workerLoader);
        Method getInstance = appLoaderType.getMethod("getInstance");
        long deadline = SystemClock.uptimeMillis() + 5_000L;
        Object nested = null;
        while (nested == null && SystemClock.uptimeMillis() < deadline) {
            nested = getInstance.invoke(null);
            if (nested == null) Thread.sleep(20L);
        }
        if (!(nested instanceof ClassLoader)) {
            throw new IllegalStateException("nested AppClassLoader is not ready");
        }
        return Class.forName(mainClassName, false, (ClassLoader) nested);
    }


    private static boolean awaitWorkerRegistered(
            SessionWorkerHostController controller, String profileId) throws Exception {
        long deadline = SystemClock.uptimeMillis() + 20_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            if (controller.containsWorker(profileId)
                    && controller.workerClassLoader(profileId) != null) return true;
            Thread.sleep(25L);
        }
        return false;
    }

    private static Class<?> awaitWorkerMidletClass(
            SessionWorkerHostController controller, String profileId, String className)
            throws Exception {
        long deadline = SystemClock.uptimeMillis() + 20_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            ClassLoader loader = controller.workerClassLoader(profileId);
            if (loader != null) {
                try {
                    return loadedMidletClass(loader, className);
                } catch (Exception notReady) {
                    // The MIDlet AppClassLoader is created by the bootstrap thread.
                }
            }
            Thread.sleep(50L);
        }
        throw new AssertionError("worker MIDlet class did not load: " + profileId);
    }

    private static String readHostStatus(RoleDeckHostActivity host) {
        try {
            Field field = RoleDeckHostActivity.class.getDeclaredField("statusView");
            field.setAccessible(true);
            TextView status = (TextView) field.get(host);
            return status == null ? "<no status view>" : String.valueOf(status.getText());
        } catch (Exception failure) {
            return "<status unavailable: " + failure.getClass().getSimpleName() + ">";
        }
    }

    private static View awaitHostSurface(
            RoleDeckHostActivity host, SessionWorkerHostController controller,
            String profileId) throws Exception {
        ViewGroup container = host.binding.displayableContainer;
        long deadline = SystemClock.uptimeMillis() + 12_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            View surface = findWorkerSurface(controller, profileId);
            if (profileId.equals(controller.activeProfileId())
                    && surface != null
                    && surface.getParent() == container
                    && container.getChildCount() == 1
                    && container.getChildAt(0) == surface) {
                return surface;
            }
            Thread.sleep(25L);
        }
        throw new AssertionError("selected game surface never became visible for "
            + profileId + "; childCount=" + container.getChildCount());
    }

    private static View findWorkerSurface(
            SessionWorkerHostController controller, String profileId) {
        for (SessionWorkerManager.Snapshot item : controller.snapshot()) {
            if (profileId.equals(item.profileId) && item.renderSurface instanceof View) {
                return (View) item.renderSurface;
            }
        }
        return null;
    }

    private static boolean awaitRenderSurface(SessionWorkerHostController controller)
            throws Exception {
        long deadline = SystemClock.uptimeMillis() + 10_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            if (controller.activeRenderSurface() != null) return true;
            Thread.sleep(50L);
        }
        return false;
    }

    private static void assertRmsIsolated(ClassLoader workerLoader, Class<?> midletClass)
            throws Exception {
        String expected = (String) midletClass.getField("rmsMarker").get(null);
        String failure = (String) midletClass.getField("rmsFailure").get(null);
        assertNotNull("MIDlet must persist a worker-local RMS marker", expected);
        assertEquals("RMS open/write failed: " + failure, null, failure);

        Class<?> recordStoreType = Class.forName(
            "javax.microedition.rms.RecordStore", true, workerLoader);
        Object store = recordStoreType.getMethod(
            "openRecordStore", String.class, boolean.class)
            .invoke(null, "RoleDeckWorkerStore", false);
        byte[] actual = (byte[]) recordStoreType.getMethod("getRecord", int.class)
            .invoke(store, 1);
        recordStoreType.getMethod("closeRecordStore").invoke(store);
        assertEquals(expected, new String(actual, StandardCharsets.UTF_8));
    }

    private static int readPauseCount(Class<?> midletClass) throws Exception {
        return midletClass.getField("pauseCount").getInt(null);
    }


    private static boolean awaitIntField(Class<?> type, String name, int minimum)
            throws Exception {
        long deadline = SystemClock.uptimeMillis() + 8_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            if (readIntField(type, name) >= minimum) return true;
            Thread.sleep(25L);
        }
        return false;
    }

    private static boolean awaitDestroyCount(Class<?> midletClass) throws Exception {
        long deadline = SystemClock.uptimeMillis() + 8_000L;
        while (SystemClock.uptimeMillis() < deadline) {
            if (readDestroyCount(midletClass) == 1) return true;
            Thread.sleep(25L);
        }
        return false;
    }

    private static int readIntField(Class<?> type, String name) throws Exception {
        return type.getField(name).getInt(null);
    }

    private static String readStringField(Class<?> type, String name) throws Exception {
        return (String) type.getField(name).get(null);
    }

    private static boolean readBooleanField(Class<?> type, String name) throws Exception {
        return type.getField(name).getBoolean(null);
    }

    private static int readDestroyCount(Class<?> midletClass) throws Exception {
        return midletClass.getField("destroyCount").getInt(null);
    }

    private static int readStartCount(Class<?> midletClass) throws Exception {
        Field field = midletClass.getDeclaredField("startCount");
        field.setAccessible(true);
        return field.getInt(null);
    }

    private static void deleteRecursively(File file) {
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) deleteRecursively(child);
        }
        //noinspection ResultOfMethodCallIgnored
        file.delete();
    }
}
