package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertThrows;

import java.io.File;

import org.junit.Test;

public final class SessionRuntimeContextTest {
    @Test public void storesProfileScopedAbsolutePaths() {
        SessionRuntimeContext context = context("profile-a");

        assertEquals("profile-a", context.profileId());
        assertEquals(new File("/roledeck/profile-a/data").getAbsolutePath(), context.dataDir());
        assertEquals(new File("/roledeck/profile-a/config/game").getAbsolutePath(),
            context.appConfigDir());
    }

    @Test public void rejectsUnsafeOrEmptyProfileIds() {
        assertThrows(IllegalArgumentException.class, () -> context("../profile"));
        assertThrows(IllegalArgumentException.class, () -> context(""));
        assertThrows(IllegalArgumentException.class, () -> context(null));
    }

    @Test public void rejectsRelativeRuntimePaths() {
        assertThrows(IllegalArgumentException.class, () ->
            new SessionRuntimeContext("profile-a",
                new File("/roledeck"), new File("relative-data"),
                new File("/roledeck/configs"), new File("/roledeck/profiles"),
                new File("/roledeck/converted"), new File("/roledeck/fs/c"),
                new File("/roledeck/fs/e"), new File("/roledeck/configs/roles/profile-a/game")));
    }


    @Test public void keepsNetworkFrameRateAndBackgroundOptionsPerSession() {
        SessionRuntimeContext a = configured("profile-a", "HTTP", "proxy-a.example", 8080, 45, true);
        SessionRuntimeContext b = configured("profile-b", "SOCKS", "proxy-b.example", 1080, 60, false);

        assertEquals("HTTP", a.networkMode());
        assertEquals("proxy-a.example", a.proxyHost());
        assertEquals(8080, a.proxyPort());
        assertEquals(45, a.maxFps());
        org.junit.Assert.assertTrue(a.backgroundAllowed());

        assertEquals("SOCKS", b.networkMode());
        assertEquals("proxy-b.example", b.proxyHost());
        assertEquals(1080, b.proxyPort());
        assertEquals(60, b.maxFps());
        org.junit.Assert.assertFalse(b.backgroundAllowed());
    }

    @Test public void defaultsPreserveLegacyDirectAndForegroundBehavior() {
        SessionRuntimeContext context = context("profile-a");
        assertEquals("DIRECT", context.networkMode());
        assertEquals("", context.proxyHost());
        assertEquals(0, context.proxyPort());
        assertEquals(0, context.maxFps());
        org.junit.Assert.assertFalse(context.backgroundAllowed());
    }

    @Test public void rejectsInvalidProxyAndFrameRateOptions() {
        assertThrows(IllegalArgumentException.class,
            () -> configured("profile-a", "HTTP", "", 8080, 60, false));
        assertThrows(IllegalArgumentException.class,
            () -> configured("profile-a", "SOCKS", "proxy.example", 70000, 60, false));
        assertThrows(IllegalArgumentException.class,
            () -> configured("profile-a", "DIRECT", "", 0, 241, false));
    }

    private static SessionRuntimeContext configured(
            String id, String mode, String host, int port, int fps, boolean background) {
        File root = new File("/roledeck/" + id);
        return new SessionRuntimeContext(id, root, new File(root, "data"),
            new File(root, "configs"), new File(root, "profiles"),
            new File(root, "converted"), new File(root, "fs/c"),
            new File(root, "fs/e"), new File(root, "config/game"),
            mode, host, port, fps, background);
    }

    static SessionRuntimeContext context(String profileId) {
        File root = new File("/roledeck/" + profileId);
        return new SessionRuntimeContext(profileId,
            root,
            new File(root, "data"),
            new File(root, "configs"),
            new File(root, "profiles"),
            new File(root, "converted"),
            new File(root, "fs/c"),
            new File(root, "fs/e"),
            new File(root, "config/game"));
    }
}
