package ru.playsoftware.j2meloader.sessions;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/**
 * Creates an immutable, per-worker copy of the APK's JNI libraries.
 *
 * ART associates a JNI library with the ClassLoader that first loaded it and
 * rejects loading the same library path from a different ClassLoader. Giving
 * every worker a private copy path lets each worker own its native globals.
 * The installed APK's original nativeLibraryDir is never modified.
 */
public final class SessionNativeLibraryStore {
    private static final String DIRECTORY_NAME = "roledeck-native-libs";
    private static final int BUFFER_SIZE = 64 * 1024;

    private SessionNativeLibraryStore() { }

    public static File prepare(
            File sourceNativeDirectory, File codeCacheDirectory,
            String profileId, String workerInstanceId)
            throws IOException {
        requireIdentifier("profileId", profileId);
        requireIdentifier("workerInstanceId", workerInstanceId);
        File source = requireDirectory("source native library directory", sourceNativeDirectory);
        File cache = requireDirectory("code cache directory", codeCacheDirectory);

        File[] libraries = source.listFiles(file ->
            file.isFile() && file.getName().startsWith("lib") && file.getName().endsWith(".so"));
        if (libraries == null || libraries.length == 0) {
            throw new IOException("No packaged native libraries were found in " + source);
        }
        Arrays.sort(libraries, (left, right) -> left.getName().compareTo(right.getName()));

        String version = manifestDigest(libraries);
        File rootCandidate = new File(cache, DIRECTORY_NAME).getAbsoluteFile();
        File root = rootCandidate.getCanonicalFile();
        if (!rootCandidate.equals(root) || !cache.equals(root.getParentFile())) {
            throw new IOException("native library root is not a direct non-symlink child of the application code cache");
        }
        ensureDirectory(root, "native library root");

        File profileDirectory = requireCanonicalChild(root, profileId, "native profile directory");
        ensureDirectory(profileDirectory, "native profile directory");

        File instanceDirectory = requireCanonicalChild(
            profileDirectory, workerInstanceId, "native worker instance directory");
        ensureDirectory(instanceDirectory, "native worker instance directory");

        File workerDirectory = requireCanonicalChild(
            instanceDirectory, version, "native immutable version directory");
        if (!workerDirectory.isDirectory() && !workerDirectory.mkdirs()) {
            throw new IOException("Unable to create native worker directory: " + workerDirectory);
        }
        workerDirectory.setReadable(true, true);
        workerDirectory.setExecutable(true, true);
        workerDirectory.setWritable(true, true);

        for (File library : libraries) {
            File canonicalSource = library.getCanonicalFile();
            if (!source.equals(canonicalSource.getParentFile())) {
                throw new IOException("Native library symlink/path escaped its source directory: " + library);
            }
            String expectedHash = sha256(library);
            File destination = new File(workerDirectory, library.getName());
            copyVerified(library, destination, expectedHash);
        }
        if (!workerDirectory.setReadable(true, true)
                || !workerDirectory.setExecutable(true, true)
                || !workerDirectory.setWritable(false, false)) {
            throw new IOException("Unable to lock native library directory after verification: " + workerDirectory);
        }
        return workerDirectory;
    }

    private static File requireCanonicalChild(File parent, String name, String label)
            throws IOException {
        File candidate = new File(parent, name).getAbsoluteFile();
        File canonical = candidate.getCanonicalFile();
        if (!candidate.equals(canonical) || !isChildOf(parent, canonical)) {
            throw new IOException(label + " is not a unique direct child of its parent");
        }
        return canonical;
    }

    private static void ensureDirectory(File directory, String label) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs()) {
            throw new IOException("Unable to create " + label + ": " + directory);
        }
    }

    private static void copyVerified(File source, File destination, String expectedHash)
            throws IOException {
        if (destination.isFile() && expectedHash.equals(sha256(destination))) {
            if (!destination.setReadable(true, true)
                    || !destination.setExecutable(true, true)
                    || !destination.setWritable(false, false)) {
                throw new IOException("Unable to enforce read-only native library permissions: " + destination);
            }
            return;
        }

        File temporary = new File(destination.getParentFile(),
            destination.getName() + ".tmp-" + Long.toHexString(Thread.currentThread().getId()));
        if (temporary.exists() && !temporary.delete()) {
            throw new IOException("Unable to remove stale native library temporary file: " + temporary);
        }

        byte[] buffer = new byte[BUFFER_SIZE];
        try (FileInputStream input = new FileInputStream(source);
             FileOutputStream output = new FileOutputStream(temporary)) {
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            output.getFD().sync();
        } catch (IOException failure) {
            temporary.delete();
            throw failure;
        }

        if (!expectedHash.equals(sha256(temporary))) {
            temporary.delete();
            throw new IOException("Native library copy failed SHA-256 verification: " + source.getName());
        }
        if (!temporary.setReadable(true, true)
                || !temporary.setExecutable(true, true)
                || !temporary.setWritable(false, false)) {
            temporary.delete();
            throw new IOException("Unable to set read-only native library permissions: " + temporary);
        }
        if (destination.exists() && !destination.delete()) {
            temporary.delete();
            throw new IOException("Unable to replace incomplete native library copy: " + destination);
        }
        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IOException("Unable to commit native library copy: " + destination);
        }
    }

    private static String manifestDigest(File[] libraries) throws IOException {
        MessageDigest digest = newDigest();
        for (File library : libraries) {
            digest.update(library.getName().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            digest.update((byte) 0);
            digest.update(sha256(library).getBytes(java.nio.charset.StandardCharsets.US_ASCII));
            digest.update((byte) '\n');
        }
        return toHex(digest.digest());
    }

    private static String sha256(File file) throws IOException {
        MessageDigest digest = newDigest();
        byte[] buffer = new byte[BUFFER_SIZE];
        try (FileInputStream input = new FileInputStream(file)) {
            int read;
            while ((read = input.read(buffer)) != -1) digest.update(buffer, 0, read);
        }
        return toHex(digest.digest());
    }

    private static MessageDigest newDigest() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError("SHA-256 must be available on Android", impossible);
        }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) result.append(String.format("%02x", value & 0xff));
        return result.toString();
    }

    private static File requireDirectory(String label, File value) throws IOException {
        if (value == null || !value.isAbsolute() || !value.isDirectory()) {
            throw new IOException(label + " must be an existing absolute directory");
        }
        return value.getCanonicalFile();
    }

    private static boolean isChildOf(File parent, File child) {
        String prefix = parent.getPath() + File.separator;
        return child.getPath().startsWith(prefix);
    }

    private static void requireIdentifier(String label, String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                label + " must contain 1–64 safe identifier characters");
        }
    }
}
