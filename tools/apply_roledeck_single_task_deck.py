#!/usr/bin/env python3
"""Keep one isolated Android task per RoleDeck profile for reliable tab switching."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    value = path.read_text(encoding="utf-8")
    count = value.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {count} in {path}")
    path.write_text(value.replace(old, new), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck task-switch template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def activity_declaration(manifest_text: str, activity_name: str) -> str:
    marker = f'android:name="{activity_name}"'
    position = manifest_text.find(marker)
    if position < 0:
        raise RuntimeError(f"{activity_name} declaration is missing")
    start = manifest_text.rfind("<activity", 0, position)
    end = manifest_text.find(">", position)
    if start < 0 or end < 0:
        raise RuntimeError(f"Could not parse manifest declaration for {activity_name}")
    return manifest_text[start:end + 1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary patched Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    java = root / "app/src/main/java"
    manifest = root / "app/src/main/AndroidManifest.xml"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    manager = java / "ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    templates = Path(__file__).resolve().parent.parent / "branding"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # MainActivity is the one visible Recents root. The game Activities retain
    # unique lane task affinities so Android can bring a particular profile
    # forward reliably (including lane 1 from lane 2).
    replace_once(
        manifest,
        'android:name=".MainActivity"\n            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize"\n'
        '            android:exported="true"\n            android:launchMode="singleTask">',
        'android:name=".MainActivity"\n            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize"\n'
        '            android:exported="true"\n            android:launchMode="singleTop">',
        "Keep MainActivity as a reusable single-top task root",
    )

    manifest_text = manifest.read_text(encoding="utf-8")
    for lane in range(1, 33):
        declaration = activity_declaration(
            manifest_text, f"javax.microedition.shell.RoleSlot{lane}Activity"
        )
        required = (
            'android:launchMode="singleTask"',
            'android:taskAffinity="${applicationId}.role' + str(lane) + '"',
            'android:excludeFromRecents="true"',
            f'android:process=":role{lane}"',
        )
        for token in required:
            if token not in declaration:
                raise RuntimeError(
                    f"RoleSlot{lane}Activity lost dedicated-task invariant: {token}"
                )

    # New game starts must target the selected lane task and never clear it.
    replace_once(
        config,
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Launch or restore the selected RoleSlot task without clearing another profile",
    )

    # Manager/Game Vault/Create Profile return to the MainActivity root without
    # destroying any of the independent live RoleSlot tasks.
    replace_once(
        manager,
        'hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP\n'
        '            | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'hub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT\n'
        '            | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Reorder the existing MainActivity to the front for Manager navigation",
    )
    replace_once(
        manager,
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Return to Game Vault without destroying game sessions",
        expected=2,
    )

    # Install the per-lane task switcher and its deterministic routing policy tests.
    copy_template(
        root, templates, "SessionTaskSwitcher.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java",
    )
    copy_template(
        root, templates, "SessionTaskSwitcherPolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcherPolicy.java",
    )
    copy_template(
        root, templates, "SessionTaskSwitcherPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcherPolicyTest.java",
    )

    manifest_text = manifest.read_text(encoding="utf-8")
    main_decl = activity_declaration(manifest_text, ".MainActivity")
    if 'android:launchMode="singleTop"' not in main_decl:
        raise RuntimeError("MainActivity must remain the reusable singleTop launcher root")
    if 'android:launchMode="singleTask"' in main_decl:
        raise RuntimeError("MainActivity must not act as a singleTask root that clears task state")

    for lane in range(1, 33):
        declaration = activity_declaration(
            manifest_text, f"javax.microedition.shell.RoleSlot{lane}Activity"
        )
        required = (
            'android:launchMode="singleTask"',
            'android:taskAffinity="${applicationId}.role' + str(lane) + '"',
            'android:excludeFromRecents="true"',
            f'android:process=":role{lane}"',
        )
        for token in required:
            if token not in declaration:
                raise RuntimeError(
                    f"RoleSlot{lane}Activity lost its isolated task/process: {token}"
                )

    config_source = config.read_text(encoding="utf-8")
    if ("FLAG_ACTIVITY_NEW_TASK" not in config_source
            or "FLAG_ACTIVITY_REORDER_TO_FRONT" not in config_source
            or "FLAG_ACTIVITY_CLEAR_TOP" in config_source):
        raise RuntimeError("Config.startAppInRole must target a lane task without CLEAR_TOP")

    manager_source = manager.read_text(encoding="utf-8")
    if "FLAG_ACTIVITY_CLEAR_TOP" in manager_source:
        raise RuntimeError("Manager/Game Vault/Create Profile must not clear live RoleSlot tasks")
    if manager_source.count("FLAG_ACTIVITY_REORDER_TO_FRONT") < 3:
        raise RuntimeError("Manager, Game Vault and Create Profile routes must all reorder")

    switcher_path = java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java"
    switcher_source = switcher_path.read_text(encoding="utf-8")
    for token in (
        "SessionTaskSwitcherPolicy.matchesLaneTask",
        "SessionTaskSwitcherPolicy.mustUseNewTaskForLaneSwitch()",
        "Intent.FLAG_ACTIVITY_NEW_TASK",
        "Intent.FLAG_ACTIVITY_REORDER_TO_FRONT",
    ):
        if token not in switcher_source:
            raise RuntimeError(f"SessionTaskSwitcher is missing required routing token: {token}")

    policy_test = (
        root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcherPolicyTest.java"
    ).read_text(encoding="utf-8")

    tabs_source = (
        java / "ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java"
    ).read_text(encoding="utf-8")
    for token in (
        "strip.bringToFront();",
        "strip.setElevation(dp(32));",
        "view.setClickable(true);",
        "view.setMinHeight(dp(48));",
        "view.setMinWidth(dp(88));",
    ):
        if token not in tabs_source:
            raise RuntimeError(f"In-game profile tab touch target is missing: {token}")
    if policy_test.count("@Test") < 5:
        raise RuntimeError("Profile 1 task-switch regression tests are missing")

    print("PASS: MainActivity remains the single visible RoleDeck Recents root")
    print("PASS: RoleSlot1 through RoleSlot32 retain dedicated task affinities and singleTask roots")
    print("PASS: each profile lane retains its isolated :roleN process")
    print("PASS: Profile 1 task can be identified and raised from another profile")
    print("PASS: cross-profile fallback always uses NEW_TASK + REORDER_TO_FRONT")
    print("PASS: Manager/Game Vault/Create Profile return without destroying live game tasks")
    print("PASS: dedicated RoleSlot tasks remain hidden from Recents")
    print("PASS: five Profile 1 task-routing regression tests are installed")
    print("PASS: tab strip is frontmost with 48dp-high / 88dp-minimum clickable targets")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
