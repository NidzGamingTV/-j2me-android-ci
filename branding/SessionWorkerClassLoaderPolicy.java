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
        if (className == null || className.isEmpty()) return true;
        return className.startsWith("java.")
            || className.startsWith("android.")
            || className.startsWith("androidx.")
            || className.startsWith("dalvik.")
            || className.startsWith("kotlin.")
            || className.startsWith("kotlinx.")
            || className.startsWith("com.google.android.")
            || className.startsWith("ru.playsoftware.j2meloader.")
            || className.equals("javax.microedition.shell.MicroActivity");
    }

    public static boolean isChildFirst(String className) {
        if (isParentFirst(className)) return false;
        for (String prefix : CHILD_FIRST) {
            if (className.startsWith(prefix)) return true;
        }
        return false;
    }
}
