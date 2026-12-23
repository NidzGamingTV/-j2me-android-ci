package ru.playsoftware.j2meloader.sessions;

import java.io.File;
import java.io.IOException;

/**
 * Resolves the existing RoleDeck on-disk profile layout into an immutable
 * worker runtime context. This class is deliberately side-effect free: it
 * never creates, copies, moves or deletes user data.
 *
 * The dataDir field is the shared /data/ file-connection root. The actual
 * MIDlet/RMS directory is /data/<converted-game>/roles/<profileId>, matching
 * AppClassLoader.setDataDir() and the file:///sys/... URI convention.
 */
public final class SessionWorkerProfilePaths {
    public static final String GAME_DEX_FILE = "converted.dex";

    private final String profileId;
    private final File gameDirectory;
    private final File gameDexFile;
    private final SessionRuntimeContext runtimeContext;

    private SessionWorkerProfilePaths(
            String profileId, File gameDirectory, File gameDexFile,
            SessionRuntimeContext runtimeContext) {
        this.profileId = profileId;
        this.gameDirectory = gameDirectory;
        this.gameDexFile = gameDexFile;
        this.runtimeContext = runtimeContext;
    }

    /**
     * Resolve a profile from its persisted ID and converted-game directory.
     *
     * @param profileId saved RoleDeck profile ID
     * @param emulatorDirectory the existing Config.getEmulatorDir() root
     * @param profileGameDirectory the persisted Profile.gamePath directory
     */
    public static SessionWorkerProfilePaths resolve(
            String profileId, File emulatorDirectory, File profileGameDirectory)
            throws IOException {
        return resolve(profileId, emulatorDirectory, profileGameDirectory,
            "DIRECT", "", 0, 0, false);
    }

    public static SessionWorkerProfilePaths resolve(
            String profileId,
            File emulatorDirectory,
            File profileGameDirectory,
            String networkMode,
            String proxyHost,
            int proxyPort,
            int maxFps,
            boolean backgroundAllowed) throws IOException {
        requireProfileId(profileId);
        File root = requireExistingDirectory("emulator directory", emulatorDirectory)
                .getCanonicalFile();

        File convertedRoot = new File(root, "converted").getCanonicalFile();
        if (!root.equals(convertedRoot.getParentFile()) || !convertedRoot.isDirectory()) {
            throw new IllegalArgumentException(
                "converted-game root must be the direct converted/ child of the emulator directory");
        }

        File gameDirectory = requireExistingDirectory(
                "profile game directory", profileGameDirectory).getCanonicalFile();
        if (!convertedRoot.equals(gameDirectory.getParentFile())) {
            throw new IllegalArgumentException(
                "profile game directory must be a direct child of the converted-game root");
        }

        File gameDex = new File(gameDirectory, GAME_DEX_FILE).getCanonicalFile();
        if (!gameDirectory.equals(gameDex.getParentFile()) || !gameDex.isFile()) {
            throw new IllegalArgumentException(
                "profile game is missing its converted.dex file");
        }

        File dataRoot = new File(root, "data").getAbsoluteFile();
        File configsRoot = new File(root, "configs").getAbsoluteFile();
        File profilesRoot = new File(root, "templates").getAbsoluteFile();
        File internalFs = new File(root,
                "fs/c/roles/" + profileId).getAbsoluteFile();
        File externalFs = new File(root,
                "fs/e/roles/" + profileId).getAbsoluteFile();
        File appConfig = new File(configsRoot,
                "roles/" + profileId + "/" + gameDirectory.getName()).getAbsoluteFile();

        SessionRuntimeContext context = new SessionRuntimeContext(
            profileId,
            root,
            dataRoot,
            configsRoot,
            profilesRoot,
            convertedRoot,
            internalFs,
            externalFs,
            appConfig,
            networkMode,
            proxyHost,
            proxyPort,
            maxFps,
            backgroundAllowed);

        return new SessionWorkerProfilePaths(
            profileId, gameDirectory, gameDex, context);
    }

    /** A per-profile ART optimization directory; callers decide when to create it. */
    public File optimizedDirectory(File codeCacheDirectory) throws IOException {
        File cache = requireAbsoluteDirectoryPath("code cache directory", codeCacheDirectory)
                .getCanonicalFile();
        return new File(cache, "roledeck-workers/" + profileId).getAbsoluteFile();
    }

    /** Build validated, parent-loaded worker launch data after the MIDlet class is selected. */
    public SessionWorkerBridge.LaunchSpec launchSpec(
            String factoryClassName, String mainClassName,
            File optimizedDirectory, String nativeLibraryPath) {
        if (optimizedDirectory == null || !optimizedDirectory.isAbsolute()) {
            throw new IllegalArgumentException("optimized directory must be absolute");
        }
        return new SessionWorkerBridge.LaunchSpec(
            factoryClassName,
            mainClassName,
            gameDexFile.getAbsolutePath(),
            optimizedDirectory.getAbsolutePath(),
            nativeLibraryPath,
            runtimeContext);
    }

    /** Exact per-game/profile RMS root computed by the child AppClassLoader. */
    public File midletDataDirectory() {
        return new File(new File(runtimeContext.dataDir(), gameDirectory.getName()),
                "roles/" + profileId).getAbsoluteFile();
    }

    public String profileId() { return profileId; }
    public File gameDirectory() { return gameDirectory; }
    public File gameDexFile() { return gameDexFile; }
    public SessionRuntimeContext runtimeContext() { return runtimeContext; }

    private static void requireProfileId(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("profileId must contain 1–40 safe identifier characters");
        }
    }

    private static File requireExistingDirectory(String label, File value) {
        if (value == null || !value.isAbsolute() || !value.isDirectory()) {
            throw new IllegalArgumentException(label + " must be an existing absolute directory");
        }
        return value;
    }

    private static File requireAbsoluteDirectoryPath(String label, File value) {
        if (value == null || !value.isAbsolute()) {
            throw new IllegalArgumentException(label + " must be an absolute path");
        }
        return value;
    }
}
