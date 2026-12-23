package javax.microedition.shell;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;

import java.util.Properties;

import org.junit.Test;

public final class SessionSystemPropertiesTest {
    @Test public void profilesHaveIndependentPropertySnapshots() {
        Properties platform = new Properties();
        platform.setProperty("java.vendor", "test-vm");

        SessionSystemProperties first = new SessionSystemProperties(platform);
        SessionSystemProperties second = new SessionSystemProperties(platform);

        assertEquals("test-vm", first.getProperty("java.vendor"));
        assertEquals("test-vm", second.getProperty("java.vendor"));
        assertNull(first.setProperty("roledeck.profile", "profile-one"));
        assertNull(second.setProperty("roledeck.profile", "profile-two"));
        assertEquals("profile-one", first.getProperty("roledeck.profile"));
        assertEquals("profile-two", second.getProperty("roledeck.profile"));
        assertNull(platform.getProperty("roledeck.profile"));
    }

    @Test public void systemPropertyApiSupportsDefaultsClearingAndLiveProperties() {
        Properties platform = new Properties();
        platform.setProperty("platform.default", "base");
        SessionSystemProperties store = new SessionSystemProperties(platform);

        assertEquals("fallback", store.getProperty("missing", "fallback"));
        assertNull(store.setProperty("example.key", "one"));
        assertEquals("one", store.setProperty("example.key", "two"));
        assertEquals("two", store.getProperty("example.key"));
        assertEquals("two", store.clearProperty("example.key"));
        assertNull(store.getProperty("example.key"));

        Properties live = store.getProperties();
        live.setProperty("written.through.properties", "yes");
        assertEquals("yes", store.getProperty("written.through.properties"));
        assertSame(live, store.getProperties());

        Properties replacement = new Properties();
        replacement.setProperty("replacement.key", "replacement");
        store.setProperties(replacement);
        assertSame(replacement, store.getProperties());
        assertEquals("replacement", store.getProperty("replacement.key"));
        store.setProperties(null);
        assertEquals("base", store.getProperty("platform.default"));
        assertNull(store.getProperty("replacement.key"));
    }
}
