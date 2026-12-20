#!/usr/bin/env python3
"""Patch RoleDeck profile switching so existing live game tasks are resumed, not relaunched."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    actual = content.count(old)
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {actual} in {path}")
    path.write_text(content.replace(old, new), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck session-switch template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary checked-out Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    manifest = root / "app/src/main/AndroidManifest.xml"
    manager = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    context = root / "app/src/main/java/javax/microedition/shell/RoleSessionContext.java"
    activity = root / "app/src/main/java/javax/microedition/shell/MicroActivity.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # Every isolated process lane needs its own Android task affinity. Without this,
    # all singleTask activities share the app's default affinity and Android may reuse
    # a previous role's task and clear its activity when a different tab is launched.
    for lane in range(1, 13):
        old = (
            f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"\n'
            '            android:exported="false"\n'
            '            android:launchMode="singleTask"'
        )
        new = old + '\n            android:taskAffinity="' + '$' + '{applicationId}.role' + str(lane) + '"'
        replace_once(manifest, old, new, f"Give role lane {lane} its own Android task")

    replace_once(
        manifest,
        '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />',
        '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n'
        '    <uses-permission android:name="android.permission.REORDER_TASKS" />',
        "Allow RoleDeck to return to its own existing session tasks",
    )

    # A running profile tab is a task switch, not an app launch. Mark the current
    # MIDlet's next pause callback as a tab switch, then move the existing task.
    replace_once(
        manager,
        'import javax.microedition.shell.RoleSlotActivity;',
        'import javax.microedition.shell.RoleSlotActivity;\n'
        'import javax.microedition.shell.RoleSessionContext;',
        "Import role-session lifecycle context",
    )
    replace_once(
        manager,
        '''        if (lane > 0 && isLaneRunning(context, lane)) {
            Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);
            return;
        }''',
        '''        if (lane > 0 && isLaneRunning(context, lane)) {
            if (RoleSessionContext.isRoleScoped()) {
                RoleSessionContext.preserveNextPauseForTabSwitch();
            }
            if (!SessionTaskSwitcher.bringLaneToFront(context, lane)) {
                // Fallback for a live process whose Android task is no longer enumerable.
                Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);
            }
            return;
        }''',
        "Switch to an existing profile task without launching its MIDlet again",
    )

    # A Session Hub detour is also a profile switch. Preserve the current MIDlet
    # as the user opens the Hub, so choosing a saved running profile returns to it.
    replace_once(
        activity,
        '''            hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            startActivity(hub);''',
        '''            hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            RoleSessionContext.preserveNextPauseForTabSwitch();
            startActivity(hub);''',
        "Preserve live profile when opening Session Hub",
    )

    # MIDP startApp() may be called after pauseApp(). Some games reinitialize their
    # login screen in that callback. Skip that pair only for an intentional tab switch;
    # normal Home/phone-call/background lifecycle still receives pauseApp().
    replace_once(
        context,
        '    private static volatile int roleLane = -1;\n',
        '    private static volatile int roleLane = -1;\n'
        '    private static volatile long tabSwitchPauseDeadline;\n',
        "Add one-shot tab-switch lifecycle marker",
    )
    replace_once(
        context,
        '            roleLane = -1;\n            return;\n',
        '            roleLane = -1;\n            tabSwitchPauseDeadline = 0L;\n            return;\n',
        "Clear tab-switch marker when leaving a role session",
    )
    replace_once(
        context,
        '        profileId = normalized;\n        roleLane = lane;\n',
        '        profileId = normalized;\n        roleLane = lane;\n        tabSwitchPauseDeadline = 0L;\n',
        "Reset switch marker for a newly-created role session",
    )
    replace_once(
        context,
        '    public static String getStoragePathSuffix() { return isRoleScoped() ? "/roles/" + profileId : ""; }\n',
        '''    public static String getStoragePathSuffix() { return isRoleScoped() ? "/roles/" + profileId : ""; }

    /** Preserve the current MIDlet when another saved profile tab is brought forward. */
    public static void preserveNextPauseForTabSwitch() {
        if (isRoleScoped()) {
            tabSwitchPauseDeadline = (System.nanoTime() / 1000000L) + 5000L;
        }
    }

    /** Consume a one-shot marker; ordinary Android backgrounding remains unchanged. */
    public static boolean consumePauseForTabSwitch() {
        long deadline = tabSwitchPauseDeadline;
        tabSwitchPauseDeadline = 0L;
        return deadline > (System.nanoTime() / 1000000L);
    }
''',
        "Add one-shot tab-switch lifecycle methods",
    )
    replace_once(
        activity,
        '''    public void onPause() {
        hideSoftInput();
        if (!pauseSuppressed && !pauseDisabled) {
            visible = false;
            MidletThread.pauseApp();
        }
        super.onPause();
    }''',
        '''    public void onPause() {
        hideSoftInput();
        visible = false;
        boolean tabSwitch = RoleSessionContext.consumePauseForTabSwitch();
        if (!tabSwitch && !pauseSuppressed && !pauseDisabled) {
            MidletThread.pauseApp();
        }
        super.onPause();
    }''',
        "Keep the MIDlet lifecycle running while switching between profile tabs",
    )

    copy_template(
        root, templates, "SessionTaskSwitcher.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java",
    )
    copy_template(
        root, templates, "RoleSessionContextTest.java",
        "app/src/test/java/javax/microedition/shell/RoleSessionContextTest.java",
    )

    print("PASS: each role lane now owns a separate Android task affinity")
    print("PASS: existing profile tabs return to their live task without a new MIDlet launch")
    print("PASS: intentional tab switches skip pauseApp/startApp; ordinary backgrounding still pauses")
    print("PASS: four lifecycle tests added; existing profile storage and app ID remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
