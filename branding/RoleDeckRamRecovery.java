package ru.playsoftware.j2meloader.sessions;

import android.app.Application;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.SystemClock;
import android.util.Log;

import androidx.preference.PreferenceManager;

import ru.playsoftware.j2meloader.BuildConfig;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

/**
 * RAM recovery coordinator installed independently in the main process and every
 * :roleN process. Requests a VM collection only on explicit user action or Android
 * critical-memory callbacks; it never clears live MIDlet, Canvas, image or RMS state.
 */
public final class RoleDeckRamRecovery {
    private static final String TAG = "RoleDeckRamRecovery";
    private static final String PREF_AUTO = "roledeck_ram_recovery_auto";
    private static final String PREF_COOLDOWN = "roledeck_ram_recovery_cooldown_minutes";
    private static final String ACTION_RECOVER = BuildConfig.APPLICATION_ID + ".action.RECOVER_RAM";
    private static final String ACTION_CONFIG = BuildConfig.APPLICATION_ID + ".action.RAM_RECOVERY_CONFIG";
    private static final long MANUAL_MIN_GAP_MS = 15_000L;

    private static final AtomicLong LAST_RECOVERY_ELAPSED = new AtomicLong(0L);
    private static final AtomicBoolean RECOVERY_RUNNING = new AtomicBoolean(false);
    private static volatile boolean automaticEnabled = true;
    private static volatile int cooldownMinutes = RoleDeckRamRecoveryPolicy.DEFAULT_COOLDOWN_MINUTES;
    private static volatile boolean initialized;
    private static Context applicationContext;
    private static BroadcastReceiver receiver;

    private RoleDeckRamRecovery() { }

    /** Called by EmulatorApplication.onCreate in each RoleDeck Android process. */
    public static synchronized void initialize(Application application) {
        if (initialized || application == null) return;
        applicationContext = application.getApplicationContext();
        reloadConfiguration(applicationContext);

        IntentFilter filter = new IntentFilter();
        filter.addAction(ACTION_RECOVER);
        filter.addAction(ACTION_CONFIG);
        receiver = new BroadcastReceiver() {
            @Override public void onReceive(Context context, Intent intent) {
                if (intent == null || intent.getAction() == null) return;
                if (ACTION_CONFIG.equals(intent.getAction())) {
                    // SharedPreferences are process-cached; configuration is delivered in extras.
                    automaticEnabled = intent.getBooleanExtra(PREF_AUTO, automaticEnabled);
                    cooldownMinutes = RoleDeckRamRecoveryPolicy.clampCooldownMinutes(
                        intent.getIntExtra(PREF_COOLDOWN, cooldownMinutes));
                } else if (ACTION_RECOVER.equals(intent.getAction())) {
                    requestLocalRecovery(context.getApplicationContext(), true, "manual");
                }
            }
        };

        if (Build.VERSION.SDK_INT >= 33) {
            applicationContext.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            //noinspection UnspecifiedRegisterReceiverFlag
            applicationContext.registerReceiver(receiver, filter);
        }
        initialized = true;
    }

    public static void onTrimMemory(Context context, int level) {
        if (RoleDeckRamRecoveryPolicy.shouldRecoverAutomatically(automaticEnabled, level)) {
            requestLocalRecovery(context, false, "trim:" + level);
        }
    }

    public static void onLowMemory(Context context) {
        if (automaticEnabled) requestLocalRecovery(context, false, "low-memory");
    }

    /** Broadcast a manual request to the main process and all currently-live :roleN processes. */
    public static void requestRecoveryAllProcesses(Context context) {
        if (context == null) return;
        Intent request = new Intent(ACTION_RECOVER);
        request.setPackage(context.getPackageName());
        context.getApplicationContext().sendBroadcast(request);
    }

    public static void setAutomaticEnabled(Context context, boolean enabled) {
        if (context == null) return;
        preferences(context).edit().putBoolean(PREF_AUTO, enabled).commit();
        automaticEnabled = enabled;
        broadcastConfiguration(context);
    }

    public static boolean isAutomaticEnabled(Context context) {
        return automaticEnabled;
    }

    public static void setCooldownMinutes(Context context, int minutes) {
        if (context == null) return;
        int safe = RoleDeckRamRecoveryPolicy.clampCooldownMinutes(minutes);
        preferences(context).edit().putInt(PREF_COOLDOWN, safe).commit();
        cooldownMinutes = safe;
        broadcastConfiguration(context);
    }

    public static int getCooldownMinutes(Context context) {
        return cooldownMinutes;
    }

    /** Returns this process's heap estimate only; it is not device-wide free RAM. */
    public static long getCurrentProcessHeapUsedBytes() {
        Runtime runtime = Runtime.getRuntime();
        return Math.max(0L, runtime.totalMemory() - runtime.freeMemory());
    }

    private static SharedPreferences preferences(Context context) {
        return PreferenceManager.getDefaultSharedPreferences(context.getApplicationContext());
    }

    private static void reloadConfiguration(Context context) {
        SharedPreferences prefs = preferences(context);
        automaticEnabled = prefs.getBoolean(PREF_AUTO, true);
        cooldownMinutes = RoleDeckRamRecoveryPolicy.clampCooldownMinutes(
            prefs.getInt(PREF_COOLDOWN, RoleDeckRamRecoveryPolicy.DEFAULT_COOLDOWN_MINUTES));
    }

    private static void broadcastConfiguration(Context context) {
        // Avoid relying on cross-process SharedPreferences cache refresh.
        Intent update = new Intent(ACTION_CONFIG);
        update.putExtra(PREF_AUTO, automaticEnabled);
        update.putExtra(PREF_COOLDOWN, cooldownMinutes);
        update.setPackage(context.getPackageName());
        context.getApplicationContext().sendBroadcast(update);
    }

    private static void requestLocalRecovery(Context context, boolean manual, String reason) {
        if (context == null || RECOVERY_RUNNING.get()) return;
        long now = SystemClock.elapsedRealtime();
        long gap = manual ? MANUAL_MIN_GAP_MS
            : RoleDeckRamRecoveryPolicy.cooldownMillis(cooldownMinutes);
        if (!RoleDeckRamRecoveryPolicy.cooldownElapsed(
            now, LAST_RECOVERY_ELAPSED.get(), gap)) {
            return;
        }
        if (!RECOVERY_RUNNING.compareAndSet(false, true)) return;

        Thread worker = new Thread(() -> {
            try {
                // Stagger processes slightly so an all-role request does not collect every VM at once.
                String processName = Application.getProcessName();
                long stagger = Math.abs((long) processName.hashCode() % 700L);
                if (stagger > 0L) Thread.sleep(stagger);

                Runtime runtime = Runtime.getRuntime();
                long before = Math.max(0L, runtime.totalMemory() - runtime.freeMemory());
                runtime.gc();
                long after = Math.max(0L, runtime.totalMemory() - runtime.freeMemory());
                long elapsed = SystemClock.elapsedRealtime();
                LAST_RECOVERY_ELAPSED.set(elapsed);
                Log.i(TAG, "GC requested; reason=" + reason + ", process=" + processName
                    + ", heapUsedBeforeMB=" + before / 1048576L
                    + ", heapUsedAfterMB=" + after / 1048576L
                    + ", deltaMB=" + (before - after) / 1048576L);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (RuntimeException e) {
                Log.w(TAG, "RAM recovery request failed in this process", e);
            } finally {
                RECOVERY_RUNNING.set(false);
            }
        }, "RoleDeck-RAM-Recovery");
        worker.setDaemon(true);
        worker.start();
    }
}
