package ru.playsoftware.j2meloader.sessions;

import java.io.File;

/**
 * Immutable per-profile filesystem/configuration view for one runtime worker.
 *
 * Paths are supplied by the worker factory from the existing RoleDeck profile
 * mapping. This object never creates, moves, merges or deletes user data.
 */
public final class SessionRuntimeContext {
    private final String profileId;
    private final String emulatorDir;
    private final String dataDir;
    private final String configsDir;
    private final String profilesDir;
    private final String appDir;
    private final String fsInternalDir;
    private final String fsExternalDir;
    private final String appConfigDir;

    public SessionRuntimeContext(
            String profileId,
            File emulatorDir,
            File dataDir,
            File configsDir,
            File profilesDir,
            File appDir,
            File fsInternalDir,
            File fsExternalDir,
            File appConfigDir) {
        this.profileId = requireProfileId(profileId);
        this.emulatorDir = requireAbsolutePath("emulatorDir", emulatorDir);
        this.dataDir = requireAbsolutePath("dataDir", dataDir);
        this.configsDir = requireAbsolutePath("configsDir", configsDir);
        this.profilesDir = requireAbsolutePath("profilesDir", profilesDir);
        this.appDir = requireAbsolutePath("appDir", appDir);
        this.fsInternalDir = requireAbsolutePath("fsInternalDir", fsInternalDir);
        this.fsExternalDir = requireAbsolutePath("fsExternalDir", fsExternalDir);
        this.appConfigDir = requireAbsolutePath("appConfigDir", appConfigDir);
    }

    public String profileId() { return profileId; }
    public String emulatorDir() { return emulatorDir; }
    public String dataDir() { return dataDir; }
    public String configsDir() { return configsDir; }
    public String profilesDir() { return profilesDir; }
    public String appDir() { return appDir; }
    public String fsInternalDir() { return fsInternalDir; }
    public String fsExternalDir() { return fsExternalDir; }
    public String appConfigDir() { return appConfigDir; }

    private static String requireProfileId(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("profileId must contain 1–64 safe identifier characters");
        }
        return value;
    }

    private static String requireAbsolutePath(String label, File value) {
        if (value == null || !value.isAbsolute()) {
            throw new IllegalArgumentException(label + " must be an absolute path");
        }
        return value.getAbsolutePath();
    }
}
