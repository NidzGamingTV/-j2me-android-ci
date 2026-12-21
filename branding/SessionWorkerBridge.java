package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;
import android.view.View;
import android.view.View;

import java.io.File;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/**
 * Parent-loaded, Android-safe SPI between the manifest Activity and one
 * child-loaded J2ME runtime worker.
 *
 * No MIDlet, Displayable, Canvas, Display, ContextHolder or other worker-loaded
 * J2ME type may appear in this API. Android Views and platform callback values
 * are shared through the application's parent class loader.
 */
public final class SessionWorkerBridge {
    private SessionWorkerBridge() { }

    /** Host services exposed to a worker without exposing an Activity instance. */
    public interface Host {
        /** Returns the parent-loaded MicroActivity as its shared Android Context type. */
        default Context androidContext() { return null; }
        void updateTitle(String profileId, String title);
        void onRenderSurfaceChanged(String profileId, View surface);
        void reportFailure(String profileId, String message);
        void launchActivityForResult(String profileId, int requestCode, Intent intent);
        void requestPermissions(String profileId, int requestCode, String[] permissions);
        void onWorkerDestroyed(String profileId);
    }

    /** Implemented by a class defined by the profile's child ClassLoader. */
    public interface Worker {
        String profileId();

        /** Initialize this worker's private runtime. Must not start another Android Activity. */
        void initialize() throws Exception;

        /** Return only a parent-visible Android surface; never a MIDP Displayable/Canvas. */
        View renderSurface();

        /** Rendering visibility only; this must not pause/destroy the MIDlet. */
        void setRenderEnabled(boolean enabled);

        /** Host Activity visibility; tab switching must not be translated into MIDlet pause/destroy. */
        void onHostVisibilityChanged(boolean visible);

        /** Platform input is translated inside the child worker. */
        void dispatchKeyEvent(int action, int keyCode, int repeatCount, int metaState);
        void dispatchPointerEvent(int action, float x, float y, int pointerId,
                                  long eventTimeMillis);

        /** Android results are returned as platform-safe values only. */
        void onActivityResult(int requestCode, int resultCode, Intent data);
        void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults);

        boolean supportsBackgroundUpdates();
        void onBackgroundUpdate(long monotonicTimeMillis);

        /**
         * Destroy this worker's MIDlet/runtime and release only its own resources.
         * Implementations must never kill or exit the host Android process.
         */
        void stop();
    }

    /** Public no-argument factory implemented inside the worker class loader. */
    public interface Factory {
        Worker create(LaunchSpec spec, Host host) throws Exception;
    }

    /** Immutable launch inputs; every path is scoped to one saved profile. */
    public static final class LaunchSpec {
        private final String factoryClassName;
        private final String mainClassName;
        private final String gameDexPath;
        private final String optimizedDirectory;
        private final String nativeLibraryPath;
        private final SessionRuntimeContext runtimeContext;

        public LaunchSpec(String factoryClassName, String mainClassName,
                          String gameDexPath, String optimizedDirectory,
                          String nativeLibraryPath, SessionRuntimeContext runtimeContext) {
            this.factoryClassName = requireClassName("factoryClassName", factoryClassName);
            this.mainClassName = requireClassName("mainClassName", mainClassName);
            this.gameDexPath = requireAbsolutePath("gameDexPath", gameDexPath);
            this.optimizedDirectory = requireAbsolutePath("optimizedDirectory", optimizedDirectory);
            this.nativeLibraryPath = nativeLibraryPath == null || nativeLibraryPath.trim().isEmpty()
                ? null : requireAbsolutePath("nativeLibraryPath", nativeLibraryPath);
            if (runtimeContext == null) {
                throw new IllegalArgumentException("runtimeContext is null");
            }
            this.runtimeContext = runtimeContext;
        }

        public String factoryClassName() { return factoryClassName; }
        public String mainClassName() { return mainClassName; }
        public String gameDexPath() { return gameDexPath; }
        public String optimizedDirectory() { return optimizedDirectory; }
        public String nativeLibraryPath() { return nativeLibraryPath; }
        public SessionRuntimeContext runtimeContext() { return runtimeContext; }
        public String profileId() { return runtimeContext.profileId(); }

        private static String requireClassName(String label, String value) {
            if (value == null || !value.matches(
                    "[A-Za-z_$][A-Za-z0-9_$]*(\\.[A-Za-z_$][A-Za-z0-9_$]*)*")) {
                throw new IllegalArgumentException(label + " is not a valid class name");
            }
            return value;
        }

        private static String requireAbsolutePath(String label, String value) {
            if (value == null || value.trim().isEmpty() || !new File(value).isAbsolute()) {
                throw new IllegalArgumentException(label + " must be an absolute path");
            }
            return new File(value).getAbsolutePath();
        }
    }

    /**
     * Load and instantiate the worker factory from this exact child loader.
     * The factory and worker implementation must not silently resolve from the
     * host loader, otherwise their mutable static runtime state would be shared.
     */
    public static SessionWorkerHandle createWorker(
            ClassLoader workerClassLoader, LaunchSpec spec, Host host) throws Exception {
        if (workerClassLoader == null) {
            throw new IllegalArgumentException("workerClassLoader is null");
        }
        if (spec == null) throw new IllegalArgumentException("launch spec is null");
        if (host == null) throw new IllegalArgumentException("host bridge is null");

        Class<?> factoryType = Class.forName(
            spec.factoryClassName(), true, workerClassLoader);
        if (factoryType.getClassLoader() != workerClassLoader) {
            throw new IllegalStateException(
                "worker factory was not defined by the profile ClassLoader");
        }
        if (!Factory.class.isAssignableFrom(factoryType)) {
            throw new IllegalStateException(
                "worker factory does not implement the parent-loaded SessionWorkerBridge.Factory");
        }

        Constructor<?> constructor = factoryType.getConstructor();
        Factory factory = (Factory) constructor.newInstance();
        Worker worker = factory.create(spec, host);
        if (worker == null) throw new IllegalStateException("worker factory returned null");
        if (worker.getClass().getClassLoader() != workerClassLoader) {
            throw new IllegalStateException(
                "worker implementation was not defined by the profile ClassLoader");
        }
        if (!spec.profileId().equals(worker.profileId())) {
            throw new IllegalStateException(
                "worker profile ID does not match its immutable launch context");
        }

        // This helper is itself child-loaded so each worker has its own
        // lifecycle bit and callback target, independent of parent statics.
        Class<?> lifecycleType = Class.forName(
            "javax.microedition.shell.SessionWorkerLifecycle", true, workerClassLoader);
        if (lifecycleType.getClassLoader() != workerClassLoader) {
            throw new IllegalStateException(
                "worker lifecycle state was not defined by the profile ClassLoader");
        }
        Method bind = lifecycleType.getMethod("bind", String.class, Host.class);
        bind.invoke(null, spec.profileId(), host);
        return new SessionWorkerHandle(spec.runtimeContext(), worker);
    }
}
