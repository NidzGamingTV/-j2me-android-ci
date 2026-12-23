package ru.playsoftware.j2meloader.sessions;

/**
 * Class-loading policy for a profile worker.
 *
 * Android/framework, Java platform, AndroidX, the RoleDeck host and manifest
 * component types remain parent-loaded. Every other class is tried from the
 * worker path first (game DEX, then engine APK), which is required because a
 * converted game's package name is not known when the worker is created.
 *
 * Host/UI classes in ru.playsoftware.j2meloader.* remain parent-loaded, except
 * Config and its nested implementation types. Each worker defines its own
 * Config copy so mutable directory state and SharedPreferences listeners are
 * not shared with the host or another worker. Android components and services
 * remain parent-loaded to preserve manifest class identity.
 */
public final class SessionWorkerClassLoaderPolicy {
    private static final String[] PARENT_FIRST = {
        "android.",
        "androidx.",
        "dalvik.",
        "java.",
        "kotlin.",
        "kotlinx.",
        "com.android.",
        "com.google.",
        "org.apache.",
        "org.json.",
        "org.w3c.",
        "org.xml.",
        "org.xmlpull.",
        "javax.crypto.",
        "javax.net.",
        "javax.security.",
        "javax.sql.",
        "ru.playsoftware.j2meloader."
    };

    private static final String[] CHILD_FIRST_RUNTIME = {
        "javax.microedition.",
        "javax.bluetooth.",
        "javax.obex.",
        "javax.wireless.messaging.",
        "org.microemu.",
        "com.nokia.",
        "com.siemens.",
        "com.vodafone.",
        "ru.woesss."
    };

    private SessionWorkerClassLoaderPolicy() { }

    public static boolean isParentFirst(String className) {
        return !isChildFirst(className);
    }

    /**
     * Returns true for engine/runtime classes that the nested game loader must
     * obtain from its exact SessionWorkerClassLoader parent. Game entry classes
     * remain child-first inside AppClassLoader.
     */
    public static boolean isWorkerRuntimeClass(String className) {
        if (className == null || className.isEmpty()) return false;
        if (isExactOrNested(className, "ru.playsoftware.j2meloader.config.Config")) {
            return true;
        }
        for (String prefix : CHILD_FIRST_RUNTIME) {
            if (className.startsWith(prefix)) return true;
        }
        return false;
    }

    public static boolean isChildFirst(String className) {
        if (className == null || className.isEmpty()) return false;
        if (isAlwaysParentLoaded(className)) return false;

        // Known J2ME and vendor APIs contain mutable runtime state and must be
        // defined separately by each worker's DexClassLoader.
        for (String prefix : CHILD_FIRST_RUNTIME) {
            if (className.startsWith(prefix)) return true;
        }

        // Game classes can use any package (including the default package).
        // Try the worker DEX/APK path first, then SessionWorkerClassLoader
        // falls back to the parent when the class is not present there.
        return true;
    }

    private static boolean isAlwaysParentLoaded(String className) {
        // Manifest-declared Android components and host/OS APIs must keep the
        // application's class identity. MicroActivity is the host Activity,
        // not a worker-loaded MIDlet class.
        if (isExactOrNested(className, "javax.microedition.shell.MicroActivity")
            || isExactOrNested(className,
                "com.nokia.mid.ui.NotificationBroadcastReceiver")) {
            return true;
        }

        // Config owns mutable static directory paths and a preference listener.
        // Give each worker its own Config class while keeping ConfigActivity,
        // MainActivity, services and every other host/UI class parent-loaded.
        if (isExactOrNested(className, "ru.playsoftware.j2meloader.config.Config")) {
            return false;
        }

        // Java SE javax APIs stay parent-loaded through the explicit prefixes
        // in PARENT_FIRST. J2ME optional APIs (Bluetooth, OBEX, WMA, MIDP) are
        // worker-loaded so their static state is not shared across profiles.
        for (String prefix : PARENT_FIRST) {
            if (className.startsWith(prefix)) return true;
        }
        return false;
    }

    /**
     * Selects the parent for the per-game AppClassLoader created inside MicroLoader.
     * In worker mode it must delegate to the exact profile SessionWorkerClassLoader;
     * in the legacy RoleSlot mode it preserves the Activity's original loader.
     */
    public static ClassLoader nestedAppClassLoaderParent(
            boolean workerMode, ClassLoader legacyParent, ClassLoader workerRuntimeLoader) {
        ClassLoader selected = workerMode ? workerRuntimeLoader : legacyParent;
        if (selected == null) {
            throw new IllegalArgumentException(workerMode
                ? "worker runtime ClassLoader is required"
                : "legacy Activity ClassLoader is required");
        }
        return selected;
    }

    private static boolean isExactOrNested(String className, String hostType) {
        return className.equals(hostType) || className.startsWith(hostType + "$");
    }
}
