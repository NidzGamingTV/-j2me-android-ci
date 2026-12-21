package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

import javax.microedition.shell.MicroActivity;

/** Routes new profile launches to the single :midlet host and restores prior live tabs. */
public final class SessionWorkerLauncher {
    public static final String ACTION_RESTORE_WORKERS =
        "com.nidzgamingtv.roledeck.action.RESTORE_WORKERS";
    public static final String EXTRA_PROFILE_IDS = "roledeck.worker.profile_ids";
    public static final String EXTRA_ACTIVE_PROFILE_ID = "roledeck.worker.active_profile_id";

    private static final AtomicBoolean RESTORE_REQUESTED = new AtomicBoolean();

    private SessionWorkerLauncher() { }

    public static boolean isWorkerIntent(Intent intent) {
        return intent != null && ACTION_RESTORE_WORKERS.equals(intent.getAction());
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
        launchHost(context, new ArrayList<>(ids), profileId);
    }

    /** Called by MainActivity once per process resume cycle; a Manager navigation consumes a one-shot suppression marker. */
    public static void restorePreviousSessions(Context context) {
        if (context == null || !RESTORE_REQUESTED.compareAndSet(false, true)) return;
        if (SessionRestoreStore.consumeManagerNavigation(context)) return;

        SessionRestoreStore.Snapshot snapshot = SessionRestoreStore.snapshot(context);
        if (snapshot.isEmpty()) return;
        LinkedHashSet<String> ids = validProfiles(context, snapshot.profileIds);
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
