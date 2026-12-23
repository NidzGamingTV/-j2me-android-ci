package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertThrows;

import java.io.File;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.URI;
import java.io.IOException;

import org.junit.Test;

public final class SessionNetworkProxyTest {
    private static SessionRuntimeContext context(String mode, String host, int port) {
        File root = new File("/roledeck/proxy-test");
        return new SessionRuntimeContext("proxy-test", root, new File(root, "data"),
            new File(root, "configs"), new File(root, "profiles"),
            new File(root, "converted"), new File(root, "fs/c"),
            new File(root, "fs/e"), new File(root, "config/game"),
            mode, host, port, 0, false);
    }

    @Test public void directModeNeverSetsGlobalProxyState() {
        Proxy proxy = SessionNetworkProxy.proxyFor(
            context("DIRECT", "", 0), URI.create("https://example.com/game"));
        assertSame(Proxy.NO_PROXY, proxy);
    }

    @Test public void httpAndSocksAreSessionScopedProxyValues() {
        Proxy http = SessionNetworkProxy.proxyFor(
            context("HTTP", "proxy.example", 8080), URI.create("http://game.example/"));
        Proxy socks = SessionNetworkProxy.proxyFor(
            context("SOCKS", "proxy.example", 1080), URI.create("https://game.example/"));

        assertEquals(Proxy.Type.HTTP, http.type());
        assertEquals(Proxy.Type.SOCKS, socks.type());
        assertEquals(InetSocketAddress.createUnresolved("proxy.example", 8080), http.address());
        assertEquals(InetSocketAddress.createUnresolved("proxy.example", 1080), socks.address());
    }

    @Test public void loopbackAndLocalDomainsBypassProxy() {
        SessionRuntimeContext context = context("SOCKS", "proxy.example", 1080);
        assertSame(Proxy.NO_PROXY,
            SessionNetworkProxy.proxyFor(context, URI.create("http://localhost/test")));
        assertSame(Proxy.NO_PROXY,
            SessionNetworkProxy.proxyFor(context, URI.create("http://127.0.0.1/test")));
        assertSame(Proxy.NO_PROXY,
            SessionNetworkProxy.proxyFor(context, URI.create("http://host.local/test")));
    }

    @Test public void scopedContextDoesNotChangeAnotherThreadOrGlobalSelector() throws Exception {
        SessionRuntimeContext http = context("HTTP", "proxy-a.example", 8080);
        try (SessionRuntimeScope.Scope ignored = SessionRuntimeScope.enter(http)) {
            assertEquals(Proxy.Type.HTTP,
                SessionNetworkProxy.proxyForCurrentSession(URI.create("https://example.com")).type());
        }
        assertSame(Proxy.NO_PROXY,
            SessionNetworkProxy.proxyForCurrentSession(URI.create("https://example.com")));
    }

    @Test public void datagramRoutesFailClosedWhenProxyIsConfigured() throws Exception {
        SessionRuntimeContext socks = context("SOCKS", "proxy.example", 1080);
        try (SessionRuntimeScope.Scope ignored = SessionRuntimeScope.enter(socks)) {
            assertThrows(IOException.class, SessionNetworkProxy::requireDatagramDirect);
        }
        SessionNetworkProxy.requireDatagramDirect();
    }

    @Test public void httpProxyCannotSilentlyBypassForRawTcpSockets() throws Exception {
        SessionRuntimeContext http = context("HTTP", "proxy.example", 8080);
        try (SessionRuntimeScope.Scope ignored = SessionRuntimeScope.enter(http)) {
            assertThrows(IOException.class, () -> SessionNetworkProxy.openSocket("game.example", 5222));
        }
    }
}
