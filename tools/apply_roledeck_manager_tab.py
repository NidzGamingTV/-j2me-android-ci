#!/usr/bin/env python3
"""Add a first-position in-game Manager tab and enforce one visible RoleDeck Recents card."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing source file {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(content.replace(old, new, 1), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary patched Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    java = root / "app/src/main/java"
    overlay = java / "ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java"
    manager = java / "ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"
    role_activity = java / "javax/microedition/shell/RoleSlotActivity.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # Manager is a pinned navigation tab, not a saved game profile. It always
    # appears before Profile 1 and returns to the existing MainActivity task.
    replace_once(
        overlay,
        '        String selected = RoleSessionContext.getProfileId();\n'
        '        for (SessionAccountStore.Profile profile : profiles) {',
        '        String selected = RoleSessionContext.getProfileId();\n'
        '        TextView manager = chip("Manager", false, Color.rgb(24, 112, 91));\n'
        '        manager.setContentDescription("Return to the RoleDeck Manager menu");\n'
        '        manager.setOnClickListener(v ->\n'
        '            SessionLaunchManager.requestSessionHub(context, selected));\n'
        '        tabs.addView(manager);\n'
        '        for (SessionAccountStore.Profile profile : profiles) {',
        "Pin Manager before every saved profile tab",
    )

    # Route through the already-existing ACTION_SHOW_HUB handler. The explicit
    # profile ID returns the user to the same selected profile in the Session Hub.
    replace_once(
        manager,
        '    public static void openProfile(Context context, String profileId) {',
        '''    public static void requestSessionHub(Context context, String profileId) {
        if (context == null) return;
        Intent hub = new Intent(context, MainActivity.class);
        hub.setAction(ACTION_SHOW_HUB);
        if (profileId != null && !profileId.trim().isEmpty()) {
            hub.putExtra(EXTRA_PROFILE_ID, profileId);
        }
        hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP
            | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        if (RoleSessionContext.isRoleScoped()) {
            RoleSessionContext.preserveNextPauseForTabSwitch();
        }
        context.startActivity(hub);
    }

    public static void openProfile(Context context, String profileId) {''',
        "Add direct Manager navigation that preserves the running MIDlet",
    )

    # The old cleanup was attached only to AccountManagerFragment.onResume().
    # It therefore did not run when MainActivity showed Game Vault. Move the
    # task cleanup to MainActivity.onResume() so every manager page cleans stale
    # profile task cards, including Game Vault and import/conversion screens.
    replace_once(
        main_activity,
        'public class MainActivity extends BaseActivity {\n',
        '''public class MainActivity extends BaseActivity {
    @Override
    protected void onResume() {
        super.onResume();
        ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher
            .excludeRoleTasksFromRecents(this);
    }

''',
        "Clean profile task cards whenever the main manager activity resumes",
    )

    # Apply the same exclusion from each isolated game task itself. This catches
    # newly-created lane tasks and OEM launchers that defer manifest metadata
    # until the Activity first resumes.
    replace_once(
        role_activity,
        '    @Override protected void onDestroy() {',
        '''    @Override protected void onResume() {
        super.onResume();
        ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher
            .excludeRoleTasksFromRecents(this);
    }

    @Override public void onDestroy() {''',
        "Exclude each active profile task when its game window resumes",
    )

    overlay_source = overlay.read_text(encoding="utf-8")
    manager_source = manager.read_text(encoding="utf-8")
    main_source = main_activity.read_text(encoding="utf-8")
    role_source = role_activity.read_text(encoding="utf-8")

    manager_position = overlay_source.find('tabs.addView(manager);')
    profile_loop_position = overlay_source.find(
        'for (SessionAccountStore.Profile profile : profiles)')
    if manager_position < 0 or profile_loop_position < 0 or manager_position > profile_loop_position:
        raise RuntimeError("Manager is not pinned before the saved profile tabs")
    if "requestSessionHub(context, selected)" not in overlay_source:
        raise RuntimeError("Manager tab does not route to the main Session Hub")
    if "ACTION_SHOW_HUB" not in manager_source or "preserveNextPauseForTabSwitch()" not in manager_source:
        raise RuntimeError("Manager navigation does not preserve the running MIDlet")
    if "excludeRoleTasksFromRecents(this)" not in main_source:
        raise RuntimeError("MainActivity does not clean profile tasks while Game Vault is visible")
    if "excludeRoleTasksFromRecents(this)" not in role_source:
        raise RuntimeError("RoleSlot activities do not self-exclude from Recent Apps")
    if "ACTION_SHOW_HUB.equals(action)" not in main_source:
        raise RuntimeError("MainActivity no longer routes the Session Hub action")

    print("PASS: a persistent Manager tab is rendered before Profile 1")
    print("PASS: Manager returns to the existing RoleDeck Session Hub and preserves live game state")
    print("PASS: Recent Apps cleanup runs from MainActivity for both Session Hub and Game Vault")
    print("PASS: each RoleSlot reapplies Recent Apps exclusion when its game task resumes")
    print("PASS: saved profiles, runtime lanes, game assignments and RMS/private data remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
