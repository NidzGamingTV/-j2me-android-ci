#!/usr/bin/env python3
"""Keep one isolated Android task per RoleDeck profile for reliable tab switching."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import shutil


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    text = path.read_text(encoding="utf-8")
    actual = text.count(old)
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected} occurrence(s), found {actual} in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck single-task template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary patched Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    java = root / "app/src/main/java"
    manifest = root / "app/src/main/AndroidManifest.xml"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    manager = java / "ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # Keep MainActivity as the one visible Recents root. Each RoleSlot remains
    # a dedicated singleTask lane with its own taskAffinity and process. This is
    # required because cross-profile tab clicks must target the correct task.
    replace_once(
        manifest,
        'android:name=".MainActivity"\n            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize"\n'
        '            android:exported="true"\n            android:launchMode="singleTask">',
        'android:name=".MainActivity"\n            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize"\n'
        '            android:exported="true"\n            android:launchMode="singleTop">',
        "Keep MainActivity as a reusable single-top task root",
    )

    # Do not collapse RoleSlots into MainActivity's task. The switcher resolves
    # the target lane by its unique task root and calls AppTask.moveToFront().
    manifest_before = manifest.read_text(encoding="utf-8")
    for lane in range(1, 33):
        marker = f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"'
        pos = manifest_before.find(marker)
        if pos < 0:
            raise RuntimeError(f"RoleSlot{lane}Activity declaration is missing")
        start = manifest_before.rfind('<activity', 0, pos)
        end = manifest_before.find('>', pos)
        declaration = manifest_before[start:end + 1]
        required = (
            'android:launchMode="singleTask"',
            'android:taskAffinity="' + '
    # New games are pushed/reordered in the existing RoleDeck task. Do not use
    # CLEAR_TOP: that would destroy other live RoleSlot Activities above root.
    replace_once(
        config,
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Launch or restore the selected RoleSlot task without clearing another profile",
    )

    # Manager, Game Vault and Create Profile all return to the existing MainActivity
    # without clearing the running game Activities from the back stack.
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

    # Replace the task manager with an implementation that reorders Activities
    # inside the shared MainActivity task and hides only legacy RoleSlot-rooted tasks.
    task_switcher_path = java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java"
    copy_template(
        root,
        Path(__file__).resolve().parent.parent / "branding",
        "SessionTaskSwitcher.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java",
    )

    manifest_text = manifest.read_text(encoding="utf-8")
    main_start = manifest_text.find('android:name=".MainActivity"')
    if main_start < 0:
        raise RuntimeError("MainActivity declaration is missing")
    main_end = manifest_text.find('>', main_start)
    main_decl = manifest_text[manifest_text.rfind('<activity', 0, main_start):main_end + 1]
    if 'android:launchMode="singleTop"' not in main_decl:
        raise RuntimeError("MainActivity must be the singleTop root of the shared RoleDeck task")
    if 'android:launchMode="singleTask"' in main_decl:
        raise RuntimeError("MainActivity still uses singleTask and may clear the RoleDeck back stack")

    for lane in range(1, 33):
        marker = f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"'
        pos = manifest_text.find(marker)
        if pos < 0:
            raise RuntimeError(f"RoleSlot{lane}Activity declaration is missing")
        start = manifest_text.rfind('<activity', 0, pos)
        end = manifest_text.find('>', pos)
        declaration = manifest_text[start:end + 1]
        required = (
            'android:launchMode="singleTask"',
            'android:taskAffinity="' + '
    config_source = config.read_text(encoding="utf-8")
    if ('FLAG_ACTIVITY_REORDER_TO_FRONT' not in config_source\n            or 'FLAG_ACTIVITY_NEW_TASK' not in config_source\n            or 'FLAG_ACTIVITY_CLEAR_TOP' in config_source):
        raise RuntimeError("Config.startAppInRole must reorder, not clear, the shared task stack")
    if 'android:process=":role' not in manifest_text:
        raise RuntimeError("RoleSlot lane processes are missing from the manifest")
    manager_source = manager.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_CLEAR_TOP' in manager_source:
        raise RuntimeError("Session Hub / Game Vault navigation still clears the running profile back stack")
    if manager_source.count('FLAG_ACTIVITY_REORDER_TO_FRONT') < 3:
        raise RuntimeError("Manager, Game Vault and Create Profile navigation are not all using stack reordering")

    switcher_source = task_switcher_path.read_text(encoding="utf-8")
    if ('FLAG_ACTIVITY_REORDER_TO_FRONT' not in switcher_source\n            or 'FLAG_ACTIVITY_NEW_TASK' not in switcher_source):
        raise RuntimeError("SessionTaskSwitcher does not restore an existing RoleSlot in the shared stack")
    if 'isRoleLaneActivity(info.baseActivity, context)\n                    || isRoleLaneActivity(info.topActivity, context)' in switcher_source:
        raise RuntimeError("Legacy Recents cleanup might hide the unified MainActivity task")

    print("PASS: MainActivity is the single visible RoleDeck task root")
    print("PASS: all thirty-two RoleSlot Activities retain dedicated task affinities and singleTask roots")
    print("PASS: :role1 through :role32 Android processes remain isolated")
    print("PASS: profile switching uses target task lookup / NEW_TASK + REORDER_TO_FRONT and never CLEAR_TOP")
    print("PASS: Manager/Game Vault/Create Profile return to MainActivity without destroying independent RoleSlot tasks")
    print("PASS: all RoleSlot tasks stay hidden from Recents; MainActivity remains the only visible root")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
 + '{applicationId}.role' + str(lane) + '"',
            'android:excludeFromRecents="true"',
            f'android:process=":role{lane}"',
        )
        for token in required:
            if token not in declaration:
                raise RuntimeError(
                    f"RoleSlot{lane}Activity lost dedicated-task invariant: {token}"
                )

    # New games are pushed/reordered in the existing RoleDeck task. Do not use
    # CLEAR_TOP: that would destroy other live RoleSlot Activities above root.
    replace_once(
        config,
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Launch or restore an in-stack RoleSlot without clearing other profiles",
    )

    # Manager, Game Vault and Create Profile all return to the existing MainActivity
    # without clearing the running game Activities from the back stack.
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

    # Replace the task manager with an implementation that reorders Activities
    # inside the shared MainActivity task and hides only legacy RoleSlot-rooted tasks.
    task_switcher_path = java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java"
    copy_template(
        root,
        Path(__file__).resolve().parent.parent / "branding",
        "SessionTaskSwitcher.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java",
    )

    manifest_text = manifest.read_text(encoding="utf-8")
    main_start = manifest_text.find('android:name=".MainActivity"')
    if main_start < 0:
        raise RuntimeError("MainActivity declaration is missing")
    main_end = manifest_text.find('>', main_start)
    main_decl = manifest_text[manifest_text.rfind('<activity', 0, main_start):main_end + 1]
    if 'android:launchMode="singleTop"' not in main_decl:
        raise RuntimeError("MainActivity must be the singleTop root of the shared RoleDeck task")
    if 'android:launchMode="singleTask"' in main_decl:
        raise RuntimeError("MainActivity still uses singleTask and may clear the RoleDeck back stack")

    for lane in range(1, 33):
        marker = f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"'
        pos = manifest_text.find(marker)
        if pos < 0:
            raise RuntimeError(f"RoleSlot{lane}Activity declaration is missing")
        start = manifest_text.rfind('<activity', 0, pos)
        end = manifest_text.find('>', pos)
        declaration = manifest_text[start:end + 1]
        if 'android:launchMode="singleTop"' not in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity must be singleTop in the shared task")
        if 'android:taskAffinity=' in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity still has a separate task affinity")
        if 'android:excludeFromRecents=' in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity should not be a separate Recents root")
        if f'android:process=":role{lane}"' not in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity lost its isolated :role{lane} process")

    config_source = config.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_REORDER_TO_FRONT' not in config_source or 'FLAG_ACTIVITY_CLEAR_TOP' in config_source:
        raise RuntimeError("Config.startAppInRole must reorder, not clear, the shared task stack")
    if 'android:process=":role' not in manifest_text:
        raise RuntimeError("RoleSlot lane processes are missing from the manifest")
    manager_source = manager.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_CLEAR_TOP' in manager_source:
        raise RuntimeError("Session Hub / Game Vault navigation still clears the running profile back stack")
    if manager_source.count('FLAG_ACTIVITY_REORDER_TO_FRONT') < 3:
        raise RuntimeError("Manager, Game Vault and Create Profile navigation are not all using stack reordering")

    switcher_source = task_switcher_path.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_REORDER_TO_FRONT' not in switcher_source:
        raise RuntimeError("SessionTaskSwitcher does not restore an existing RoleSlot in the shared stack")
    if 'isRoleLaneActivity(info.baseActivity, context)\n                    || isRoleLaneActivity(info.topActivity, context)' in switcher_source:
        raise RuntimeError("Legacy Recents cleanup might hide the unified MainActivity task")

    print("PASS: MainActivity is the single visible RoleDeck task root")
    print("PASS: all thirty-two RoleSlot Activities share the application task affinity")
    print("PASS: :role1 through :role32 Android processes remain isolated")
    print("PASS: profile switching uses REORDER_TO_FRONT and never CLEAR_TOP")
    print("PASS: Manager/Game Vault/Create Profile return within the same task without destroying live sessions")
    print("PASS: legacy task cleanup only targets old RoleSlot-rooted tasks")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
 + '{applicationId}.role' + str(lane) + '"',
            'android:excludeFromRecents="true"',
            f'android:process=":role{lane}"',
        )
        for token in required:
            if token not in declaration:
                raise RuntimeError(
                    f"RoleSlot{lane}Activity lost dedicated-task invariant: {token}"
                )

    config_source = config.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_REORDER_TO_FRONT' not in config_source or 'FLAG_ACTIVITY_CLEAR_TOP' in config_source:
        raise RuntimeError("Config.startAppInRole must reorder, not clear, the shared task stack")
    if 'android:process=":role' not in manifest_text:
        raise RuntimeError("RoleSlot lane processes are missing from the manifest")
    manager_source = manager.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_CLEAR_TOP' in manager_source:
        raise RuntimeError("Session Hub / Game Vault navigation still clears the running profile back stack")
    if manager_source.count('FLAG_ACTIVITY_REORDER_TO_FRONT') < 3:
        raise RuntimeError("Manager, Game Vault and Create Profile navigation are not all using stack reordering")

    switcher_source = task_switcher_path.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_REORDER_TO_FRONT' not in switcher_source:
        raise RuntimeError("SessionTaskSwitcher does not restore an existing RoleSlot in the shared stack")
    if 'isRoleLaneActivity(info.baseActivity, context)\n                    || isRoleLaneActivity(info.topActivity, context)' in switcher_source:
        raise RuntimeError("Legacy Recents cleanup might hide the unified MainActivity task")

    print("PASS: MainActivity is the single visible RoleDeck task root")
    print("PASS: all thirty-two RoleSlot Activities share the application task affinity")
    print("PASS: :role1 through :role32 Android processes remain isolated")
    print("PASS: profile switching uses REORDER_TO_FRONT and never CLEAR_TOP")
    print("PASS: Manager/Game Vault/Create Profile return within the same task without destroying live sessions")
    print("PASS: legacy task cleanup only targets old RoleSlot-rooted tasks")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
 + '{applicationId}.role' + str(lane) + '"',
            'android:excludeFromRecents="true"',
            f'android:process=":role{lane}"',
        )
        for token in required:
            if token not in declaration:
                raise RuntimeError(
                    f"RoleSlot{lane}Activity lost dedicated-task invariant: {token}"
                )

    # New games are pushed/reordered in the existing RoleDeck task. Do not use
    # CLEAR_TOP: that would destroy other live RoleSlot Activities above root.
    replace_once(
        config,
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        'intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);',
        "Launch or restore an in-stack RoleSlot without clearing other profiles",
    )

    # Manager, Game Vault and Create Profile all return to the existing MainActivity
    # without clearing the running game Activities from the back stack.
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

    # Replace the task manager with an implementation that reorders Activities
    # inside the shared MainActivity task and hides only legacy RoleSlot-rooted tasks.
    task_switcher_path = java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java"
    copy_template(
        root,
        Path(__file__).resolve().parent.parent / "branding",
        "SessionTaskSwitcher.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java",
    )

    manifest_text = manifest.read_text(encoding="utf-8")
    main_start = manifest_text.find('android:name=".MainActivity"')
    if main_start < 0:
        raise RuntimeError("MainActivity declaration is missing")
    main_end = manifest_text.find('>', main_start)
    main_decl = manifest_text[manifest_text.rfind('<activity', 0, main_start):main_end + 1]
    if 'android:launchMode="singleTop"' not in main_decl:
        raise RuntimeError("MainActivity must be the singleTop root of the shared RoleDeck task")
    if 'android:launchMode="singleTask"' in main_decl:
        raise RuntimeError("MainActivity still uses singleTask and may clear the RoleDeck back stack")

    for lane in range(1, 33):
        marker = f'android:name="javax.microedition.shell.RoleSlot{lane}Activity"'
        pos = manifest_text.find(marker)
        if pos < 0:
            raise RuntimeError(f"RoleSlot{lane}Activity declaration is missing")
        start = manifest_text.rfind('<activity', 0, pos)
        end = manifest_text.find('>', pos)
        declaration = manifest_text[start:end + 1]
        if 'android:launchMode="singleTop"' not in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity must be singleTop in the shared task")
        if 'android:taskAffinity=' in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity still has a separate task affinity")
        if 'android:excludeFromRecents=' in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity should not be a separate Recents root")
        if f'android:process=":role{lane}"' not in declaration:
            raise RuntimeError(f"RoleSlot{lane}Activity lost its isolated :role{lane} process")

    config_source = config.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_REORDER_TO_FRONT' not in config_source or 'FLAG_ACTIVITY_CLEAR_TOP' in config_source:
        raise RuntimeError("Config.startAppInRole must reorder, not clear, the shared task stack")
    if 'android:process=":role' not in manifest_text:
        raise RuntimeError("RoleSlot lane processes are missing from the manifest")
    manager_source = manager.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_CLEAR_TOP' in manager_source:
        raise RuntimeError("Session Hub / Game Vault navigation still clears the running profile back stack")
    if manager_source.count('FLAG_ACTIVITY_REORDER_TO_FRONT') < 3:
        raise RuntimeError("Manager, Game Vault and Create Profile navigation are not all using stack reordering")

    switcher_source = task_switcher_path.read_text(encoding="utf-8")
    if 'FLAG_ACTIVITY_REORDER_TO_FRONT' not in switcher_source:
        raise RuntimeError("SessionTaskSwitcher does not restore an existing RoleSlot in the shared stack")
    if 'isRoleLaneActivity(info.baseActivity, context)\n                    || isRoleLaneActivity(info.topActivity, context)' in switcher_source:
        raise RuntimeError("Legacy Recents cleanup might hide the unified MainActivity task")

    print("PASS: MainActivity is the single visible RoleDeck task root")
    print("PASS: all thirty-two RoleSlot Activities share the application task affinity")
    print("PASS: :role1 through :role32 Android processes remain isolated")
    print("PASS: profile switching uses REORDER_TO_FRONT and never CLEAR_TOP")
    print("PASS: Manager/Game Vault/Create Profile return within the same task without destroying live sessions")
    print("PASS: legacy task cleanup only targets old RoleSlot-rooted tasks")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
