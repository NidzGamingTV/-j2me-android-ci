package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionWorkerClassLoaderPolicyTest {
    @Test public void androidAndHostTypesRemainParentLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("android.view.View"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("androidx.appcompat.widget.Toolbar"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("ru.playsoftware.j2meloader.sessions.SessionWorker"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("javax.microedition.shell.MicroActivity"));
        assertFalse(SessionWorkerClassLoaderPolicy.isChildFirst("android.view.View"));
    }

    @Test public void mutableJ2meRuntimeTypesAreWorkerLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.microedition.midlet.MIDlet"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.microedition.lcdui.Display"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.microedition.shell.MidletThread"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("javax.microedition.rms.RecordStore"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("org.microemu.microedition.ImplFactory"));
    }

    @Test public void vendorApiTypesAreWorkerLoaded() {
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.nokia.mid.ui.FullCanvas"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.siemens.mp.game.Light"));
        assertTrue(SessionWorkerClassLoaderPolicy.isChildFirst("com.vodafone.v10.graphics.Sprite"));
    }

    @Test public void unknownApplicationTypesStayParentLoaded() {
        assertFalse(SessionWorkerClassLoaderPolicy.isChildFirst("com.example.game.Main"));
        assertTrue(SessionWorkerClassLoaderPolicy.isParentFirst("com.example.game.Main"));
    }
}
