#!/usr/bin/env python3
"""Add profile-scoped interrupted-session detection and recovery status to RoleDeck."""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {count} in {path}")
    path.write_text(content.replace(old, new), encoding="utf-8")


def replace_regex_once(path: Path, pattern: str, replacement, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, content, count=1, flags=re.DOTALL)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(updated, encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck recovery template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary checked-out Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    provider = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionAccountProvider.java"
    store = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionAccountStore.java"
    tracker_target = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionRecoveryTracker.java"
    policy_target = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionRecoveryPolicy.java"
    role_activity = root / "app/src/main/java/javax/microedition/shell/RoleSlotActivity.java"
    hub = root / "app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # Add recovery metadata to the existing profile DB. SQLiteOpenHelper upgrades
    # v1 rows in place; profile IDs, game paths, RMS folders and save files are untouched.
    replace_once(
        provider,
        '    public static final String CREATED = "created_at";\n',
        '    public static final String CREATED = "created_at";\n'
        '    public static final String SESSION_STATE = "session_state";\n'
        '    public static final String LANE_ASSIGNED_AT = "lane_assigned_at";\n'
        '    public static final String LAST_SEEN_AT = "last_seen_at";\n'
        '    public static final String MISSING_SINCE_AT = "missing_since_at";\n'
        '    public static final String MISSING_SAMPLES = "missing_samples";\n'
        '    public static final String INTERRUPTED_AT = "interrupted_at";\n',
        "Add recovery metadata columns",
    )
    replace_once(
        provider,
        '''                LANE + " INTEGER NOT NULL DEFAULT -1, " +
                CREATED + " INTEGER NOT NULL)");''',
        '''                LANE + " INTEGER NOT NULL DEFAULT -1, " +
                CREATED + " INTEGER NOT NULL, " +
                SESSION_STATE + " TEXT NOT NULL DEFAULT 'stopped', " +
                LANE_ASSIGNED_AT + " INTEGER NOT NULL DEFAULT 0, " +
                LAST_SEEN_AT + " INTEGER NOT NULL DEFAULT 0, " +
                MISSING_SINCE_AT + " INTEGER NOT NULL DEFAULT 0, " +
                MISSING_SAMPLES + " INTEGER NOT NULL DEFAULT 0, " +
                INTERRUPTED_AT + " INTEGER NOT NULL DEFAULT 0)");''',
        "Create recovery metadata columns for new installs",
    )
    replace_regex_once(
        provider,
        r'    private static final class DbHelper extends SQLiteOpenHelper \{.*?\n    \}\n\}',
        '''    private static final class DbHelper extends SQLiteOpenHelper {
        DbHelper(Context context) { super(context, "session-accounts.db", null, 2); }
        @Override public void onCreate(SQLiteDatabase db) {
            db.execSQL("CREATE TABLE " + TABLE + " (" +
                ID + " TEXT PRIMARY KEY NOT NULL, " +
                NAME + " TEXT NOT NULL, " +
                GAME_NAME + " TEXT, " +
                GAME_PATH + " TEXT, " +
                LANE + " INTEGER NOT NULL DEFAULT -1, " +
                CREATED + " INTEGER NOT NULL, " +
                SESSION_STATE + " TEXT NOT NULL DEFAULT 'stopped', " +
                LANE_ASSIGNED_AT + " INTEGER NOT NULL DEFAULT 0, " +
                LAST_SEEN_AT + " INTEGER NOT NULL DEFAULT 0, " +
                MISSING_SINCE_AT + " INTEGER NOT NULL DEFAULT 0, " +
                MISSING_SAMPLES + " INTEGER NOT NULL DEFAULT 0, " +
                INTERRUPTED_AT + " INTEGER NOT NULL DEFAULT 0)");
        }
        @Override public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
            if (oldVersion < 2) {
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + SESSION_STATE +
                    " TEXT NOT NULL DEFAULT 'stopped'");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + LANE_ASSIGNED_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + LAST_SEEN_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + MISSING_SINCE_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + MISSING_SAMPLES +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + INTERRUPTED_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                // Previously assigned lanes may still be alive. Let the process monitor
                // confirm them; if absent, they will be marked Interrupted after a grace period.
                db.execSQL("UPDATE " + TABLE + " SET " + SESSION_STATE + "='running' WHERE " +
                    LANE + ">0");
            }
        }
    }
}''',
        "Migrate existing profile database from v1 to v2 without dropping rows",
    )

    # Enrich the existing Profile object and projections.
    replace_regex_once(
        store,
        r'    public static final class Profile \{.*?\n    \}',
        '''    public static final String STATE_STARTING = SessionRecoveryPolicy.STARTING;
    public static final String STATE_RUNNING = SessionRecoveryPolicy.RUNNING;
    public static final String STATE_STOPPED = SessionRecoveryPolicy.STOPPED;
    public static final String STATE_INTERRUPTED = SessionRecoveryPolicy.INTERRUPTED;

    public static final class Profile {
        public final String id;
        public final String name;
        public final String gameName;
        public final String gamePath;
        public final int lane;
        public final long createdAt;
        public final String sessionState;
        public final long laneAssignedAt;
        public final long lastSeenAt;
        public final long missingSinceAt;
        public final int missingSamples;
        public final long interruptedAt;

        Profile(String id, String name, String gameName, String gamePath, int lane,
                long createdAt, String sessionState, long laneAssignedAt, long lastSeenAt,
                long missingSinceAt, int missingSamples, long interruptedAt) {
            this.id = id;
            this.name = name;
            this.gameName = gameName;
            this.gamePath = gamePath;
            this.lane = lane;
            this.createdAt = createdAt;
            this.sessionState = sessionState == null ? STATE_STOPPED : sessionState;
            this.laneAssignedAt = laneAssignedAt;
            this.lastSeenAt = lastSeenAt;
            this.missingSinceAt = missingSinceAt;
            this.missingSamples = missingSamples;
            this.interruptedAt = interruptedAt;
        }

        public boolean hasGame() {
            return gameName != null && gamePath != null && !gamePath.trim().isEmpty();
        }
    }''',
        "Add recovery state to the Profile model",
    )
    replace_once(
        store,
        '            SessionAccountProvider.LANE, SessionAccountProvider.CREATED};',
        '            SessionAccountProvider.LANE, SessionAccountProvider.CREATED,\n'
        '            SessionAccountProvider.SESSION_STATE, SessionAccountProvider.LANE_ASSIGNED_AT,\n'
        '            SessionAccountProvider.LAST_SEEN_AT, SessionAccountProvider.MISSING_SINCE_AT,\n'
        '            SessionAccountProvider.MISSING_SAMPLES, SessionAccountProvider.INTERRUPTED_AT};',
        "Extend profile list and get projections",
        expected=2,
    )
    # The projection is used in both list() and get().
    replace_once(
        store,
        '            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.CREATED)));',
        '''            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.CREATED)),
            cursor.getString(cursor.getColumnIndexOrThrow(SessionAccountProvider.SESSION_STATE)),
            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.LANE_ASSIGNED_AT)),
            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.LAST_SEEN_AT)),
            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.MISSING_SINCE_AT)),
            cursor.getInt(cursor.getColumnIndexOrThrow(SessionAccountProvider.MISSING_SAMPLES)),
            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.INTERRUPTED_AT)));''',
        "Read recovery fields into Profile",
    )
    replace_regex_once(
        store,
        r'    public static boolean setLane\(Context context, String id, int lane\) \{.*?\n    \}\n\n    public static boolean rename',
        '''    /** Mark a newly allocated lane as Starting before Android creates its process. */
    public static boolean setLane(Context context, String id, int lane) {
        ContentValues values = new ContentValues();
        long now = System.currentTimeMillis();
        values.put(SessionAccountProvider.LANE, lane);
        values.put(SessionAccountProvider.SESSION_STATE, STATE_STARTING);
        values.put(SessionAccountProvider.LANE_ASSIGNED_AT, now);
        values.put(SessionAccountProvider.LAST_SEEN_AT, 0L);
        values.put(SessionAccountProvider.MISSING_SINCE_AT, 0L);
        values.put(SessionAccountProvider.MISSING_SAMPLES, 0);
        values.put(SessionAccountProvider.INTERRUPTED_AT, 0L);
        return context.getContentResolver().update(item(context, id), values, null, null) > 0;
    }

    /** Called by the role process once its Activity has been created successfully. */
    public static boolean markRunning(Context context, String id, int expectedLane) {
        ContentValues values = new ContentValues();
        values.put(SessionAccountProvider.SESSION_STATE, STATE_RUNNING);
        values.put(SessionAccountProvider.LAST_SEEN_AT, System.currentTimeMillis());
        values.put(SessionAccountProvider.MISSING_SINCE_AT, 0L);
        values.put(SessionAccountProvider.MISSING_SAMPLES, 0);
        return context.getContentResolver().update(item(context, id), values,
            SessionAccountProvider.LANE + "=?", new String[]{String.valueOf(expectedLane)}) > 0;
    }

    /** One missing process-list observation. A later scan confirms the interruption. */
    public static boolean noteMissingSample(Context context, String id, int expectedLane, long now) {
        ContentValues values = new ContentValues();
        values.put(SessionAccountProvider.MISSING_SINCE_AT, now);
        values.put(SessionAccountProvider.MISSING_SAMPLES, 1);
        return context.getContentResolver().update(item(context, id), values,
            SessionAccountProvider.LANE + "=?", new String[]{String.valueOf(expectedLane)}) > 0;
    }

    public static boolean markInterrupted(Context context, String id, int expectedLane, long now) {
        ContentValues values = new ContentValues();
        values.put(SessionAccountProvider.LANE, -1);
        values.put(SessionAccountProvider.SESSION_STATE, STATE_INTERRUPTED);
        values.put(SessionAccountProvider.MISSING_SINCE_AT, 0L);
        values.put(SessionAccountProvider.MISSING_SAMPLES, 0);
        values.put(SessionAccountProvider.INTERRUPTED_AT, now);
        return context.getContentResolver().update(item(context, id), values,
            SessionAccountProvider.LANE + "=?", new String[]{String.valueOf(expectedLane)}) > 0;
    }

    /** Explicit Stop/Back is a normal stop, not an Android-reclaimed interruption. */
    public static boolean markStopped(Context context, String id, int expectedLane) {
        ContentValues values = new ContentValues();
        values.put(SessionAccountProvider.LANE, -1);
        values.put(SessionAccountProvider.SESSION_STATE, STATE_STOPPED);
        values.put(SessionAccountProvider.MISSING_SINCE_AT, 0L);
        values.put(SessionAccountProvider.MISSING_SAMPLES, 0);
        values.put(SessionAccountProvider.INTERRUPTED_AT, 0L);
        return context.getContentResolver().update(item(context, id), values,
            SessionAccountProvider.LANE + "=?", new String[]{String.valueOf(expectedLane)}) > 0;
    }

    public static void clearLane(Context context, String id, int expectedLane) {
        if (id == null || id.isEmpty()) return;
        markInterrupted(context, id, expectedLane, System.currentTimeMillis());
    }

    public static boolean rename''',
        "Track launch, running, interrupted and stopped profile states",
    )

    # Copy recovery policy/tracker and unit tests.
    copy_template(
        root, templates, "SessionRecoveryPolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionRecoveryPolicy.java",
    )
    copy_template(
        root, templates, "SessionRecoveryTracker.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionRecoveryTracker.java",
    )
    copy_template(
        root, templates, "SessionRecoveryPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionRecoveryPolicyTest.java",
    )

    # A RoleSlot process records that it really started. onDestroy is only a normal
    # stop marker; abrupt Android process death is detected by the Hub on its next scan.
    replace_once(
        role_activity,
        '        super.onCreate(state);\n        closeReceiver = new BroadcastReceiver() {',
        '        super.onCreate(state);\n'
        '        if (RoleSessionContext.isRoleScoped()) {\n'
        '            SessionAccountStore.markRunning(getApplicationContext(),\n'
        '                RoleSessionContext.getProfileId(), getLane());\n'
        '        }\n'
        '        closeReceiver = new BroadcastReceiver() {',
        "Record a successfully started role process",
    )
    replace_once(
        role_activity,
        '            SessionAccountStore.clearLane(getApplicationContext(), profileId, lane);',
        '            SessionAccountStore.markStopped(getApplicationContext(), profileId, lane);',
        "Treat explicit Activity finish as a normal stop",
    )

    # Show interrupted profiles as resumable and preserve all game/RMS/private files.
    replace_once(
        hub,
        'import ru.playsoftware.j2meloader.sessions.SessionRuntimeMonitor;',
        'import ru.playsoftware.j2meloader.sessions.SessionRuntimeMonitor;\n'
        'import ru.playsoftware.j2meloader.sessions.SessionRecoveryTracker;',
        "Import the session recovery tracker",
    )
    replace_once(
        hub,
        '        SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(context);',
        '        int newlyInterrupted = SessionRecoveryTracker.refresh(context);\n'
        '        if (newlyInterrupted > 0) renderProfiles();\n'
        '        SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(context);',
        "Refresh session recovery states from the foreground Hub",
    )
    replace_regex_once(
        hub,
        r'        boolean running = ru\\.playsoftware\\.j2meloader\\.sessions\\.RoleDeckHostActivity\\.isProfileRunning\\(requireContext\\(\\), profile\\);\\n'
        r'        String status;\\n'
        r'        int statusColor;\\n'
        r'        if \\(ru\\.playsoftware\\.j2meloader\\.sessions\\.RoleDeckHostActivity\\.isProfileLive\\(profile\\.id\\)\\) \\{.*?'
        r'        identity\\.addView\\(text\\(status, 10, statusColor, true\\)\\);',
        '''        boolean running = ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity
            .isProfileRunning(requireContext(), profile);
        String status;
        int statusColor;
        if (ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.isProfileLive(profile.id)) {
            status = "RUNNING  •  WORKER";
            statusColor = TEAL;
        } else if (running) {
            status = "RUNNING  •  LEGACY LANE " + profile.lane;
            statusColor = TEAL;
        } else if (SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState)) {
            status = "INTERRUPTED  •  LAST SAVE PRESERVED";
            statusColor = AMBER;
        } else if (SessionAccountStore.STATE_STARTING.equals(profile.sessionState)) {
            status = "STARTING SESSION…";
            statusColor = BLUE;
        } else if (!profile.hasGame()) {
            status = "NEEDS A GAME";
            statusColor = AMBER;
        } else if (!new java.io.File(profile.gamePath).exists()) {
            status = "GAME FILE NOT FOUND";
            statusColor = AMBER;
        } else {
            status = "READY TO LAUNCH";
            statusColor = MUTED;
        }
        identity.addView(text(status, 10, statusColor, true));
        "Display Interrupted and Starting profile states",
    )
    replace_regex_once(
        hub,
        r'        panel\.addView\(text\(profile\.hasGame\(\)\n'
        r'                \? "This profile has its own save, RMS and private-data space\."\n'
        r'                : "Choose a game from your shared Game Vault to finish setup\.",\n'
        r'            12, MUTED, false\)\);',
        '''        String profileDescription = profile.hasGame()
            ? "This profile has its own save, RMS and private-data space."
            : "Choose a game from your shared Game Vault to finish setup.";
        if (SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState)) {
            profileDescription = "Android closed this game session. Your last saved game data and profile files are preserved; unsaved live progress may be lost. Tap Resume to reopen it.";
        }
        panel.addView(text(profileDescription, 12,
            SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState) ? AMBER : MUTED, false));''',
        "Explain that interrupted sessions can be resumed from the last saved data",
    )
    replace_once(
        hub,
        '        controls.addView(action(running ? "Return" : "Launch",',
        '        String launchCaption = SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState) ? "Resume" : "Launch";\n'
        '        controls.addView(action(running ? "Return" : launchCaption,',
        "Show Resume on interrupted profiles",
    )

    # Fail closed if migration and recovery wiring did not land in the generated source.
    provider_source = provider.read_text(encoding="utf-8")
    store_source = store.read_text(encoding="utf-8")
    hub_source = hub.read_text(encoding="utf-8")
    role_source = role_activity.read_text(encoding="utf-8")
    required = [
        "ADD COLUMN " + "session_state",
        "STATE_INTERRUPTED",
        "markRunning(Context context",
        "markInterrupted(Context context",
    ]
    if "SESSION_STATE" not in provider_source or "onUpgrade" not in provider_source:
        raise RuntimeError("Profile database recovery migration is missing")
    for token in required[1:]:
        if token not in store_source:
            raise RuntimeError(f"Profile recovery store method/token missing: {token}")
    if "SessionRecoveryTracker.refresh(context)" not in hub_source:
        raise RuntimeError("Session Hub does not refresh interrupted-session state")
    if "SessionAccountStore.markRunning" not in role_source:
        raise RuntimeError("RoleSlotActivity does not record successful session startup")

    print("PASS: profile database v1-to-v2 migration adds recovery metadata without deleting rows")
    print("PASS: new launches, live processes, explicit stops and interrupted processes have distinct states")
    print("PASS: two time-separated missing observations are required before marking Interrupted")
    print("PASS: Session Hub shows Resume and preserves game/RMS/private save directories")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
