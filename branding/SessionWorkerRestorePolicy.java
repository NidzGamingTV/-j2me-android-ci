package ru.playsoftware.j2meloader.sessions;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.os.PowerManager;

/**
 * Conservative admission policy for restoring multiple workers inside one Android process.
 * This is a launch guard, not a promise that every game fits in memory.
 */
public final class SessionWorkerRestorePolicy {
    public static final long MIN_SYSTEM_RESERVE_BYTES = 512L * 1024L * 1024L;
    public static final long ESTIMATED_NEXT_WORKER_BYTES = 128L * 1024L * 1024L;
    public static final long PER_EXISTING_WORKER_OVERHEAD_BYTES = 16L * 1024L * 1024L;
    public static final int SEVERE_THERMAL_STATUS = 4;

    private SessionWorkerRestorePolicy() { }

    public static boolean canLaunch(long availableBytes, long totalBytes,
                                    int liveWorkers, int thermalStatus) {
        if (availableBytes <= 0 || totalBytes <= 0 || liveWorkers < 0) return false;
        if (thermalStatus >= SEVERE_THERMAL_STATUS) return false;
        long reserve = Math.max(MIN_SYSTEM_RESERVE_BYTES, totalBytes / 7L);
        long projected = reserve + ESTIMATED_NEXT_WORKER_BYTES
            + (long) liveWorkers * PER_EXISTING_WORKER_OVERHEAD_BYTES;
        return availableBytes >= projected;
    }

    public static boolean canLaunch(Context context, int liveWorkers) {
        if (context == null) return false;
        ActivityManager manager = (ActivityManager)
            context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return false;

        ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
        try {
            manager.getMemoryInfo(memory);
        } catch (RuntimeException unavailable) {
            return false;
        }

        int thermal = -1;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            PowerManager power = (PowerManager)
                context.getSystemService(Context.POWER_SERVICE);
            if (power != null) {
                try { thermal = power.getCurrentThermalStatus(); }
                catch (RuntimeException ignored) { thermal = -1; }
            }
        }
        return canLaunch(memory.availMem, memory.totalMem, liveWorkers, thermal);
    }
}
