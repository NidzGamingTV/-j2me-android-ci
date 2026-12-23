package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Process;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.UUID;

/**
 * Persistent, non-launching recovery state for Session tabs.
 *
 * A new Android process converts stale STARTING/RUNNING records into
 * INTERRUPTED. It never creates a worker or launches a MIDlet. The user must
 * explicitly press Start/Resume from the Session detail screen.
 */
public final class SessionWorkerRecoveryStore {
    public static final String STARTING = "STARTING";
    public static final String RUNNING = "RUNNING";
    public static final String STOPPING = "STOPPING";
    public static final String STOPPED = "STOPPED";
    public static final String FAILED = "FAILED";
    public static final String INTERRUPTED = "INTERRUPTED";

    private static final String PREFS = "roledeck_cleanroom_tabs_v1";
    private static final String KEY_TABS = "tabs";
    private static final String PROCESS_TOKEN = UUID.randomUUID().toString();

    private SessionWorkerRecoveryStore() { }

    public static void markStarting(Context context, String profileId) {
        mark(context, profileId, STARTING, "Starting this Session");
    }

    public static void markRunning(Context context, String profileId) {
        mark(context, profileId, RUNNING, "Session is running");
    }

    public static void markStopping(Context context, String profileId) {
        mark(context, profileId, STOPPING, "Stopping this Session");
    }

    public static void markStopped(Context context, String profileId) {
        mark(context, profileId, STOPPED, "Session stopped");
    }

    public static void markStoppedUnlessFailed(Context context, String profileId) {
        String current = currentState(context, profileId);
        if (!FAILED.equals(current)) markStopped(context, profileId);
    }

    public static String currentState(Context context, String profileId) {
        JSONObject item = find(context, profileId);
        return item == null ? STOPPED : item.optString("workerState", STOPPED);
    }

    public static void markFailed(Context context, String profileId, String message) {
        mark(context, profileId, FAILED,
            message == null || message.trim().isEmpty() ? "Session failed" : message);
    }

    public static void markInterrupted(Context context, String profileId) {
        mark(context, profileId, INTERRUPTED,
            "Session was interrupted because Android restarted the app process. Tap Start to resume.");
    }

    public static String reconcile(Context context, String profileId) {
        JSONObject item = find(context, profileId);
        if (item == null) return STOPPED;
        String state = item.optString("workerState", STOPPED);
        if (!STARTING.equals(state) && !RUNNING.equals(state) && !STOPPING.equals(state)) return state;

        String owner = item.optString("workerProcessToken", "");
        if (PROCESS_TOKEN.equals(owner)) return state;

        markInterrupted(context, profileId);
        return INTERRUPTED;
    }

    public static String message(Context context, String profileId) {
        JSONObject item = find(context, profileId);
        return item == null ? "" : item.optString("workerMessage", "");
    }

    public static long changedAt(Context context, String profileId) {
        JSONObject item = find(context, profileId);
        return item == null ? 0L : item.optLong("workerChangedAt", 0L);
    }

    private static void mark(Context context, String profileId, String state, String message) {
        if (context == null) throw new IllegalArgumentException("context is null");
        if (profileId == null || !profileId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("profileId is invalid");
        }
        SharedPreferences preferences =
            context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray tabs = readTabs(preferences);
        boolean found = false;
        long now = System.currentTimeMillis();

        for (int i = 0; i < tabs.length(); i++) {
            JSONObject item = tabs.optJSONObject(i);
            if (item == null || !profileId.equals(item.optString("id", ""))) continue;
            try {
                item.put("workerState", state);
                item.put("workerProcessToken", PROCESS_TOKEN);
                item.put("workerPid", Process.myPid());
                item.put("workerChangedAt", now);
                item.put("workerMessage", message);
            } catch (JSONException failure) {
                throw new IllegalStateException("Unable to persist Session recovery status", failure);
            }
            found = true;
            break;
        }
        if (found) {
            preferences.edit().putString(KEY_TABS, tabs.toString()).apply();
        }
    }

    private static JSONObject find(Context context, String profileId) {
        if (context == null || profileId == null) return null;
        JSONArray tabs = readTabs(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE));
        for (int i = 0; i < tabs.length(); i++) {
            JSONObject item = tabs.optJSONObject(i);
            if (item != null && profileId.equals(item.optString("id", ""))) return item;
        }
        return null;
    }

    private static JSONArray readTabs(SharedPreferences preferences) {
        try {
            return new JSONArray(preferences.getString(KEY_TABS, "[]"));
        } catch (JSONException failure) {
            return new JSONArray();
        }
    }
}
