package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionWorkerClassLoaderPolicyTest {
    @Test public void androidAndHostTypesRemainParentLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("android.view.View"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("androidx.appcompat.widget.Toolbar"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("java.lang.String"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("kotlin.Unit"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("com.google.android.play.core.SomeApi"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.sessions.SessionWorker"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.sessions.SessionWorkerBridge"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.sessions.SessionWorkerHandle"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.SessionWorkerLifecycle"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.MainActivity"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "javax.microedition.shell.MicroActivity"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "javax.microedition.shell.MicroActivity$HostCallback"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "com.nokia.mid.ui.NotificationBroadcastReceiver"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("org.json.JSONObject"));

        assertFalse(SessionWorkerClassLoaderPolicy.isChildFirst("android.view.View"));
        assertFalse(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.MicroActivity"));
    }

    @Test public void mutableJ2meRuntimeTypesAreWorkerLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.microedition.midlet.MIDlet"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.microedition.lcdui.Display"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.MidletThread"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.RoleDeckWorkerEntrypoint"));
        assertFalse(SessionWorkerClassLoaderPolicy.isParentFirst(
            "javax.microedition.shell.RoleDeckWorkerEntrypoint"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.rms.RecordStore"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.rms.impl.AndroidRecordStoreManager"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.AppClassLoader"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.MicroLoader"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.MidletSystem"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.SessionSystemProperties"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.shell.SessionSystemProperties"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "javax.microedition.midlet.MIDlet"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "org.microemu.microedition.ImplFactory"));
    }

    @Test public void vendorApiTypesAreWorkerLoadedExceptManifestComponents() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.nokia.mid.ui.FullCanvas"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.siemens.mp.game.Light"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.vodafone.v10.graphics.Sprite"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "com.nokia.mid.ui.NotificationBroadcastReceiver"));
    }

    @Test public void arbitraryGamePackageNamesAreWorkerLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.example.game.Main"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("net.example.game.Main"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("org.example.game.Main"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("GameMain"));

        assertFalse(SessionWorkerClassLoaderPolicy.isParentFirst("com.example.game.Main"));
        assertFalse(SessionWorkerClassLoaderPolicy.isParentFirst("net.example.game.Main"));
    }

    @Test public void j2meOptionalApisOutsideMidpNamespaceAreWorkerLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.bluetooth.LocalDevice"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.bluetooth.DiscoveryAgent"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.obex.ClientSession"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.wireless.messaging.Message"));
    }

    @Test public void javaSeOptionalApisRemainParentLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("javax.net.ssl.SSLSocket"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("javax.crypto.Cipher"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("javax.sql.DataSource"));
    }

    @Test public void nestedAppClassLoaderUsesWorkerRuntimeLoaderInWorkerMode() {
        ClassLoader host = new ClassLoader() { };
        ClassLoader worker = new ClassLoader(host) { };
        ClassLoader selected = SessionWorkerClassLoaderPolicy.nestedAppClassLoaderParent(
            true, host, worker);
        assertTrue(selected == worker);
    }

    @Test public void nestedAppClassLoaderPreservesLegacyParentOutsideWorkerMode() {
        ClassLoader host = new ClassLoader() { };
        ClassLoader unusedWorker = new ClassLoader(host) { };
        ClassLoader selected = SessionWorkerClassLoaderPolicy.nestedAppClassLoaderParent(
            false, host, unusedWorker);
        assertTrue(selected == host);
    }

    @Test public void nestedAppClassLoaderRejectsMissingWorkerParent() {
        boolean rejected = false;
        try {
            SessionWorkerClassLoaderPolicy.nestedAppClassLoaderParent(true, new ClassLoader() { }, null);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        assertTrue(rejected);
    }

    @Test public void mutableEngineConfigIsWorkerLoadedButHostUiRemainsParentLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "ru.playsoftware.j2meloader.config.Config"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst(
            "ru.playsoftware.j2meloader.config.Config$PreferenceListener"));
        assertFalse(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.config.Config"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.config.ConfigActivity"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.MainActivity"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst(
            "ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService"));
    }
    @Test public void nestedGameLoaderDelegatesEngineRuntimeClassesToWorkerParent() {
        assertTrue(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "javax.microedition.lcdui.Canvas"));
        assertTrue(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "javax.microedition.lcdui.Canvas$SoftBar"));
        assertTrue(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "javax.microedition.lcdui.overlay.OverlayView"));
        assertTrue(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "org.microemu.microedition.ImplFactory"));
        assertTrue(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "ru.woesss.j2me.mmapi.synth.SynthPlayer"));
        assertTrue(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "ru.playsoftware.j2meloader.config.Config"));

        assertFalse(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass(
            "com.example.game.Main"));
        assertFalse(SessionWorkerClassLoaderPolicy.isWorkerRuntimeClass("GameMain"));
    }
}

