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
import javax.microedition.shell.RoleSlot1Activity;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;

/**
 * Manifest-level process test executed on the Android ART emulator by CI.
 */
@RunWith(AndroidJUnit4.class)
public final class RoleDeckHostProcessManifestTest {
    @Test
    public void sharedHostUsesDefaultProcessAndRoleSlotKeepsItsIsolatedLane()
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
        ActivityInfo roleSlot = packageManager.getActivityInfo(
            new ComponentName(context, RoleSlot1Activity.class), 0);

        assertEquals(defaultProcess, host.processName);
        // The open-debug manifest deliberately removes MicroActivity's
        // :midlet suffix. Runtime lanes remain isolated as :roleN processes.
        assertEquals(defaultProcess, legacy.processName);
        assertEquals(context.getPackageName() + ":role1", roleSlot.processName);
        assertNotEquals(host.processName, roleSlot.processName);
        assertEquals("shared worker notification service must run with the host",
            defaultProcess, keepAlive.processName);
    }
}
