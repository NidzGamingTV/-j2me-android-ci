package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.SharedPreferences;

import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.util.UUID;

/** Android storage/process-boundary test for manual-only Session recovery. */
@RunWith(AndroidJUnit4.class)
public final class SessionWorkerRecoveryStoreInstrumentationTest {
    @Test public void persistsStatesAndMarksOldProcessWorkerInterruptedWithoutRelaunch() throws Exception {
        Context context = ApplicationProvider.getApplicationContext();
        SharedPreferences preferences =
            context.getSharedPreferences("roledeck_cleanroom_tabs_v1", Context.MODE_PRIVATE);
        String previous = preferences.getString("tabs", "[]");
        String id = "recovery_" + UUID.randomUUID().toString().replace("-", "");
        try {
            JSONArray tabs = new JSONArray(previous);
            JSONObject session = new JSONObject();
            session.put("id", id);
            session.put("name", "Recovery test");
            session.put("state", "ASSIGNED");
            tabs.put(session);
            preferences.edit().putString("tabs", tabs.toString()).commit();

            SessionWorkerRecoveryStore.markStarting(context, id);
            assertEquals(SessionWorkerRecoveryStore.STARTING,
                SessionWorkerRecoveryStore.currentState(context, id));

            SessionWorkerRecoveryStore.markRunning(context, id);
            assertEquals(SessionWorkerRecoveryStore.RUNNING,
                SessionWorkerRecoveryStore.reconcile(context, id));

            JSONArray changed = new JSONArray(preferences.getString("tabs", "[]"));
            for (int i = 0; i < changed.length(); i++) {
                JSONObject item = changed.optJSONObject(i);
                if (item != null && id.equals(item.optString("id", ""))) {
                    item.put("workerProcessToken", "previous-android-process");
                }
            }
            preferences.edit().putString("tabs", changed.toString()).commit();

            assertEquals(SessionWorkerRecoveryStore.INTERRUPTED,
                SessionWorkerRecoveryStore.reconcile(context, id));
            assertTrue(SessionWorkerRecoveryStore.message(context, id).contains("Tap Start to resume"));

            SessionWorkerRecoveryStore.markFailed(context, id, "test failure");
            SessionWorkerRecoveryStore.markStoppedUnlessFailed(context, id);
            assertEquals(SessionWorkerRecoveryStore.FAILED,
                SessionWorkerRecoveryStore.currentState(context, id));

            SessionWorkerRecoveryStore.markStopped(context, id);
            assertEquals(SessionWorkerRecoveryStore.STOPPED,
                SessionWorkerRecoveryStore.currentState(context, id));
        } finally {
            preferences.edit().putString("tabs", previous).commit();
        }
    }
}
