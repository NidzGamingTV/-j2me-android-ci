package ru.playsoftware.j2meloader.sessions;

import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;

import androidx.annotation.Nullable;
import androidx.core.app.ActivityCompat;
import androidx.core.app.NotificationCompat;
import androidx.core.app.ServiceCompat;
import androidx.core.content.ContextCompat;

import ru.playsoftware.j2meloader.MainActivity;
import ru.playsoftware.j2meloader.R;

/**
 * User-visible foreground service for active, user-started RoleDeck game sessions.
 *
 * This does not make Android/OEM force-stop impossible. It gives the main RoleDeck
 * task a foreground-service process while games are live and leaves a notification
 * with a direct path back to the Session Hub if a task is removed from Recents.
 */
public final class RoleDeckKeepAliveService extends Service {
    private static final String CHANNEL_ID = "roledeck_active_sessions";
    private static final int NOTIFICATION_ID = 0x52444B;
    private static final int REQUEST_NOTIFICATIONS = 0x5244;
    private static final String PREFS_NAME = "roledeck_runtime";
    private static final String PREF_NOTIFICATION_PROMPTED = "keepalive_notification_prompted";
    private static final long FIRST_SAMPLE_DELAY_MS = 10_000L;
    private static final long SAMPLE_INTERVAL_MS = 15_000L;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private int emptySnapshots;
    private boolean foregroundStarted;

    private final Runnable sample = new Runnable() {
        @Override
        public void run() {
            if (!foregroundStarted) return;
            int inProcessWorkers = RoleDeckHostActivity.liveWorkerCount();
            SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(
                RoleDeckKeepAliveService.this);
            if (inProcessWorkers > 0) {
                emptySnapshots = 0;
                int totalSessions = inProcessWorkers + snapshot.activeLaneCount;
                updateNotification(totalSessions + " Java game session(s) active");
            } else if (!snapshot.processInfoAvailable) {
                emptySnapshots = RoleDeckKeepAlivePolicy.nextEmptySnapshots(
                    false, 0, emptySnapshots);
                updateNotification("Checking active game sessions");
            } else if (snapshot.activeLaneCount > 0) {
                emptySnapshots = RoleDeckKeepAlivePolicy.nextEmptySnapshots(
                    true, snapshot.activeLaneCount, emptySnapshots);
                updateNotification(snapshot.activeLaneCount + " Java game session(s) active");
            } else {
                emptySnapshots = RoleDeckKeepAlivePolicy.nextEmptySnapshots(
                    true, 0, emptySnapshots);
                if (RoleDeckKeepAlivePolicy.shouldStop(
                        true, 0, emptySnapshots)) {
                    stopProtection();
                    return;
                }
                updateNotification("Checking whether the last game has closed");
            }
            handler.postDelayed(this, SAMPLE_INTERVAL_MS);
        }
    };

    public static void ensureStarted(Context context) {
        if (context == null) return;
        Intent intent = new Intent(context, RoleDeckKeepAliveService.class);
        intent.setAction("ru.playsoftware.j2meloader.action.KEEP_SESSIONS");
        ContextCompat.startForegroundService(context, intent);
        requestNotificationPermissionOnce(context);
    }

    private static void requestNotificationPermissionOnce(Context context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU
                || !(context instanceof Activity)) return;
        SharedPreferences prefs = context.getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        if (prefs.getBoolean(PREF_NOTIFICATION_PROMPTED, false)) return;
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS)
                == PackageManager.PERMISSION_GRANTED) {
            prefs.edit().putBoolean(PREF_NOTIFICATION_PROMPTED, true).apply();
            return;
        }
        prefs.edit().putBoolean(PREF_NOTIFICATION_PROMPTED, true).apply();
        ActivityCompat.requestPermissions((Activity) context,
            new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQUEST_NOTIFICATIONS);
    }

    public static void refresh(Context context) {
        ensureStarted(context);
    }

    @Override
    public void onCreate() {
        super.onCreate();
        createNotificationChannel();
    }

    @Override
    public int onStartCommand(@Nullable Intent intent, int flags, int startId) {
        enterForeground();
        handler.removeCallbacks(sample);
        handler.postDelayed(sample, FIRST_SAMPLE_DELAY_MS);
        return START_STICKY;
    }

    private void enterForeground() {
        Notification notification = buildNotification("Active game sessions are protected");
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            ServiceCompat.startForeground(
                this, NOTIFICATION_ID, notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        } else {
            ServiceCompat.startForeground(this, NOTIFICATION_ID, notification, 0);
        }
        foregroundStarted = true;
    }

    private void updateNotification(String text) {
        NotificationManager manager = getSystemService(NotificationManager.class);
        if (manager != null) {
            manager.notify(NOTIFICATION_ID, buildNotification(text));
        }
    }

    private Notification buildNotification(String text) {
        Intent openHub = new Intent(this, MainActivity.class);
        openHub.setAction(SessionLaunchManager.ACTION_SHOW_HUB);
        openHub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
            | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
            | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent contentIntent = PendingIntent.getActivity(
            this, 0, openHub,
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        return new NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_notification_roledeck)
            .setContentTitle("RoleDeck is active")
            .setContentText(text)
            .setContentIntent(contentIntent)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setShowWhen(false)
            .build();
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager manager = getSystemService(NotificationManager.class);
        if (manager == null) return;
        NotificationChannel channel = new NotificationChannel(
            CHANNEL_ID, "RoleDeck active sessions", NotificationManager.IMPORTANCE_LOW);
        channel.setDescription(
            "Shows when user-started Java game sessions are being kept available while switching apps.");
        channel.setShowBadge(false);
        manager.createNotificationChannel(channel);
    }

    private void stopProtection() {
        handler.removeCallbacks(sample);
        foregroundStarted = false;
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override
    public void onTaskRemoved(Intent rootIntent) {
        // Intentionally keep the service and its notification running. The notification
        // lets the user restore the Session Hub even if an OEM cleaner removes the task.
        super.onTaskRemoved(rootIntent);
    }

    @Override
    public void onDestroy() {
        handler.removeCallbacks(sample);
        foregroundStarted = false;
        super.onDestroy();
    }

    @Nullable
    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
