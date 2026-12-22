package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;

import org.junit.Before;
import org.junit.Test;

public final class SessionWorkerProfilePathsTest {
    private File root;
    private File converted;

    @Before public void setUp() throws IOException {
        root = Files.createTempDirectory("roledeck-profile-paths").toFile();
        converted = new File(root, "converted");
        assertTrue(converted.mkdirs());
        assertTrue(new File(root, "configs").mkdirs());
        assertTrue(new File(root, "data").mkdirs());
        assertTrue(new File(root, "templates").mkdirs());
    }

    private File game(String name) throws IOException {
        File directory = new File(converted, name);
        assertTrue(directory.mkdirs());
        assertTrue(new File(directory, SessionWorkerProfilePaths.GAME_DEX_FILE).createNewFile());
        return directory;
    }

    @Test public void resolvesExistingRoleDeckStorageLayoutWithoutCreatingDirectories()
            throws Exception {
        File game = game("game-a");
        SessionWorkerProfilePaths a =
            SessionWorkerProfilePaths.resolve("profile-a", root, game);
        SessionWorkerProfilePaths b =
            SessionWorkerProfilePaths.resolve("profile-b", root, game);

        assertEquals(new File(root, "data").getAbsolutePath(),
            a.runtimeContext().dataDir());
        assertEquals(new File(root, "configs").getAbsolutePath(),
            a.runtimeContext().configsDir());
        assertEquals(new File(root, "templates").getAbsolutePath(),
            a.runtimeContext().profilesDir());
        assertEquals(converted.getCanonicalFile(),
            new File(a.runtimeContext().appDir()));
        assertEquals(new File(root, "configs/roles/profile-a/game-a").getAbsolutePath(),
            a.runtimeContext().appConfigDir());
        assertEquals(new File(root, "fs/c/roles/profile-a").getAbsolutePath(),
            a.runtimeContext().fsInternalDir());
        assertEquals(new File(root, "fs/e/roles/profile-a").getAbsolutePath(),
            a.runtimeContext().fsExternalDir());

        assertFalse(a.runtimeContext().appConfigDir().equals(b.runtimeContext().appConfigDir()));
        assertFalse(a.runtimeContext().fsInternalDir().equals(b.runtimeContext().fsInternalDir()));
        assertFalse(a.runtimeContext().fsExternalDir().equals(b.runtimeContext().fsExternalDir()));
        assertEquals(new File(root, "data/game-a/roles/profile-a"),
            a.midletDataDirectory());
        assertEquals(new File(game, "converted.dex").getCanonicalFile(), a.gameDexFile());
        assertFalse(new File(a.runtimeContext().fsInternalDir()).exists());
        assertFalse(new File(a.runtimeContext().fsExternalDir()).exists());
        assertFalse(new File(a.runtimeContext().appConfigDir()).exists());
    }

    @Test public void resolvesNetworkAndRuntimeOptionsWithoutSharingThem() throws Exception {
        File game = game("game-a");
        SessionWorkerProfilePaths a = SessionWorkerProfilePaths.resolve(
            "profile-a", root, game, "HTTP", "proxy-a.example", 8080, 45, true);
        SessionWorkerProfilePaths b = SessionWorkerProfilePaths.resolve(
            "profile-b", root, game, "SOCKS", "proxy-b.example", 1080, 30, false);

        assertEquals("HTTP", a.runtimeContext().networkMode());
        assertEquals("proxy-a.example", a.runtimeContext().proxyHost());
        assertEquals(8080, a.runtimeContext().proxyPort());
        assertEquals(45, a.runtimeContext().maxFps());
        assertTrue(a.runtimeContext().backgroundAllowed());

        assertEquals("SOCKS", b.runtimeContext().networkMode());
        assertEquals("proxy-b.example", b.runtimeContext().proxyHost());
        assertEquals(1080, b.runtimeContext().proxyPort());
        assertEquals(30, b.runtimeContext().maxFps());
        assertFalse(b.runtimeContext().backgroundAllowed());
    }

    @Test public void differentGamesKeepSeparateConfigAndRmsNamespaces() throws Exception {
        File firstGame = game("game-a");
        File secondGame = game("game-b");
        SessionWorkerProfilePaths first =
            SessionWorkerProfilePaths.resolve("profile-a", root, firstGame);
        SessionWorkerProfilePaths second =
            SessionWorkerProfilePaths.resolve("profile-a", root, secondGame);

        assertFalse(first.runtimeContext().appConfigDir()
            .equals(second.runtimeContext().appConfigDir()));
        assertFalse(first.midletDataDirectory().equals(second.midletDataDirectory()));
        assertFalse(first.gameDexFile().equals(second.gameDexFile()));
    }

    @Test public void rejectsUnsafeProfileIds() throws Exception {
        File game = game("game-a");
        assertThrows(IllegalArgumentException.class, () ->
            SessionWorkerProfilePaths.resolve("../escape", root, game));
        assertThrows(IllegalArgumentException.class, () ->
            SessionWorkerProfilePaths.resolve("bad/profile", root, game));
    }

    @Test public void rejectsGameDirectoryOutsideConvertedRoot() throws Exception {
        File outside = new File(root, "other/game-a");
        assertTrue(outside.mkdirs());
        assertTrue(new File(outside, "converted.dex").createNewFile());
        assertThrows(IllegalArgumentException.class, () ->
            SessionWorkerProfilePaths.resolve("profile-a", root, outside));
    }

    @Test public void rejectsMissingConvertedDex() throws Exception {
        File noDex = new File(converted, "missing-dex");
        assertTrue(noDex.mkdir());
        assertThrows(IllegalArgumentException.class, () ->
            SessionWorkerProfilePaths.resolve("profile-a", root, noDex));
    }

    @Test public void createsLaunchSpecOnlyFromResolvedAbsolutePaths() throws Exception {
        File game = game("game-a");
        SessionWorkerProfilePaths paths =
            SessionWorkerProfilePaths.resolve("profile-a", root, game);
        File optimized = new File(root, "cache/worker-a");
        SessionWorkerBridge.LaunchSpec spec = paths.launchSpec(
            "javax.microedition.shell.RoleDeckMidletWorkerFactory",
            "com.example.game.Main",
            optimized,
            new File(root, "lib").getAbsolutePath());

        assertEquals("profile-a", spec.profileId());
        assertEquals(paths.gameDexFile().getAbsolutePath(), spec.gameDexPath());
        assertEquals(optimized.getAbsolutePath(), spec.optimizedDirectory());
        assertEquals(new File(root, "lib").getAbsolutePath(), spec.nativeLibraryPath());
        assertEquals(paths.runtimeContext(), spec.runtimeContext());
        assertFalse(optimized.exists());
    }

    @Test public void optimizedDirectoryMustBeAbsolute() throws Exception {
        SessionWorkerProfilePaths paths =
            SessionWorkerProfilePaths.resolve("profile-a", root, game("game-a"));
        assertThrows(IllegalArgumentException.class, () ->
            paths.launchSpec("javax.microedition.shell.RoleDeckMidletWorkerFactory",
                "com.example.game.Main", new File("relative-cache"), null));
    }
}
