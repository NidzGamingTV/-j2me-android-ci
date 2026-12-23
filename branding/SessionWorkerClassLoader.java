package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.pm.ApplicationInfo;

import dalvik.system.DexClassLoader;

import java.io.File;

/**
 * One isolated J2ME runtime class loader per live profile worker.
 *
 * The selected game's converted DEX is searched first, then the installed
 * engine APK. Android/framework/host classes are delegated to the parent.
 * This class is a Phase-1 primitive; the existing RoleSlot Activity is still
 * the active runtime until the host/worker bridge integration is complete.
 */
public final class SessionWorkerClassLoader extends DexClassLoader {
    public SessionWorkerClassLoader(File gameDex, File engineApk, File optimizedDirectory,
                                    String nativeLibraryPath, ClassLoader parent) {
        super(buildDexPath(gameDex, engineApk),
            prepareOptimizedDirectory(optimizedDirectory),
            nativeLibraryPath,
            requireParent(parent));
    }

    public static SessionWorkerClassLoader forProfile(Context context, File gameDex,
                                                       File optimizedDirectory,
                                                       ClassLoader parent) {
        if (context == null) throw new IllegalArgumentException("context is null");
        ApplicationInfo app = context.getApplicationInfo();
        if (app == null || app.sourceDir == null) {
            throw new IllegalStateException("installed RoleDeck APK path is unavailable");
        }
        return forProfile(context, gameDex, optimizedDirectory,
            new File(app.nativeLibraryDir), parent);
    }

    public static SessionWorkerClassLoader forProfile(Context context, File gameDex,
                                                       File optimizedDirectory,
                                                       File workerNativeLibraryDirectory,
                                                       ClassLoader parent) {
        if (context == null) throw new IllegalArgumentException("context is null");
        ApplicationInfo app = context.getApplicationInfo();
        if (app == null || app.sourceDir == null) {
            throw new IllegalStateException("installed RoleDeck APK path is unavailable");
        }
        if (workerNativeLibraryDirectory == null || !workerNativeLibraryDirectory.isDirectory()) {
            throw new IllegalArgumentException("worker-private native library directory is unavailable");
        }
        return new SessionWorkerClassLoader(
            gameDex,
            new File(app.sourceDir),
            optimizedDirectory,
            workerNativeLibraryDirectory.getAbsolutePath(),
            parent);
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
        // Android's platform ClassLoader API does not expose getClassLoadingLock
        // on every supported compile SDK; serialize worker class definition instead.
        synchronized (this) {
            Class<?> loaded = findLoadedClass(name);
            if (loaded != null) return loaded;

            Class<?> result;
            if (SessionWorkerClassLoaderPolicy.isParentFirst(name)) {
                result = super.loadClass(name, false);
            } else if (SessionWorkerClassLoaderPolicy.isChildFirst(name)) {
                try {
                    result = findClass(name);
                } catch (ClassNotFoundException missingFromWorkerPath) {
                    result = super.loadClass(name, false);
                }
            } else {
                result = super.loadClass(name, false);
            }

            if (resolve) resolveClass(result);
            return result;
        }
    }

    private static String buildDexPath(File gameDex, File engineApk) {
        if (gameDex == null || !gameDex.isFile()) {
            throw new IllegalArgumentException("converted game DEX does not exist");
        }
        if (engineApk == null || !engineApk.isFile()) {
            throw new IllegalArgumentException("installed engine APK does not exist");
        }
        // Preserve this order: the selected game's classes/resources take priority,
        // while J2ME engine classes are loaded from the installed application APK.
        return gameDex.getAbsolutePath() + File.pathSeparator + engineApk.getAbsolutePath();
    }

    private static String prepareOptimizedDirectory(File directory) {
        if (directory == null) throw new IllegalArgumentException("optimized directory is null");
        if (!directory.isDirectory() && !directory.mkdirs()) {
            throw new IllegalStateException("cannot create optimized directory: " + directory);
        }
        if (!directory.canWrite()) {
            throw new IllegalStateException("optimized directory is not writable: " + directory);
        }
        return directory.getAbsolutePath();
    }

    private static ClassLoader requireParent(ClassLoader parent) {
        if (parent == null) throw new IllegalArgumentException("parent class loader is null");
        return parent;
    }
}
