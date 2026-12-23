package ru.playsoftware.j2meloader.sessions;

import android.content.Context;

import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.Collections;
import java.util.List;

import org.json.JSONException;
import org.json.JSONObject;

/** Per-profile network and manual macro settings stored with the saved profile record. */
public final class RoleDeckProfileOptions {
    public final String networkMode;
    public final String proxyHost;
    public final int proxyPort;
    public final String macroKeys;
    public final int macroDelayMs;

    private RoleDeckProfileOptions(String mode, String host, int port, String keys, int delay) {
        networkMode = ProfileOptionsPolicy.normalizeNetworkMode(mode);
        proxyHost = ProfileOptionsPolicy.normalizeProxyHost(host);
        if (!ProfileOptionsPolicy.isValidProxy(networkMode, proxyHost, port)) {
            throw new IllegalArgumentException("Proxy host and port do not match the selected network mode.");
        }
        proxyPort = port;
        macroKeys = ProfileOptionsPolicy.normalizeMacro(keys);
        macroDelayMs = ProfileOptionsPolicy.normalizeMacroDelay(delay);
    }

    public static RoleDeckProfileOptions create(String mode, String host, int port,
            String keys, int delay) {
        return new RoleDeckProfileOptions(mode, host, port, keys, delay);
    }

    public static RoleDeckProfileOptions defaults() {
        return new RoleDeckProfileOptions("DIRECT", "", 0, "", 120);
    }

    public static RoleDeckProfileOptions fromJson(String json) {
        if (json == null || json.trim().isEmpty()) return defaults();
        try {
            JSONObject value = new JSONObject(json);
            return create(value.optString("networkMode", "DIRECT"),
                value.optString("proxyHost", ""),
                value.optInt("proxyPort", 0),
                value.optString("macroKeys", ""),
                value.optInt("macroDelayMs", 120));
        } catch (Exception ignored) {
            return defaults();
        }
    }

    public String toJson() {
        JSONObject value = new JSONObject();
        try {
            value.put("networkMode", networkMode);
            value.put("proxyHost", proxyHost);
            value.put("proxyPort", proxyPort);
            value.put("macroKeys", macroKeys);
            value.put("macroDelayMs", macroDelayMs);
            return value.toString();
        } catch (JSONException e) {
            throw new IllegalStateException("Unable to encode profile options.", e);
        }
    }

    public static RoleDeckProfileOptions load(Context context, String profileId) {
        SessionAccountStore.Profile profile = SessionAccountStore.get(context, profileId);
        return profile == null ? defaults() : fromJson(profile.runtimeOptions);
    }

    /** Applies only inside the current :roleN process; Java HTTP/SOCKS connections use this selector. */
    public void applyNetworkProxy() {
        final Proxy selected;
        if ("HTTP".equals(networkMode)) {
            selected = new Proxy(Proxy.Type.HTTP,
                InetSocketAddress.createUnresolved(proxyHost, proxyPort));
        } else if ("SOCKS".equals(networkMode)) {
            selected = new Proxy(Proxy.Type.SOCKS,
                InetSocketAddress.createUnresolved(proxyHost, proxyPort));
        } else {
            selected = Proxy.NO_PROXY;
        }
        System.setProperty("java.net.useSystemProxies", "false");
        ProxySelector.setDefault(new ProxySelector() {
            @Override public List<Proxy> select(URI uri) {
                if (uri == null || bypassProxy(uri.getHost())) {
                    return Collections.singletonList(Proxy.NO_PROXY);
                }
                return Collections.singletonList(selected);
            }

            @Override public void connectFailed(URI uri, SocketAddress address,
                    java.io.IOException failure) {
                // A failed proxy connection is surfaced by the game's normal networking API.
            }
        });
    }

    private static boolean bypassProxy(String host) {
        if (host == null || host.isEmpty()) return true;
        String value = host.toLowerCase(java.util.Locale.ROOT);
        return "localhost".equals(value) || value.endsWith(".localhost")
            || value.endsWith(".local") || "127.0.0.1".equals(value)
            || "::1".equals(value);
    }
}
