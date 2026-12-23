package ru.playsoftware.j2meloader.sessions;

import android.app.Instrumentation;
import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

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
    private static final String MIDLET_CLASS = "test.worker.RoleDeckWorkerTestMidlet";
    private static final String CONFIG_FILE = "config.json";
    private static final String DESCRIPTOR_FILE = "converted.dex.conf";

    @Test
    public void twoRealMidletsShareOneHostProcessAndStopIndependently() throws Exception {
        Instrumentation instrumentation = InstrumentationRegistry.getInstrumentation();
        Context target = InstrumentationRegistry.getInstrumentation().getTargetContext();
        Context testContext = instrumentation.getContext();

        RoleDeckHostActivity host = null;
        File root = null;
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
            File gameA = createGameFixture(root, "game-a", testContext);
            File gameB = createGameFixture(root, "game-b", testContext);

            // Session A uses the safe foreground-only default. Session B opts
            // into background play so the test verifies both lifecycle modes.
            SessionWorkerProfilePaths pathsA = resolve("session-a", root, gameA, false);
            SessionWorkerProfilePaths pathsB = resolve("session-b", root, gameB, true);
            File nativeA = SessionNativeLibraryStore.prepare(
                new File(host.getApplicationInfo().nativeLibraryDir),
                host.getCodeCacheDir(), "session-a", "test-worker-a");
            File nativeB = SessionNativeLibraryStore.prepare(
                new File(host.getApplicationInfo().nativeLibraryDir),
                host.getCodeCacheDir(), "session-b", "test-worker-b");
            assertNotEquals(nativeA.getCanonicalPath(), nativeB.getCanonicalPath());
            SessionWorkerClassLoader loaderA = createLoader(host, pathsA, nativeA);
            SessionWorkerClassLoader loaderB = createLoader(host, pathsB, nativeB);
            SessionWorkerBridge.LaunchSpec specA = launchSpec(host, pathsA, nativeA);
            SessionWorkerBridge.LaunchSpec specB = launchSpec(host, pathsB, nativeB);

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

            Class<?> midletA = loadedMidletClass(workerLoaderA);
            Class<?> midletB = loadedMidletClass(workerLoaderB);
            assertNotSame("same MIDlet class name must resolve to distinct ART Class identities",
                midletA, midletB);
            assertEquals(1, readStartCount(midletA));
            assertEquals(1, readStartCount(midletB));
            assertEquals(1, readIntField(midletA, "midiReadyCount"));
            assertEquals(1, readIntField(midletB, "midiReadyCount"));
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

            instrumentation.runOnMainSync(controller::onHostPaused);
            Thread.sleep(250L);
            assertEquals("default foreground-only Session pauses when host is hidden",
                1, readPauseCount(midletA));
            assertEquals("opt-in background Session continues when host is hidden",
                0, readPauseCount(midletB));
            instrumentation.runOnMainSync(controller::onHostResumed);

            for (int i = 0; i < 100; i++) {
                final String selected = (i & 1) == 0 ? "session-a" : "session-b";
                instrumentation.runOnMainSync(() -> controller.select(selected));
                assertEquals(selected, controller.activeProfileId());
                assertEquals(2, controller.workerCount());
                assertEquals("tab switching must not add a pause to Session A",
                    1, readPauseCount(midletA));
                assertEquals("tab switching must not pause background-enabled Session B",
                    0, readPauseCount(midletB));
            }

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
                controller.workerClassLoader("session-b"))));
            assertEquals("host process must not change while sessions are switching",
                hostPid, host.hostProcessIdForIntegrationTests());
            assertTrue("stopped worker did not complete destroyApp", awaitDestroyCount(midletA));
            assertEquals("the second worker must not be destroyed", 0, readDestroyCount(
                loadedMidletClass(controller.workerClassLoader("session-b"))));
            assertRmsIsolated(controller.workerClassLoader("session-b"),
                loadedMidletClass(controller.workerClassLoader("session-b")));
        } finally {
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

    private static void createRoot(File root) throws Exception {
        assertTrue(root.mkdirs());
        for (String child : new String[]{"converted", "configs", "data", "templates"}) {
            assertTrue(new File(root, child).mkdirs());
        }
    }

    private static File createGameFixture(File root, String name, Context testContext)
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
            + "MIDlet-1: Worker Test,,test.worker.RoleDeckWorkerTestMidlet\n";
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
            host, paths.gameDexFile(), optimized, nativeDirectory, host.getClassLoader());
    }

    private static SessionWorkerBridge.LaunchSpec launchSpec(
            RoleDeckHostActivity host, SessionWorkerProfilePaths paths,
            File workerNativeDirectory) throws Exception {
        File optimized = paths.optimizedDirectory(host.getCodeCacheDir());
        return paths.launchSpec(
            FACTORY_CLASS,
            MIDLET_CLASS,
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
                    if (readStartCount(loadedMidletClass(loader)) > 0) return true;
                } catch (ClassNotFoundException | IllegalStateException ignored) {
                    // AppClassLoader is created by the MIDlet bootstrap thread.
                }
            }
            Thread.sleep(50L);
        }
        return false;
    }

    private static Class<?> loadedMidletClass(ClassLoader workerLoader) throws Exception {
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
        return Class.forName(MIDLET_CLASS, false, (ClassLoader) nested);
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
