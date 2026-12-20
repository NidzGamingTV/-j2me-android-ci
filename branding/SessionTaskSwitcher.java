package ru.playsoftware.j2meloader.sessions;

import android.app.ActivityManager;
import android.content.ComponentName;
import android.content.Context;

import java.util.List;

import javax.microedition.shell.RoleSlotActivity;

/**
 * Returns to an already-running profile task without sending a new MIDlet launch intent.
 *
 * Each role lane has its own task affinity, so Android cannot reuse one role's task
 * and clear another profile's activity when switching tabs.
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
                    task.moveToFront();
                    return true;
                }
            }
        } catch (RuntimeException ignored) {
            // The caller has a safe relaunch fallback if Android no longer exposes the task.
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
