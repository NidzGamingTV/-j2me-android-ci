package ru.playsoftware.j2meloader.sessions;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;

import java.util.List;

import javax.microedition.shell.RoleSlotActivity;

/**
 * Each profile lane owns a dedicated, hidden Android task and its own :roleN
 * process. Switching finds that lane's task root and brings it to the foreground.
 */
public final class SessionTaskSwitcher {
    private SessionTaskSwitcher() { }

    /**
     * Bring the existing RoleSlot task to the foreground. Every lane has a
     * unique taskAffinity and singleTask root, so Profile 1 can be moved directly
     * even when another profile is currently visible.
     */
    public static boolean bringLaneToFront(Context context, int lane) {
        if (context == null || lane < 1 || lane > SessionLaunchManager.PROCESS_LANES) {
            return false;
        }

        final String expectedClass;
        try {
            expectedClass = RoleSlotActivity.activityClass(lane).getName();
        } catch (IllegalArgumentException e) {
            return false;
        }

        ActivityManager manager = (ActivityManager)
            context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager != null) {
            try {
                List<ActivityManager.AppTask> tasks = manager.getAppTasks();
                for (ActivityManager.AppTask task : tasks) {
                    ActivityManager.RecentTaskInfo info = task.getTaskInfo();
                    if (info == null || !isLaneActivity(info.baseActivity, context, expectedClass)) {
                        continue;
                    }
                    try {
                        task.setExcludeFromRecents(true);
                    } catch (RuntimeException ignored) {
                        // Older OEM launchers may not support changing task visibility.
                    }
                    task.moveToFront();
                    return true;
                }
            } catch (RuntimeException ignored) {
                // Fall through to the explicit in-task reorder.
            }
        }

        try {
            Intent role = new Intent(context, RoleSlotActivity.activityClass(lane));
            // NEW_TASK is required even when called from another RoleSlot Activity:
            // each lane has a distinct taskAffinity. Without it Android may try to
            // reorder the target Activity inside the caller's different lane task.
            role.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
                | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            context.startActivity(role);
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    /** Hide only legacy tasks whose ROOT is a RoleSlot. */
    public static int excludeRoleTasksFromRecents(Context context) {
        if (context == null) return 0;
        ActivityManager manager = (ActivityManager)
            context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return 0;

        int excluded = 0;
        try {
            for (ActivityManager.AppTask task : manager.getAppTasks()) {
                ActivityManager.RecentTaskInfo info = task.getTaskInfo();
                if (info == null || !isRoleLaneActivity(info.baseActivity, context)) continue;
                try {
                    task.setExcludeFromRecents(true);
                    excluded++;
                } catch (RuntimeException ignored) {
                    // Task cleanup must never interrupt a running MIDlet.
                }
            }
        } catch (RuntimeException ignored) {
            // Best effort only.
        }
        return excluded;
    }

    private static boolean isLaneActivity(android.content.ComponentName component,
                                          Context context, String expectedClass) {
        return component != null
            && context.getPackageName().equals(component.getPackageName())
            && expectedClass.equals(component.getClassName());
    }

    private static boolean isRoleLaneActivity(android.content.ComponentName component,
                                               Context context) {
        if (component == null || !context.getPackageName().equals(component.getPackageName())) {
            return false;
        }
        for (int lane = 1; lane <= SessionLaunchManager.PROCESS_LANES; lane++) {
            try {
                if (RoleSlotActivity.activityClass(lane).getName().equals(component.getClassName())) {
                    return true;
                }
            } catch (IllegalArgumentException ignored) {
                // Ignore unsupported lane mappings.
            }
        }
        return false;
    }
}
