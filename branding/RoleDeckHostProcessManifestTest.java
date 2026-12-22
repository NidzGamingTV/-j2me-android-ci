package ru.playsoftware.j2meloader.sessions;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import javax.microedition.shell.MicroActivity;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;

/**
 * Manifest-level process test. CI compiles/packages this test; it requires
 * actual Android instrumentation execution before the process boundary is
 * accepted for live worker launches.
 */
@RunWith(AndroidJUnit4.class)
public final class RoleDeckHostProcessManifestTest {
    @Test
    public void sharedHostUsesDefaultProcessAndLegacyMicroActivityKeepsMidletProcess()
            throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        PackageManager packageManager = context.getPackageManager();

        ActivityInfo host = packageManager.getActivityInfo(
            new ComponentName(context, RoleDeckHostActivity.class), 0);
        ActivityInfo legacy = packageManager.getActivityInfo(
            new ComponentName(context, MicroActivity.class), 0);
        ServiceInfo keepAlive = packageManager.getServiceInfo(
            new ComponentName(context, RoleDeckKeepAliveService.class), 0);

        String defaultProcess = context.getApplicationInfo().processName;
        assertEquals(defaultProcess, host.processName);
        assertEquals(context.getPackageName() + ":midlet", legacy.processName);
        assertNotEquals(host.processName, legacy.processName);
        assertEquals("shared worker notification service must run with the host",
            defaultProcess, keepAlive.processName);
    }
}
