package ru.playsoftware.j2meloader.sessions;

import org.junit.Test;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

public final class SessionNativeLibraryStoreTest {
    @Test
    public void copiesLibrariesToDistinctImmutableWorkerPaths() throws Exception {
        File root = Files.createTempDirectory("roledeck-native-store").toFile();
        try {
            File source = new File(root, "apk-libs");
            File cache = new File(root, "code-cache");
            assertTrue(source.mkdirs());
            assertTrue(cache.mkdirs());
            write(new File(source, "libmmapi_common.so"), "common-library-v1");
            write(new File(source, "libm3g.so"), "m3g-library-v1");

            byte[] original = Files.readAllBytes(new File(source, "libm3g.so").toPath());
            File workerA = SessionNativeLibraryStore.prepare(
                source, cache, "session-a", "worker-instance-a");
            File workerB = SessionNativeLibraryStore.prepare(
                source, cache, "session-a", "worker-instance-b");

            assertNotEquals(workerA.getCanonicalPath(), workerB.getCanonicalPath());
            assertArrayEquals(original,
                Files.readAllBytes(new File(workerA, "libm3g.so").toPath()));
            assertTrue("worker native library must be read-only",
                !new File(workerA, "libm3g.so").canWrite());
            assertTrue("worker native directory must be locked",
                !workerA.canWrite());
            assertArrayEquals(original,
                Files.readAllBytes(new File(workerB, "libm3g.so").toPath()));
            assertArrayEquals(original,
                Files.readAllBytes(new File(source, "libm3g.so").toPath()));

            write(new File(source, "libm3g.so"), "m3g-library-v2");
            File updatedA = SessionNativeLibraryStore.prepare(
                source, cache, "session-a", "worker-instance-c");
            assertNotEquals(workerA.getCanonicalPath(), updatedA.getCanonicalPath());
            assertArrayEquals(original,
                Files.readAllBytes(new File(workerA, "libm3g.so").toPath()));
            assertArrayEquals("m3g-library-v2".getBytes(StandardCharsets.UTF_8),
                Files.readAllBytes(new File(updatedA, "libm3g.so").toPath()));
        } finally {
            deleteRecursively(root);
        }
    }


    @Test
    public void extractsOnlyCurrentAbiLibrariesFromApkWhenNativeDirectoryIsNotExtracted() throws Exception {
        File root = Files.createTempDirectory("roledeck-native-apk-store").toFile();
        File apk = new File(root, "roledeck.apk");
        File cache = new File(root, "code-cache");
        assertTrue(cache.mkdirs());
        byte[] expected = "x86_64-native-library".getBytes(StandardCharsets.UTF_8);
        try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(apk))) {
            zip.putNextEntry(new ZipEntry("lib/x86_64/libmmapi_common.so"));
            zip.write(expected);
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("lib/arm64-v8a/libmmapi_common.so"));
            zip.write("other-abi-library".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("assets/not-a-native-library.so"));
            zip.write("asset".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }

        try {
            File worker = SessionNativeLibraryStore.prepareFromApk(
                apk, "x86_64", cache, "session-a", "worker-a");
            assertArrayEquals(expected,
                Files.readAllBytes(new File(worker, "libmmapi_common.so").toPath()));
            File[] staging = cache.listFiles(file -> file.getName().startsWith("rd-native-"));
            assertTrue("staging extraction must be removed after verified copy",
                staging != null && staging.length == 0);
            assertTrue("original APK must remain unchanged", apk.isFile());
            assertTrue("worker copy is immutable", !new File(worker, "libmmapi_common.so").canWrite());
        } finally {
            deleteRecursively(root);
        }
    }

    @Test
    public void rejectsUnsafeSessionAndInstanceIdentifiers() throws Exception {
        File root = Files.createTempDirectory("roledeck-native-store-identifiers").toFile();
        File source = new File(root, "apk-libs");
        File cache = new File(root, "code-cache");
        assertTrue(source.mkdirs());
        assertTrue(cache.mkdirs());
        write(new File(source, "libm3g.so"), "m3g-library");
        try {
            try {
                SessionNativeLibraryStore.prepare(source, cache, "../escape", "worker-a");
                throw new AssertionError("unsafe profile ID should be rejected");
            } catch (IllegalArgumentException expected) {
                assertTrue(expected.getMessage().contains("profileId"));
            }
            try {
                SessionNativeLibraryStore.prepare(source, cache, "session-a", "../escape");
                throw new AssertionError("unsafe worker instance ID should be rejected");
            } catch (IllegalArgumentException expected) {
                assertTrue(expected.getMessage().contains("workerInstanceId"));
            }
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
        if (children != null) for (File child : children) deleteRecursively(child);
        file.delete();
    }
}
