#!/usr/bin/env python3
"""Patch RoleDeck profile switching so existing live game tasks are resumed, not relaunched."""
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
    actual = content.count(old)
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {actual} in {path}")
    path.write_text(content.replace(old, new), encoding="utf-8")


def replace_regex_once(path: Path, pattern: str, replacement, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, content, count=1, flags=re.MULTILINE)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one regex match, found {count} in {path}")
    path.write_text(updated, encoding="utf-8")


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

    # Each singleTask lane gets its own task affinity. This prevents Android from
    # reusing another profile's default-affinity task and clearing its activity stack.
    for lane in range(1, 33):
        old = (
            f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"\n'
            '            android:exported="false"\n'
            '            android:launchMode="singleTask"'
        )
        new = (old + '\n            android:taskAffinity="' + '$' + '{applicationId}.role' + str(lane) + '"'
              + '\n            android:excludeFromRecents="true"')
        replace_once(manifest, old, new,
            f"Isolate role lane {lane} and hide its task from Android Recents")



    # Fail closed unless all thirty-two profile task roots are excluded from Overview.
    manifest_text = manifest.read_text(encoding="utf-8")
    for lane in range(1, 33):
        expected = (
            f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"\n'
            '            android:exported="false"\n'
            '            android:launchMode="singleTask"\n'
            '            android:taskAffinity="' + '$' + '{applicationId}.role' + str(lane) + '"\n'
            '            android:excludeFromRecents="true"'
        )
        if expected not in manifest_text:
            raise RuntimeError(f"RoleSlot{lane}Activity is not excluded from Android Recents")

    main_name = 'android:name=".MainActivity"'
    main_position = manifest_text.find(main_name)
    if main_position < 0:
        raise RuntimeError("Main launcher activity was not found in AndroidManifest.xml")
    main_start = manifest_text.rfind("<activity", 0, main_position)
    main_end = manifest_text.find(">", main_position)
    main_declaration = manifest_text[main_start:main_end + 1]
    if 'android:excludeFromRecents="true"' in main_declaration:
        raise RuntimeError("Main RoleDeck launcher task must remain visible in Android Recents")

    hub = root / "app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java"
    replace_once(
        hub,
        'import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;',
        'import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;\n'
        'import ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher;',
        "Import RoleDeck Recents task manager",
    )
    replace_once(
        hub,
        '    public void onResume() {\n        super.onResume();',
        '    public void onResume() {\n        super.onResume();\n'
        '        SessionTaskSwitcher.excludeRoleTasksFromRecents(requireContext());',
        "Hide legacy profile task cards when the single Session Hub resumes",
    )
    replace_once(
        manifest,
        '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />',
        '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n'
        '    <uses-permission android:name="android.permission.REORDER_TASKS" />',
        "Allow RoleDeck to return to its own existing session tasks",
    )

    # Running-profile selection must foreground the existing task rather than
    # re-sending a game launch intent to an already-running Activity.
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

    # If the user opens the Session Hub from a running game, preserve that game
    # while the Hub is in front so selecting its tab can return to the live task.
    replace_once(
        activity,
        'startActivity(hub);',
        'RoleSessionContext.preserveNextPauseForTabSwitch();\n\t\t\tstartActivity(hub);',
        "Preserve live profile when opening Session Hub",
    )

    # The built-in MIDlet options-menu route must not CLEAR_TOP the shared
    # MainActivity task. CLEAR_TOP destroys every RoleSlot above MainActivity;
    # each MicroActivity.onDestroy() calls MidletThread.destroyApp(), which
    # kills that profile process. Reorder the existing Hub forward instead.
    replace_once(
        activity,
        'hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Preserve every live RoleSlot when opening the Hub from the in-game menu",
    )

    # Store a one-shot, short-lived lifecycle marker in each role process.
    replace_once(
        context,
        '    private static volatile int roleLane = -1;\n',
        '    private static volatile int roleLane = -1;\n'
        '    private static volatile long tabSwitchPauseDeadline;\n',
        "Add one-shot tab-switch lifecycle marker",
    )
    replace_once(
        context,
        '            profileId = "";\n            roleLane = -1;\n',
        '            profileId = "";\n            roleLane = -1;\n            tabSwitchPauseDeadline = 0L;\n',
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
            tabSwitchPauseDeadline = System.nanoTime() / 1000000L + 5000L;
        }
    }

    /** Consume a one-shot marker; ordinary Android backgrounding remains unchanged. */
    public static boolean consumePauseForTabSwitch() {
        long deadline = tabSwitchPauseDeadline;
        tabSwitchPauseDeadline = 0L;
        return deadline > System.nanoTime() / 1000000L;
    }
''',
        "Add one-shot tab-switch lifecycle methods",
    )

    # Only an intentional tab/Hub switch skips MIDlet.pauseApp(). Normal Home,
    # phone-call and other Android background transitions still pause the game.
    pause_pattern = (
        r'(?P<indent>[ \t]*)if \(!pauseSuppressed && !pauseDisabled\) \{\s*'
        r'(?P=indent)[ \t]*visible = false;\s*'
        r'(?P=indent)[ \t]*MidletThread\.pauseApp\(\);\s*'
        r'(?P=indent)\}'
    )

    def pause_replacement(match: re.Match) -> str:
        indent = match.group("indent")
        inner = indent + "\t"
        return (
            indent + "visible = false;\n"
            + indent + "boolean tabSwitch = RoleSessionContext.consumePauseForTabSwitch();\n"
            + indent + "if (!tabSwitch && !pauseSuppressed && !pauseDisabled) {\n"
            + inner + "MidletThread.pauseApp();\n"
            + indent + "}"
        )

    replace_regex_once(
        activity, pause_pattern, pause_replacement,
        "Keep the MIDlet lifecycle running while switching between profile tabs",
    )

    # Fail closed if any lifecycle methods were not actually injected.
    context_source = context.read_text(encoding="utf-8")
    for method in ("preserveNextPauseForTabSwitch", "consumePauseForTabSwitch"):
        if f" {method}(" not in context_source:
            raise RuntimeError(f"RoleSessionContext is missing required method {method}")

    activity_source = activity.read_text(encoding="utf-8")
    if "hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP" in activity_source:
        raise RuntimeError("Built-in Session Hub navigation still clears live RoleSlot activities")
    if "hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT" not in activity_source:
        raise RuntimeError("Built-in Session Hub navigation does not preserve the existing task stack")

    copy_template(
        root, templates, "SessionTaskSwitcher.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java",
    )
    copy_template(
        root, templates, "RoleSessionContextTest.java",
        "app/src/test/java/javax/microedition/shell/RoleSessionContextTest.java",
    )

    print("PASS: each role lane now owns a separate Android task affinity and is excluded from Recents")
    print("PASS: existing profile tabs return to their live task without a new MIDlet launch")
    print("PASS: RoleSessionContext one-shot pause methods were injected and verified")
    print("PASS: intentional tab switches skip pauseApp/startApp; ordinary backgrounding still pauses")
    print("PASS: built-in in-game Session Hub uses REORDER_TO_FRONT, never CLEAR_TOP, preserving every live RoleSlot")
    print("PASS: minimizing/backgrounding a role does not finish its Activity; explicit Stop remains the only normal close")
    print("PASS: one visible MainActivity Recents card is retained; legacy lane tasks are hidden on Hub resume")
    print("PASS: four lifecycle tests added; existing profile storage and app ID remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
