package ru.playsoftware.j2meloader.sessions;

/** Pure task-identity rules for deterministic RoleDeck profile switching. */
public final class SessionTaskSwitcherPolicy {
    private SessionTaskSwitcherPolicy() { }

    /**
     * A lane task is identified by its package and RoleSlot root, not by the
     * currently visible/top Activity. Every lane has a dedicated task root.
     */
    public static boolean matchesLaneTask(String expectedPackage,
                                          String expectedRootClass,
                                          String actualPackage,
                                          String actualRootClass) {
        return expectedPackage != null && !expectedPackage.isEmpty()
            && expectedRootClass != null && !expectedRootClass.isEmpty()
            && expectedPackage.equals(actualPackage)
            && expectedRootClass.equals(actualRootClass);
    }

    /** A caller in another lane must always resolve the selected task affinity. */
    public static boolean mustUseNewTaskForLaneSwitch() {
        return true;
    }
}
