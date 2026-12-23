package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionTaskSwitcherPolicyTest {
    private static final String PACKAGE = "com.nidzgamingtv.roledeck";

    @Test public void profileOneRootIsFoundFromAnotherVisibleProfile() {
        assertTrue(SessionTaskSwitcherPolicy.matchesLaneTask(
            PACKAGE, "javax.microedition.shell.RoleSlot1Activity",
            PACKAGE, "javax.microedition.shell.RoleSlot1Activity"));
    }

    @Test public void sharedMainActivityRootIsNotMistakenForProfileOneTask() {
        assertFalse(SessionTaskSwitcherPolicy.matchesLaneTask(
            PACKAGE, "javax.microedition.shell.RoleSlot1Activity",
            PACKAGE, "ru.playsoftware.j2meloader.MainActivity"));
    }

    @Test public void profileTwoRootIsNotMistakenForProfileOneTask() {
        assertFalse(SessionTaskSwitcherPolicy.matchesLaneTask(
            PACKAGE, "javax.microedition.shell.RoleSlot1Activity",
            PACKAGE, "javax.microedition.shell.RoleSlot2Activity"));
    }

    @Test public void foreignPackageCannotMatchProfileOneTask() {
        assertFalse(SessionTaskSwitcherPolicy.matchesLaneTask(
            PACKAGE, "javax.microedition.shell.RoleSlot1Activity",
            "com.example.other", "javax.microedition.shell.RoleSlot1Activity"));
    }

    @Test public void laneSwitchAlwaysTargetsTheSelectedAffinity() {
        assertTrue(SessionTaskSwitcherPolicy.mustUseNewTaskForLaneSwitch());
    }
}
