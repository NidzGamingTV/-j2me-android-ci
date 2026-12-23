package ru.playsoftware.j2meloader.sessions;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.os.PowerManager;

import java.util.Arrays;
import java.util.List;

/**
 * Lightweight snapshot of RoleDeck's own process memory and Android device pressure.
 * PSS values are estimates; Android may still reclaim background processes independently.
 */
public final class SessionRuntimeMonitor {
    private static final int MAX_LANES = 32;

    private SessionRuntimeMonitor() { }

    public static final class Snapshot {
        public final long totalMemBytes;
        public final long availableMemBytes;
        public final boolean lowMemory;
        public final boolean processInfoAvailable;
        public final int activeLaneCount;
        public final int thermalStatus;
        public final long roleDeckPssKb;
        public final long liveSessionPssKb;
        private final long[] lanePssKb;

        private Snapshot(long totalMemBytes, long availableMemBytes, boolean lowMemory,
                         boolean processInfoAvailable, int activeLaneCount, int thermalStatus,
                         long roleDeckPssKb, long liveSessionPssKb, long[] lanePssKb) {
            this.totalMemBytes = totalMemBytes;
            this.availableMemBytes = availableMemBytes;
            this.lowMemory = lowMemory;
            this.processInfoAvailable = processInfoAvailable;
            this.activeLaneCount = activeLaneCount;
            this.thermalStatus = thermalStatus;
            this.roleDeckPssKb = roleDeckPssKb;
            this.liveSessionPssKb = liveSessionPssKb;
            this.lanePssKb = lanePssKb;
        }

        public long lanePssKb(int lane) {
            return lane < 1 || lane > MAX_LANES ? 0L : lanePssKb[lane];
        }

        public long averageSessionPssKb() {
            return activeLaneCount < 1 ? 0L : liveSessionPssKb / activeLaneCount;
        }

        public float roleDeckPssMb() {
            return roleDeckPssKb / 1024f;
        }

        public float averageSessionPssMb() {
            return averageSessionPssKb() / 1024f;
        }

        public String thermalLabel() {
            switch (thermalStatus) {
                case PowerManager.THERMAL_STATUS_NONE: return "Normal";
                case PowerManager.THERMAL_STATUS_LIGHT: return "Light";
                case PowerManager.THERMAL_STATUS_MODERATE: return "Moderate";
                case PowerManager.THERMAL_STATUS_SEVERE: return "Severe";
                case PowerManager.THERMAL_STATUS_CRITICAL: return "Critical";
                case PowerManager.THERMAL_STATUS_EMERGENCY: return "Emergency";
                case PowerManager.THERMAL_STATUS_SHUTDOWN: return "Shutdown";
                default: return "Unavailable";
            }
        }
    }

    public static Snapshot capture(Context context) {
        long total = 0L;
        long available = 0L;
        boolean lowMemory = false;
        ActivityManager manager = (ActivityManager)
            context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager != null) {
            ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
            manager.getMemoryInfo(memory);
            total = memory.totalMem;
            available = memory.availMem;
            lowMemory = memory.lowMemory;
        }

        int thermal = readThermalStatus(context);
        long[] lanePss = new long[MAX_LANES + 1];
        if (manager == null) {
            return new Snapshot(total, available, lowMemory, false, 0, thermal,
                0L, 0L, lanePss);
        }

        List<ActivityManager.RunningAppProcessInfo> running = manager.getRunningAppProcesses();
        if (running == null) {
            return new Snapshot(total, available, lowMemory, false, 0, thermal,
                0L, 0L, lanePss);
        }

        String packageName = context.getPackageName();
        int[] pids = new int[running.size()];
        int[] lanesByPid = new int[running.size()];
        boolean[] activeLanes = new boolean[MAX_LANES + 1];
        int pidCount = 0;
        int activeLaneCount = 0;

        for (ActivityManager.RunningAppProcessInfo process : running) {
            if (process == null || process.pid <= 0 || process.processName == null) continue;
            if (!process.processName.equals(packageName)
                && !process.processName.startsWith(packageName + ":")) continue;

            int lane = parseLane(process.processName, packageName);
            pids[pidCount] = process.pid;
            lanesByPid[pidCount] = lane;
            pidCount++;
            if (lane > 0 && !activeLanes[lane]) {
                activeLanes[lane] = true;
                activeLaneCount++;
            }
        }

        long totalAppPss = 0L;
        long totalSessionPss = 0L;
        if (pidCount > 0) {
            int[] pidArray = Arrays.copyOf(pids, pidCount);
            try {
                android.os.Debug.MemoryInfo[] memories = manager.getProcessMemoryInfo(pidArray);
                if (memories != null) {
                    int count = Math.min(memories.length, pidCount);
                    for (int i = 0; i < count; i++) {
                        if (memories[i] == null) continue;
                        long pssKb = Math.max(0, memories[i].getTotalPss());
                        totalAppPss += pssKb;
                        int lane = lanesByPid[i];
                        if (lane > 0) {
                            lanePss[lane] += pssKb;
                            totalSessionPss += pssKb;
                        }
                    }
                }
            } catch (RuntimeException ignored) {
                // PSS is diagnostic/admission guidance, never a reason to crash the Hub.
            }
        }

        return new Snapshot(total, available, lowMemory, true, activeLaneCount,
            thermal, totalAppPss, totalSessionPss, lanePss);
    }

    private static int parseLane(String processName, String packageName) {
        String prefix = packageName + ":role";
        if (!processName.startsWith(prefix)) return -1;
        String suffix = processName.substring(prefix.length());
        try {
            int lane = Integer.parseInt(suffix);
            return lane >= 1 && lane <= MAX_LANES ? lane : -1;
        } catch (NumberFormatException ignored) {
            return -1;
        }
    }

    private static int readThermalStatus(Context context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return -1;
        PowerManager power = (PowerManager)
            context.getSystemService(Context.POWER_SERVICE);
        if (power == null) return -1;
        try {
            return power.getCurrentThermalStatus();
        } catch (RuntimeException ignored) {
            return -1;
        }
    }
}
