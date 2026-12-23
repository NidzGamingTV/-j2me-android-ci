package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.util.Arrays;

import org.junit.Test;

public final class ProfileOptionsPolicyTest {
    @Test public void validatesDirectHttpAndSocksProxySettings() {
        assertTrue(ProfileOptionsPolicy.isValidProxy("DIRECT", "", 0));
        assertTrue(ProfileOptionsPolicy.isValidProxy("HTTP", "proxy.example.net", 8080));
        assertTrue(ProfileOptionsPolicy.isValidProxy("SOCKS", "127.0.0.1", 1080));
        assertFalse(ProfileOptionsPolicy.isValidProxy("HTTP", "", 8080));
        assertFalse(ProfileOptionsPolicy.isValidProxy("SOCKS", "host", 65536));
        assertFalse(ProfileOptionsPolicy.isValidProxy("HTTP", "user:pass@host", 8080));
        assertFalse(ProfileOptionsPolicy.isValidProxy("AUTO", "host", 8080));
    }

    @Test public void normalizesOnlyVisibleManualMacroKeys() {
        assertEquals("UP,FIRE,A,SOFT_LEFT,7",
            ProfileOptionsPolicy.normalizeMacro(" up, fire, a, soft_left, 7 "));
        assertEquals(Arrays.asList("UP", "FIRE", "A"),
            ProfileOptionsPolicy.parseMacro("UP,FIRE,A"));
        assertTrue(ProfileOptionsPolicy.parseMacro("").isEmpty());
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsUnknownMacroKeys() {
        ProfileOptionsPolicy.normalizeMacro("UP,LAUNCH_SCRIPT");
    }

    @Test(expected = IllegalArgumentException.class)
    public void capsMacroLength() {
        ProfileOptionsPolicy.normalizeMacro("UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP,UP");
    }

    @Test public void validatesMacroDelay() {
        assertEquals(120, ProfileOptionsPolicy.normalizeMacroDelay(120));
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsMacroDelayBelowSafeBound() {
        ProfileOptionsPolicy.normalizeMacroDelay(1);
    }
}
