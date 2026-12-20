package ru.playsoftware.j2meloader.sessions;

import android.app.ActivityManager;
import android.content.ComponentName;
import android.content.Context;

import java.util.List;

import javax.microedition.shell.RoleSlotActivity;

/**
 * Keeps profile runtime tasks independently addressable while exposing only the
 * main RoleDeck launcher task in Android's Recent Apps overview.
 *
 * A profile lane is still a real Android task/process for lifecycle isolation.
 * Excluding it from Recents does not stop, finish, or pause its game process.
 */
public final class SessionTaskSwitcher {
    private SessionTaskSwitcher() { }

    public static boolean bringLaneToFront(Context context, int lane) {
        if (context == null || lane < 1 || lane > SessionLaunchManager.PROCESS_LANES) {
            return false;
        }
        ActivityManager manager = (ActivityManager)
            context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return false;

        final String expectedClass;
        try {
            expectedClass = RoleSlotActivity.activityClass(lane).getName();
        } catch (IllegalArgumentException e) {
            return false;
        }

        try {
            List<ActivityManager.AppTask> tasks = manager.getAppTasks();
            for (ActivityManager.AppTask task : tasks) {
                ActivityManager.RecentTaskInfo info = task.getTaskInfo();
                if (info == null) continue;
                if (isLaneActivity(info.baseActivity, context, expectedClass)
                    || isLaneActivity(info.topActivity, context, expectedClass)) {
                    // Also clean up tasks created by earlier builds that did not
                    // exclude profile lanes from Recent Apps.
                    try {
                        task.setExcludeFromRecents(true);
                    } catch (RuntimeException ignored) {
                        // Manifest exclusion remains the fallback for newly-created tasks.
                    }
                    task.moveToFront();
                    return true;
                }
            }
        } catch (RuntimeException ignored) {
            // The caller has a safe relaunch fallback if Android no longer exposes the task.
        }
        return false;
    }

    /**
     * Hide every existing RoleSlot task from Android Overview while retaining
     * the main MainActivity task as the single visible RoleDeck app card.
     *
     * Call this when the Session Hub resumes, which also upgrades tasks created
     * by older RoleDeck builds without killing their game processes.
     */
    public static int excludeRoleTasksFromRecents(Context context) {
        if (context == null) return 0;
        ActivityManager manager = (ActivityManager)
            context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return 0;

        int excluded = 0;
        try {
            List<ActivityManager.AppTask> tasks = manager.getAppTasks();
            for (ActivityManager.AppTask task : tasks) {
                ActivityManager.RecentTaskInfo info = task.getTaskInfo();
                if (info == null) continue;
                if (isRoleLaneActivity(info.baseActivity, context)
                    || isRoleLaneActivity(info.topActivity, context)) {
                    try {
                        task.setExcludeFromRecents(true);
                        excluded++;
                    } catch (RuntimeException ignored) {
                        // Keep scanning other tasks even if one OEM task cannot be changed.
                    }
                }
            }
        } catch (RuntimeException ignored) {
            // Recents cleanup is best-effort and must never interrupt the Session Hub.
        }
        return excluded;
    }

    private static boolean isRoleLaneActivity(ComponentName component, Context context) {
        if (component == null
            || !context.getPackageName().equals(component.getPackageName())) {
            return false;
        }
        for (int lane = 1; lane <= SessionLaunchManager.PROCESS_LANES; lane++) {
            try {
                if (RoleSlotActivity.activityClass(lane).getName()
                    .equals(component.getClassName())) {
                    return true;
                }
            } catch (IllegalArgumentException ignored) {
                // Invalid lane class is not a profile task.
            }
        }
        return false;
    }

    private static boolean isLaneActivity(ComponentName component, Context context,
                                          String expectedClass) {
        return component != null
            && context.getPackageName().equals(component.getPackageName())
            && expectedClass.equals(component.getClassName());
    }
}
