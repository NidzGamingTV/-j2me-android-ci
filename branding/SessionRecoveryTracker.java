package ru.playsoftware.j2meloader.sessions;

import android.content.Context;

import java.util.List;

/**
 * Detects profile lanes that were running but have disappeared from Android's process list.
 * A short grace window and a second time-separated observation avoid false positives during
 * launch and transient process-list gaps. This class never deletes game or RMS save data.
 */
public final class SessionRecoveryTracker {
    private SessionRecoveryTracker() { }

    /**
     * @return number of profiles newly marked Interrupted during this scan.
     */
    public static int refresh(Context context) {
        if (context == null) return 0;

        List<SessionAccountStore.Profile> profiles = SessionAccountStore.list(context);
        long now = System.currentTimeMillis();
        int interrupted = 0;

        for (SessionAccountStore.Profile profile : profiles) {
            if (profile.lane < 1 || profile.lane > SessionLaunchManager.PROCESS_LANES) continue;

            // isLaneRunning() deliberately returns true when Android cannot enumerate
            // process state. Unknown is not equivalent to dead.
            if (SessionLaunchManager.isLaneRunning(context, profile.lane)) {
                if (!SessionRecoveryPolicy.RUNNING.equals(profile.sessionState)
                    || profile.missingSinceAt > 0) {
                    SessionAccountStore.markRunning(context, profile.id, profile.lane);
                }
                continue;
            }

            if (SessionRecoveryPolicy.shouldWaitForEvidence(
                profile.sessionState, profile.laneAssignedAt, profile.lastSeenAt,
                profile.missingSinceAt, now)) {
                continue;
            }

            if (profile.missingSinceAt <= 0) {
                SessionAccountStore.noteMissingSample(context, profile.id, profile.lane, now);
                continue;
            }

            if (SessionRecoveryPolicy.shouldConfirmInterrupted(profile.missingSinceAt, now)) {
                if (SessionAccountStore.markInterrupted(context, profile.id, profile.lane, now)) {
                    interrupted++;
                }
            }
        }
        return interrupted;
    }
}
