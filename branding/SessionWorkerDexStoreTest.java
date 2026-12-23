package ru.playsoftware.j2meloader.sessions;

import org.junit.Test;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

public final class SessionWorkerDexStoreTest {
    @Test
    public void writableConvertedDexIsCopiedToDistinctImmutableWorkerPaths() throws Exception {
        File root = Files.createTempDirectory("roledeck-worker-dex").toFile();
        try {
            File source = new File(root, "converted.dex");
            File cache = new File(root, "code-cache");
            assertTrue(cache.mkdirs());
            write(source, "converted-game-dex-v1");
            assertTrue("fixture should begin writable", source.canWrite());
            byte[] original = Files.readAllBytes(source.toPath());

            File workerA = SessionWorkerDexStore.prepare(
                source, cache, "session-a", "worker-a");
            File workerB = SessionWorkerDexStore.prepare(
                source, cache, "session-a", "worker-b");

            assertNotEquals(workerA.getCanonicalPath(), workerB.getCanonicalPath());
            assertNotEquals(source.getCanonicalPath(), workerA.getCanonicalPath());
            assertTrue("worker DEX A must be read-only", !workerA.canWrite());
            assertTrue("worker DEX B must be read-only", !workerB.canWrite());
            assertTrue("original converted DEX must remain writable", source.canWrite());
            assertArrayEquals(original, Files.readAllBytes(workerA.toPath()));
            assertArrayEquals(original, Files.readAllBytes(workerB.toPath()));
            assertArrayEquals(original, Files.readAllBytes(source.toPath()));

            write(source, "converted-game-dex-v2");
            File workerC = SessionWorkerDexStore.prepare(
                source, cache, "session-a", "worker-c");
            assertNotEquals(workerA.getCanonicalPath(), workerC.getCanonicalPath());
            assertArrayEquals(original, Files.readAllBytes(workerA.toPath()));
            assertArrayEquals("converted-game-dex-v2".getBytes(StandardCharsets.UTF_8),
                Files.readAllBytes(workerC.toPath()));
        } finally {
            deleteRecursively(root);
        }
    }

    @Test
    public void alreadyReadOnlyInstalledApkIsReusedWithoutCopy() throws Exception {
        File root = Files.createTempDirectory("roledeck-worker-apk").toFile();
        try {
            File source = new File(root, "base.apk");
            File cache = new File(root, "code-cache");
            assertTrue(cache.mkdirs());
            write(source, "installed-apk");
            assertTrue(source.setReadable(true, true));
            assertTrue(source.setWritable(false, false));
            assertTrue(!source.canWrite());

            File prepared = SessionWorkerDexStore.prepare(
                source, cache, "art-worker", "installed-apk");
            assertEquals(source.getCanonicalPath(), prepared.getCanonicalPath());
            assertTrue(!source.canWrite());
        } finally {
            deleteRecursively(root);
        }
    }

    @Test
    public void rejectsUnsafeWorkerIdentifiers() throws Exception {
        File root = Files.createTempDirectory("roledeck-worker-dex-identifiers").toFile();
        File source = new File(root, "converted.dex");
        File cache = new File(root, "code-cache");
        assertTrue(cache.mkdirs());
        write(source, "dex");
        try {
            SessionWorkerDexStore.prepare(source, cache, "../escape", "worker-a");
            throw new AssertionError("unsafe profile ID should be rejected");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("profileId"));
        }
        try {
            SessionWorkerDexStore.prepare(source, cache, "session-a", "../escape");
            throw new AssertionError("unsafe worker ID should be rejected");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("workerInstanceId"));
        } finally {
            deleteRecursively(root);
        }
    }

    private static void write(File file, String value) throws Exception {
        try (FileOutputStream output = new FileOutputStream(file)) {
            output.write(value.getBytes(StandardCharsets.UTF_8));
        }
    }

    private static void deleteRecursively(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) deleteRecursively(child);
        }
        file.delete();
    }
}
