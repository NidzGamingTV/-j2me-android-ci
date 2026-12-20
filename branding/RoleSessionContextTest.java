package javax.microedition.shell;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class RoleSessionContextTest {
    @Test
    public void tabSwitchPauseSuppressionIsConsumedOnlyOnce() {
        RoleSessionContext.initialize("profile-alpha", 1);
        RoleSessionContext.preserveNextPauseForTabSwitch();

        assertTrue(RoleSessionContext.consumePauseForTabSwitch());
        assertFalse(RoleSessionContext.consumePauseForTabSwitch());
    }

    @Test
    public void newSessionContextClearsAnOldSwitchMarker() {
        RoleSessionContext.initialize("profile-alpha", 1);
        RoleSessionContext.preserveNextPauseForTabSwitch();

        RoleSessionContext.initialize("profile-beta", 2);

        assertFalse(RoleSessionContext.consumePauseForTabSwitch());
    }

    @Test
    public void ordinaryBackgroundingDoesNotSuppressPause() {
        RoleSessionContext.initialize("profile-alpha", 1);

        assertFalse(RoleSessionContext.consumePauseForTabSwitch());
    }

    @Test
    public void tabSwitchPreservationOnlyAppliesToProfileSessions() {
        RoleSessionContext.initialize(null, -1);
        RoleSessionContext.preserveNextPauseForTabSwitch();

        assertFalse(RoleSessionContext.consumePauseForTabSwitch());
    }
}
