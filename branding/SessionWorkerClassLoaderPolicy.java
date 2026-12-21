package ru.playsoftware.j2meloader.sessions;

/**
 * Narrow class-loading policy for an isolated profile runtime.
 *
 * Android framework/AndroidX, the host application and the worker bridge stay
 * parent-loaded. Mutable J2ME/MIDP APIs and vendor APIs are child-loaded from
 * the engine APK plus the selected game's converted DEX.
 */
public final class SessionWorkerClassLoaderPolicy {
    private static final String[] CHILD_FIRST = {
        "javax.microedition.",
        "org.microemu.",
        "com.nokia.",
        "com.siemens.",
        "com.vodafone."
    };

    private SessionWorkerClassLoaderPolicy() { }

    public static boolean isParentFirst(String className) {
        return !isChildFirst(className);
    }

    public static boolean isChildFirst(String className) {
        if (className == null || className.isEmpty()) return false;
        if (className.startsWith("android.")
            || className.startsWith("androidx.")
            || className.startsWith("dalvik.")
            || className.startsWith("java.")
            || className.startsWith("kotlin.")
            || className.startsWith("kotlinx.")
            || className.startsWith("com.google.android.")
            || className.startsWith("ru.playsoftware.j2meloader.")
            || className.equals("javax.microedition.shell.MicroActivity")) {
            return false;
        }
        for (String prefix : CHILD_FIRST) {
            if (className.startsWith(prefix)) return true;
        }
        // Unknown classes are parent-loaded by default. Only the J2ME/MIDP and
        // known vendor API namespaces cross the worker class-loader boundary.
        return false;
    }
}
