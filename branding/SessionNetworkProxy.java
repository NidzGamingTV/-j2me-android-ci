package ru.playsoftware.j2meloader.sessions;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.Socket;
import java.net.URI;
import java.net.URL;
import java.net.URLConnection;

/**
 * Applies only the proxy belonging to the currently bound SessionRuntimeContext.
 * It deliberately does not mutate JVM-wide ProxySelector or System properties.
 */
public final class SessionNetworkProxy {
    private SessionNetworkProxy() { }

    public static Proxy proxyForCurrentSession(URI uri) {
        return proxyFor(SessionRuntimeScope.current(), uri);
    }

    public static Proxy proxyFor(SessionRuntimeContext context, URI uri) {
        if (context == null || uri == null || isBypassedHost(uri.getHost())
                || "DIRECT".equals(context.networkMode())) {
            return Proxy.NO_PROXY;
        }
        Proxy.Type type = "HTTP".equals(context.networkMode())
                ? Proxy.Type.HTTP : Proxy.Type.SOCKS;
        return new Proxy(type, InetSocketAddress.createUnresolved(
            context.proxyHost(), context.proxyPort()));
    }

    public static URLConnection openConnection(URL url) throws IOException {
        if (url == null) throw new IllegalArgumentException("URL is null");
        URI uri;
        try {
            uri = url.toURI();
        } catch (java.net.URISyntaxException failure) {
            throw new IOException("Invalid J2ME network URL", failure);
        }
        Proxy proxy = proxyForCurrentSession(uri);
        return proxy == Proxy.NO_PROXY ? url.openConnection() : url.openConnection(proxy);
    }

    /**
     * Raw TCP sockets support DIRECT and SOCKS. HTTP CONNECT is not silently
     * emulated here; callers receive an explicit failure instead of bypassing.
     */
    public static Socket openSocket(String host, int port) throws IOException {
        SessionRuntimeContext context = SessionRuntimeScope.current();
        if (context == null || "DIRECT".equals(context.networkMode())
                || isBypassedHost(host)) {
            return new Socket(host, port);
        }
        if ("HTTP".equals(context.networkMode())) {
            throw new IOException(
                "HTTP proxy mode supports HTTP/HTTPS connections only; raw socket traffic is blocked");
        }
        Socket socket = new Socket(new Proxy(Proxy.Type.SOCKS,
            InetSocketAddress.createUnresolved(context.proxyHost(), context.proxyPort())));
        try {
            socket.connect(InetSocketAddress.createUnresolved(host, port), 15_000);
            return socket;
        } catch (IOException failure) {
            try { socket.close(); } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    /** Server sockets accept inbound connections and cannot be routed through an outbound proxy. */
    public static void requireServerSocketDirect() throws IOException {
        SessionRuntimeContext context = SessionRuntimeScope.current();
        if (context != null && !"DIRECT".equals(context.networkMode())) {
            throw new IOException("Server sockets are unavailable while a per-session proxy is configured");
        }
    }

    /** UDP has no transparent HTTP/SOCKS routing in the current worker runtime. */
    public static void requireDatagramDirect() throws IOException {
        SessionRuntimeContext context = SessionRuntimeScope.current();
        if (context != null && !"DIRECT".equals(context.networkMode())) {
            throw new IOException(
                "Datagram/UDP connections are blocked while a per-session proxy is configured");
        }
    }

    private static boolean isBypassedHost(String host) {
        if (host == null || host.isEmpty()) return true;
        String value = host.toLowerCase(java.util.Locale.ROOT);
        return "localhost".equals(value) || value.endsWith(".localhost")
            || value.endsWith(".local") || "127.0.0.1".equals(value)
            || "::1".equals(value) || "[::1]".equals(value);
    }
}
