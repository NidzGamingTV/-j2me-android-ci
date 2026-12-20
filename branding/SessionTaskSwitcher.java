package ru.playsoftware.j2meloader.sessions;

import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;

import java.util.List;

import javax.microedition.shell.RoleSlotActivity;

/**
 * Keeps all new RoleDeck screens in the one MainActivity task while preserving
 * each game's independent :roleN Android process. Old one-task-per-role sessions
 * are temporarily supported during upgrade and hidden from Recent Apps.
 */
public final class SessionTaskSwitcher {
    private SessionTaskSwitcher() { }

    /**
     * Bring the existing RoleSlot to the foreground. In current builds all
     * profiles share MainActivity's task, so REORDER_TO_FRONT restores the
     * existing Activity without clearing other profiles from the back stack.
     * Old builds may still have a RoleSlot-rooted task with a legacy affinity;
     * move that task directly instead of starting a second Activity in its process.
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
                    // Upgrade path only: a RoleSlot-rooted task was created by an older APK.
                    try {
                        task.setExcludeFromRecents(true);
                    } catch (RuntimeException ignored) {
                        // The task can still be returned to even if this launcher ignores the flag.
                    }
                    task.moveToFront();
                    return true;
                }
            } catch (RuntimeException ignored) {
                // Fall through to the unified task path.
            }
        }

        try {
            Intent role = new Intent(context, RoleSlotActivity.activityClass(lane));
            role.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
                | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            context.startActivity(role);
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    /**
     * Hide only legacy tasks whose ROOT is a RoleSlot. Never exclude a modern
     * shared task whose root is MainActivity and whose top Activity is a game.
     */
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
                    // Best effort for tasks from earlier versions; never affect the shared task.
                }
            }
        } catch (RuntimeException ignored) {
            // Recents cleanup must never interrupt a running MIDlet.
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
