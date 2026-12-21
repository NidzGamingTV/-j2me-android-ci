package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.lang.ref.WeakReference;

import javax.microedition.shell.MicroActivity;

/** Routes new profile launches to the single :midlet host and restores prior live tabs. */
public final class SessionWorkerLauncher {
    public static final String ACTION_RESTORE_WORKERS =
        "com.nidzgamingtv.roledeck.action.RESTORE_WORKERS";
    public static final String EXTRA_PROFILE_IDS = "roledeck.worker.profile_ids";
    public static final String EXTRA_ACTIVE_PROFILE_ID = "roledeck.worker.active_profile_id";
    public static final String ACTION_STOP_WORKER =
        "com.nidzgamingtv.roledeck.action.STOP_WORKER";

    private static volatile WeakReference<MicroActivity> activeHost =
        new WeakReference<>(null);

    private SessionWorkerLauncher() { }

    public static boolean isWorkerIntent(Intent intent) {
        return intent != null && ACTION_RESTORE_WORKERS.equals(intent.getAction());
    }


    public static void registerWorkerHost(MicroActivity host) {
        activeHost = new WeakReference<>(host);
    }

    public static void unregisterWorkerHost(MicroActivity host) {
        if (activeHost.get() == host) activeHost = new WeakReference<>(null);
    }

    public static boolean isProfileWorkerRunning(Context context, String profileId) {
        if (context == null || !isValidId(profileId)) return false;
        MicroActivity host = activeHost.get();
        if (host == null || host.getWorkerHostController() == null) return false;
        for (ru.playsoftware.j2meloader.sessions.SessionWorkerManager.Snapshot item
                : host.getWorkerHostController().snapshot()) {
            if (profileId.equals(item.profileId)) return true;
        }
        return false;
    }

    /** Saved game tabs are restored on every app start, even when stopped to free RAM. */
    public static boolean isProfileAutoRestoreEligible(Context context, String profileId) {
        SessionAccountStore.Profile profile = findProfile(context, profileId);
        return profile != null && profile.hasGame() && profile.gamePath != null
            && new File(profile.gamePath).isDirectory()
            && new File(profile.gamePath, "converted.dex").isFile();
    }

    /** Count each unique live worker or legacy process lane once for the Manager display. */
    public static int liveSessionCount(Context context) {
        if (context == null) return 0;
        java.util.LinkedHashSet<String> running = new java.util.LinkedHashSet<>();
        MicroActivity host = activeHost.get();
        if (host != null && host.getWorkerHostController() != null) {
            running.addAll(host.getWorkerHostController().snapshot().stream()
                .map(item -> item.profileId).collect(java.util.stream.Collectors.toList()));
        }
        for (SessionAccountStore.Profile profile : SessionAccountStore.list(context)) {
            if (!running.contains(profile.id) && profile.lane > 0
                    && SessionLaunchManager.isLaneRunning(context, profile.lane)) {
                running.add(profile.id);
            }
        }
        return running.size();
    }

    /** Stop a worker without bringing the game Activity to the foreground over Manager. */
    public static void stopProfile(Context context, String profileId) {
        if (context == null || !isValidId(profileId)) return;
        if (context instanceof MicroActivity) {
            MicroActivity host = (MicroActivity) context;
            if (host.getWorkerHostController() != null) {
                host.stopRoleDeckProfile(profileId);
                return;
            }
        }
        if (!isProfileWorkerRunning(context, profileId)) return;
        Intent stop = new Intent(ACTION_STOP_WORKER);
        stop.setPackage(context.getPackageName());
        stop.putExtra(EXTRA_ACTIVE_PROFILE_ID, profileId);
        context.sendBroadcast(stop);
    }

    /** Called by the receiver declared in :midlet; never starts a new Activity. */
    public static void handleStopBroadcast(Context context, Intent intent) {
        if (context == null || intent == null || !ACTION_STOP_WORKER.equals(intent.getAction())) return;
        String id = intent.getStringExtra(EXTRA_ACTIVE_PROFILE_ID);
        MicroActivity host = activeHost.get();
        if (host != null && host.getWorkerHostController() != null) {
            host.stopRoleDeckProfile(id);
        } else {
            SessionRestoreStore.markStopped(context, id);
        }
    }

    /**
     * Open a saved profile in the one worker-host Activity. When called from
     * that Activity, switch/launch in-place without creating a new task.
     */
    public static void openProfile(Context context, String profileId) {
        if (context == null || !isValidId(profileId)) return;
        if (context instanceof MicroActivity) {
            MicroActivity host = (MicroActivity) context;
            if (host.getWorkerHostController() != null) {
                host.openRoleDeckProfile(profileId);
                return;
            }
        }

        SessionRestoreStore.Snapshot snapshot = SessionRestoreStore.snapshot(context);
        LinkedHashSet<String> ids = validProfiles(context, snapshot.profileIds);
        ids.add(profileId);
        SessionRestoreStore.setActive(context, profileId);
        launchHost(context, new ArrayList<>(ids), profileId);
    }

    /** Called by MainActivity once per process resume cycle; a Manager navigation consumes a one-shot suppression marker. */
    public static void restorePreviousSessions(Context context) {
        if (context == null) return;
        if (SessionRestoreStore.consumeManagerNavigation(context)) return;

        SessionRestoreStore.Snapshot snapshot = SessionRestoreStore.snapshot(context);
        LinkedHashSet<String> ids = allAssignedProfileIds(context);
        if (ids.isEmpty()) return;

        String active = snapshot.activeProfileId;
        if (!ids.contains(active)) active = last(ids);
        launchHost(context, new ArrayList<>(ids), active);
    }

    public static SessionAccountStore.Profile findProfile(Context context, String profileId) {
        if (context == null || !isValidId(profileId)) return null;
        List<SessionAccountStore.Profile> profiles = SessionAccountStore.list(context);
        for (SessionAccountStore.Profile profile : profiles) {
            if (profileId.equals(profile.id)) return profile;
        }
        return null;
    }

    private static LinkedHashSet<String> allAssignedProfileIds(Context context) {
        LinkedHashSet<String> result = new LinkedHashSet<>();
        if (context == null) return result;
        for (SessionAccountStore.Profile profile : SessionAccountStore.list(context)) {
            if (profile != null && profile.hasGame() && profile.gamePath != null
                    && new File(profile.gamePath).isDirectory()
                    && new File(profile.gamePath, "converted.dex").isFile()
                    && isValidId(profile.id)) {
                result.add(profile.id);
            }
        }
        return result;
    }

    private static LinkedHashSet<String> validProfiles(Context context, Iterable<String> source) {
        LinkedHashSet<String> result = new LinkedHashSet<>();
        if (source == null) return result;
        for (String id : source) {
            if (!isValidId(id)) continue;
            SessionAccountStore.Profile profile = findProfile(context, id);
            if (profile == null || !profile.hasGame() || profile.gamePath == null
                    || !new File(profile.gamePath).isDirectory()) continue;
            result.add(id);
        }
        return result;
    }

    private static void launchHost(Context context, ArrayList<String> profileIds,
                                   String activeProfileId) {
        if (profileIds.isEmpty()) return;
        Intent intent = new Intent(context, MicroActivity.class);
        intent.setAction(ACTION_RESTORE_WORKERS);
        intent.putStringArrayListExtra(EXTRA_PROFILE_IDS, profileIds);
        intent.putExtra(EXTRA_ACTIVE_PROFILE_ID, activeProfileId);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
            | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
            | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        context.startActivity(intent);
    }

    private static String last(Iterable<String> ids) {
        String value = null;
        for (String id : ids) value = id;
        return value;
    }

    private static boolean isValidId(String id) {
        return id != null && id.matches("[A-Za-z0-9_-]{1,40}");
    }
}
