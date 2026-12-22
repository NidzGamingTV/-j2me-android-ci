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
    private final String networkMode;
    private final String proxyHost;
    private final int proxyPort;
    private final int maxFps;
    private final boolean backgroundAllowed;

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
        this(profileId, emulatorDir, dataDir, configsDir, profilesDir, appDir,
            fsInternalDir, fsExternalDir, appConfigDir, "DIRECT", "", 0, 0, false);
    }

    public SessionRuntimeContext(
            String profileId,
            File emulatorDir,
            File dataDir,
            File configsDir,
            File profilesDir,
            File appDir,
            File fsInternalDir,
            File fsExternalDir,
            File appConfigDir,
            String networkMode,
            String proxyHost,
            int proxyPort,
            int maxFps,
            boolean backgroundAllowed) {
        this.profileId = requireProfileId(profileId);
        this.emulatorDir = requireAbsolutePath("emulatorDir", emulatorDir);
        this.dataDir = requireAbsolutePath("dataDir", dataDir);
        this.configsDir = requireAbsolutePath("configsDir", configsDir);
        this.profilesDir = requireAbsolutePath("profilesDir", profilesDir);
        this.appDir = requireAbsolutePath("appDir", appDir);
        this.fsInternalDir = requireAbsolutePath("fsInternalDir", fsInternalDir);
        this.fsExternalDir = requireAbsolutePath("fsExternalDir", fsExternalDir);
        this.appConfigDir = requireAbsolutePath("appConfigDir", appConfigDir);
        this.networkMode = normalizeNetworkMode(networkMode);
        this.proxyHost = normalizeProxyHost(proxyHost);
        this.proxyPort = proxyPort;
        if (!"DIRECT".equals(this.networkMode)
                && (this.proxyHost.isEmpty() || proxyPort < 1 || proxyPort > 65535)) {
            throw new IllegalArgumentException("HTTP/SOCKS proxy requires a host and port 1–65535");
        }
        if (maxFps < 0 || maxFps > 240) {
            throw new IllegalArgumentException("maxFps must be between 0 and 240; zero inherits game settings");
        }
        this.maxFps = maxFps;
        this.backgroundAllowed = backgroundAllowed;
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
    public String networkMode() { return networkMode; }
    public String proxyHost() { return proxyHost; }
    public int proxyPort() { return proxyPort; }
    public int maxFps() { return maxFps; }
    public boolean backgroundAllowed() { return backgroundAllowed; }

    private static String normalizeNetworkMode(String value) {
        String mode = value == null ? "DIRECT" : value.trim().toUpperCase(java.util.Locale.ROOT);
        if (!"DIRECT".equals(mode) && !"HTTP".equals(mode) && !"SOCKS".equals(mode)) {
            throw new IllegalArgumentException("networkMode must be DIRECT, HTTP or SOCKS");
        }
        return mode;
    }

    private static String normalizeProxyHost(String value) {
        String host = value == null ? "" : value.trim();
        if (host.length() > 253 || host.indexOf('@') >= 0 || host.contains("://")
                || !host.matches("[A-Za-z0-9._:-]*")
                || host.startsWith(".") || host.endsWith(".") || host.contains("..")) {
            throw new IllegalArgumentException("proxyHost must be a hostname or IP without credentials or scheme");
        }
        return host;
    }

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
