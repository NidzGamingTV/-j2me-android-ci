package ru.playsoftware.j2meloader.sessions;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/**
 * Creates immutable, per-worker DEX input files for Android's dynamic-code
 * loading policy. The imported converted.dex is never chmodded or overwritten.
 */
public final class SessionWorkerDexStore {
    private static final String ROOT_NAME = "roledeck-worker-dex";
    private static final int BUFFER_SIZE = 64 * 1024;

    private SessionWorkerDexStore() { }

    /**
     * Return an already read-only DEX/APK as-is; otherwise copy it to a private
     * worker cache path, verify the copy, and remove write permission before
     * DexClassLoader receives the path.
     */
    public static File prepare(
            File sourceDex, File codeCacheDirectory,
            String profileId, String workerInstanceId) throws IOException {
        requireIdentifier("profileId", profileId);
        requireIdentifier("workerInstanceId", workerInstanceId);
        if (sourceDex == null || !sourceDex.isAbsolute() || !sourceDex.isFile()) {
            throw new IOException("source DEX must be an existing absolute file");
        }
        File source = sourceDex.getCanonicalFile();
        if (!sourceDex.getAbsoluteFile().equals(source)) {
            throw new IOException("source DEX must not be a symbolic link");
        }

        // Installed APKs and converted games that are already immutable need no copy.
        if (!source.canWrite()) return source;

        if (codeCacheDirectory == null || !codeCacheDirectory.isAbsolute()
                || !codeCacheDirectory.isDirectory() || !codeCacheDirectory.canWrite()) {
            throw new IOException("application code cache must be an existing writable directory");
        }
        File cache = codeCacheDirectory.getCanonicalFile();
        File rootCandidate = new File(cache, ROOT_NAME).getAbsoluteFile();
        File root = rootCandidate.getCanonicalFile();
        if (!rootCandidate.equals(root) || !cache.equals(root.getParentFile())) {
            throw new IOException("worker DEX root is not a direct non-symlink child of code cache");
        }
        ensureDirectory(root, "worker DEX root");

        File profileDirectory = requireChild(root, profileId, "worker DEX profile directory");
        ensureDirectory(profileDirectory, "worker DEX profile directory");
        File instanceDirectory = requireChild(
            profileDirectory, workerInstanceId, "worker DEX instance directory");
        ensureDirectory(instanceDirectory, "worker DEX instance directory");

        String expectedHash = sha256(source);
        File versionDirectory = requireChild(
            instanceDirectory, expectedHash, "worker DEX version directory");
        ensureDirectory(versionDirectory, "worker DEX version directory");

        File destination = new File(versionDirectory, "converted.dex");
        if (destination.exists()) {
            if (!destination.isFile() || !expectedHash.equals(sha256(destination))) {
                throw new IOException("cached worker DEX failed SHA-256 verification");
            }
            makeReadOnly(destination);
            return destination;
        }

        File temporary = new File(versionDirectory, "converted.dex.tmp");
        if (temporary.exists() && !temporary.delete()) {
            throw new IOException("unable to remove stale worker DEX temporary file");
        }
        copyAndSync(source, temporary);
        if (!expectedHash.equals(sha256(temporary))) {
            temporary.delete();
            throw new IOException("worker DEX copy failed SHA-256 verification");
        }
        makeReadOnly(temporary);
        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IOException("unable to commit immutable worker DEX copy");
        }
        if (!expectedHash.equals(sha256(destination))) {
            throw new IOException("committed worker DEX failed SHA-256 verification");
        }
        return destination;
    }

    private static void copyAndSync(File source, File destination) throws IOException {
        byte[] buffer = new byte[BUFFER_SIZE];
        try (FileInputStream input = new FileInputStream(source);
             FileOutputStream output = new FileOutputStream(destination)) {
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            output.getFD().sync();
        } catch (IOException failure) {
            destination.delete();
            throw failure;
        }
    }

    private static void makeReadOnly(File file) throws IOException {
        if (!file.setReadable(true, true) || !file.setWritable(false, false)
                || file.canWrite()) {
            throw new IOException("unable to make worker DEX immutable: " + file);
        }
    }

    private static File requireChild(File parent, String name, String label) throws IOException {
        File candidate = new File(parent, name).getAbsoluteFile();
        File canonical = candidate.getCanonicalFile();
        if (!candidate.equals(canonical)
                || !parent.equals(canonical.getParentFile())) {
            throw new IOException(label + " is not a unique direct child of its parent");
        }
        return canonical;
    }

    private static void ensureDirectory(File directory, String label) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs()) {
            throw new IOException("unable to create " + label + ": " + directory);
        }
        if (!directory.isDirectory()) throw new IOException(label + " is not a directory");
    }

    private static String sha256(File file) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError("SHA-256 must be available on Android", impossible);
        }
        byte[] buffer = new byte[BUFFER_SIZE];
        try (FileInputStream input = new FileInputStream(file)) {
            int read;
            while ((read = input.read(buffer)) != -1) digest.update(buffer, 0, read);
        }
        StringBuilder result = new StringBuilder(64);
        for (byte value : digest.digest()) result.append(String.format("%02x", value & 0xff));
        return result.toString();
    }

    private static void requireIdentifier(String label, String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                label + " must contain 1–64 safe identifier characters");
        }
    }
}
