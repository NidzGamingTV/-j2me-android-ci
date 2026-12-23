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
