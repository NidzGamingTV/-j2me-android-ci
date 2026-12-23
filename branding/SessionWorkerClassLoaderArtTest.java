package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.pm.ApplicationInfo;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.File;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNotSame;
import static org.junit.Assert.assertSame;

/**
 * Runs on Android ART, not on the host JVM. It verifies child-loaded engine
 * classes, independent worker Config identities, and the unchanged parent
 * Config used by host/UI activities.
 */
@RunWith(AndroidJUnit4.class)
public final class SessionWorkerClassLoaderArtTest {
    @Test
    public void mutableMidpRuntimeClassesHaveDistinctWorkerIdentity() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        ApplicationInfo app = context.getApplicationInfo();
        assertNotNull(app.sourceDir);

        File installedApk = new File(app.sourceDir);
        File optimizedRoot = new File(context.getCodeCacheDir(), "roledeck-worker-art-tests");
        File optimizedA = new File(optimizedRoot, "worker-a");
        File optimizedB = new File(optimizedRoot, "worker-b");

        ClassLoader parent = SessionWorkerClassLoader.class.getClassLoader();
        File nativeA = SessionNativeLibraryStore.prepare(
            context, context.getCodeCacheDir(), "art-worker-a", "art-instance-a");
        File nativeB = SessionNativeLibraryStore.prepare(
            context, context.getCodeCacheDir(), "art-worker-b", "art-instance-b");
        assertNotEquals(nativeA.getCanonicalPath(), nativeB.getCanonicalPath());
        SessionWorkerClassLoader workerA = SessionWorkerClassLoader.forProfile(
            context, installedApk, optimizedA, nativeA, parent, "art-worker-a");
        SessionWorkerClassLoader workerB = SessionWorkerClassLoader.forProfile(
            context, installedApk, optimizedB, nativeB, parent, "art-worker-b");

        Class<?> displayA = Class.forName("javax.microedition.lcdui.Display", false, workerA);
        Class<?> displayB = Class.forName("javax.microedition.lcdui.Display", false, workerB);
        Class<?> contextA = Class.forName("javax.microedition.util.ContextHolder", false, workerA);
        Class<?> contextB = Class.forName("javax.microedition.util.ContextHolder", false, workerB);

        assertNotSame(displayA, displayB);
        assertSame(workerA, displayA.getClassLoader());
        assertSame(workerB, displayB.getClassLoader());
        assertNotSame(contextA, contextB);
        assertSame(workerA, contextA.getClassLoader());
        assertSame(workerB, contextB.getClassLoader());

        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.shell.MidletThread");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.shell.MicroLoader");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.shell.AppClassLoader");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.lcdui.Canvas");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.lcdui.Canvas$SoftBar");
        assertDistinctWorkerClass(workerA, workerB,
            "javax.microedition.lcdui.overlay.OverlayView");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.shell.MidletSystem");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.rms.RecordStore");
        assertDistinctWorkerClass(workerA, workerB,
            "javax.microedition.rms.impl.AndroidRecordStoreManager");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.m3g.Graphics3D");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.m3g.Interface");
        assertDistinctWorkerClass(workerA, workerB, "javax.microedition.media.Manager");
        assertDistinctWorkerClass(workerA, workerB, "ru.woesss.j2me.mmapi.synth.SynthPlayer");
        assertDistinctWorkerClass(workerA, workerB, "ru.woesss.j2me.mmapi.synth.tsf.LibTSF");
        assertDistinctWorkerClass(workerA, workerB, "ru.woesss.j2me.mmapi.synth.eas.LibEAS");
    }

    private static void assertDistinctWorkerClass(
            SessionWorkerClassLoader workerA,
            SessionWorkerClassLoader workerB,
            String className) throws Exception {
        Class<?> typeA = Class.forName(className, false, workerA);
        Class<?> typeB = Class.forName(className, false, workerB);
        assertNotSame(typeA, typeB);
        assertSame(workerA, typeA.getClassLoader());
        assertSame(workerB, typeB.getClassLoader());
    }

    @Test
    public void engineConfigHasWorkerLocalIdentityAndSeparateHostCopy() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        ApplicationInfo app = context.getApplicationInfo();
        File installedApk = new File(app.sourceDir);
        File optimizedRoot = new File(context.getCodeCacheDir(), "roledeck-worker-art-tests-config");
        ClassLoader parent = SessionWorkerClassLoader.class.getClassLoader();

        File nativeA = SessionNativeLibraryStore.prepare(
            context, context.getCodeCacheDir(),
            "config-worker-a", "config-instance-a");
        File nativeB = SessionNativeLibraryStore.prepare(
            context, context.getCodeCacheDir(),
            "config-worker-b", "config-instance-b");
        SessionWorkerClassLoader workerA = SessionWorkerClassLoader.forProfile(
            context, installedApk, new File(optimizedRoot, "worker-a"), nativeA, parent, "config-worker-a");
        SessionWorkerClassLoader workerB = SessionWorkerClassLoader.forProfile(
            context, installedApk, new File(optimizedRoot, "worker-b"), nativeB, parent, "config-worker-b");

        Class<?> configA = Class.forName(
            "ru.playsoftware.j2meloader.config.Config", false, workerA);
        Class<?> configB = Class.forName(
            "ru.playsoftware.j2meloader.config.Config", false, workerB);

        assertNotSame("each worker must define its own mutable Config class", configA, configB);
        assertSame(workerA, configA.getClassLoader());
        assertSame(workerB, configB.getClassLoader());

        Class<?> hostConfig = Class.forName(
            "ru.playsoftware.j2meloader.config.Config", false, parent);
        assertSame(parent, hostConfig.getClassLoader());
        assertNotSame("worker Config must not replace the host Config", hostConfig, configA);
        assertNotSame("workers must not share the same Config class", configA, configB);
    }
}
