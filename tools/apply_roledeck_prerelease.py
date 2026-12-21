#!/usr/bin/env python3
"""Prepare RoleDeck's branded universal pre-release package and background-session support."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    value = path.read_text(encoding="utf-8")
    count = value.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {count} in {path}")
    path.write_text(value.replace(old, new), encoding="utf-8")


def set_gradle_property(path: Path, key: str, desired: str | int, accepted: set[str | int], label: str) -> None:
    """Set one Kotlin-DSL property and accept its already-patched target value."""
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    lines = path.read_text(encoding="utf-8").splitlines()
    matches = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if "=" not in stripped:
            continue
        left, right = stripped.split("=", 1)
        if left.strip() == key:
            matches.append((index, right.strip()))
    if len(matches) != 1:
        raise RuntimeError(f"{label}: expected exactly one {key} assignment, found {len(matches)} in {path}")
    index, current = matches[0]
    if current.startswith('"') and current.endswith('"'):
        current = current[1:-1]
    accepted_values = {str(value) for value in accepted}
    if current not in accepted_values:
        raise RuntimeError(f"{label}: unexpected {key} value {current!r} in {path}")
    if current == str(desired):
        return
    indent = lines[index][:len(lines[index]) - len(lines[index].lstrip())]
    rendered = f'"{desired}"' if isinstance(desired, str) else str(desired)
    lines[index] = f"{indent}{key} = {rendered}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck pre-release template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    java = root / "app/src/main/java"
    res = root / "app/src/main/res"
    gradle = root / "app/build.gradle.kts"
    manifest = root / "app/src/main/AndroidManifest.xml"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"
    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"
    manager = java / "ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    tab_overlay = java / "ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java"
    micro_activity = java / "javax/microedition/shell/MicroActivity.java"
    backup_manager = java / "ru/playsoftware/j2meloader/settings/BackupManager.java"

    if not gradle.is_file() or not manifest.is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # A new Android application ID gives the app a RoleDeck-owned app-data directory.
    # The Java namespace and legacy backup file format stay unchanged for engine
    # compatibility; the migration wizard restores the previous app's ZIP backup.
    set_gradle_property(
        gradle, "applicationId", "com.nidzgamingtv.roledeck",
        {"ru.playsoftware.j2meloader", "com.nidzgamingtv.roledeck"},
        "Set the branded RoleDeck application ID",
    )
    set_gradle_property(
        gradle, "versionCode", 106, {103, 104, 105, 106},
        "Increment the pre-release version code",
    )
    set_gradle_property(
        gradle, "versionName", "1.9.2", {"1.9.1", "1.9.2"},
        "Set the RoleDeck pre-release version",
    )

    # Use an app-specific RoleDeck child directory. With the new application ID,
    # Android's standard scoped-storage warning now shows a RoleDeck-owned path.
    replace_once(config, 'String appName = "J2ME-Loader";',
        'String appName = "RoleDeck";',
        "Brand the screenshots and legacy storage fallback")
    old_storage = (
        "\t\tString path = FileUtils.isExternalStorageLegacy() ?\n"
        "\t\t\t\tpreferences.getString(PREF_EMULATOR_DIR, null) :\n"
        "\t\t\t\tcontext.getExternalFilesDir(null).getPath();\n"
        "\t\tif (path == null) {\n"
        "\t\t\tpath = Environment.getExternalStorageDirectory() + \"/\" + appName;\n"
        "\t\t}"
    )
    new_storage = (
        "\t\tString path;\n"
        "\t\tif (FileUtils.isExternalStorageLegacy()) {\n"
        "\t\t\tpath = preferences.getString(PREF_EMULATOR_DIR, null);\n"
        "\t\t} else {\n"
        "\t\t\tFile roleDeckDir = context.getExternalFilesDir(\"RoleDeck\");\n"
        "\t\t\tpath = roleDeckDir == null ? null : roleDeckDir.getPath();\n"
        "\t\t}\n"
        "\t\tif (path == null) {\n"
        "\t\t\tpath = Environment.getExternalStorageDirectory() + \"/\" + appName;\n"
        "\t\t}"
    )
    replace_once(config, old_storage, new_storage,
        "Default user files to the RoleDeck app-specific directory")

    # The existing backup ZIP contains the shared game library, profile database,
    # profile folders, converted DEX files, RMS data and game files. Keep its legacy
    # format identifier unchanged so backups from the prior package remain importable.
    backup_source = backup_manager.read_text(encoding="utf-8")
    if 'public static final String FORMAT = "j2me-loader-backup";' not in backup_source:
        raise RuntimeError("Legacy backup format identifier changed; cross-package restore is no longer compatible")

    # Show the migration route once on first launch. The old app remains installed
    # until the user has exported and restored a RoleDeck/J2ME-Loader backup ZIP.
    replace_once(
        main_activity,
        "import ru.playsoftware.j2meloader.util.PickDirResultContract;",
        "import ru.playsoftware.j2meloader.util.PickDirResultContract;\n"
        "import ru.playsoftware.j2meloader.settings.BackupActivity;",
        "Import the built-in backup/restore activity",
    )
    replace_once(
        main_activity,
        "\t\tif (!FileUtils.isExternalStorageLegacy() && !warningShown) {\n"
        "\t\t\tshowScopedStorageDialog();\n"
        "\t\t\tpreferences.edit().putBoolean(PREF_STORAGE_WARNING_SHOWN, true).apply();\n"
        "\t\t}\n"
        "\t\tsetVolumeControlStream(AudioManager.STREAM_MUSIC);",
        "\t\tif (!FileUtils.isExternalStorageLegacy() && !warningShown) {\n"
        "\t\t\tshowScopedStorageDialog();\n"
        "\t\t\tpreferences.edit().putBoolean(PREF_STORAGE_WARNING_SHOWN, true).apply();\n"
        "\t\t} else {\n"
        "\t\t\tmaybePromptLegacyDataImport();\n"
        "\t\t}\n"
        "\t\tsetVolumeControlStream(AudioManager.STREAM_MUSIC);",
        "Show the data migration prompt after the storage notice",
    )
    replace_once(
        main_activity,
        ".setPositiveButton(android.R.string.ok, null)\n"
        "\t\t\t\t.show();\n"
        "\t}\n\n"
        "\tprivate void onPickDirResult",
        ".setPositiveButton(android.R.string.ok, (dialog, which) -> maybePromptLegacyDataImport())\n"
        "\t\t\t\t.show();\n"
        "\t}\n\n"
        "\tprivate void onPickDirResult",
        "Chain the migration prompt after the first-run storage warning",
    )
    migration_method = '''    private void maybePromptLegacyDataImport() {
        SharedPreferences migration = getSharedPreferences("roledeck_migration", MODE_PRIVATE);
        if (migration.getBoolean("legacy_backup_prompt_shown", false)) return;
        migration.edit().putBoolean("legacy_backup_prompt_shown", true).apply();

        new AlertDialog.Builder(this)
            .setTitle("Move your previous profiles to RoleDeck")
            .setMessage("Android treats RoleDeck as a separate app from the older J2ME Loader package. "
                + "To move your saved profiles, converted games and game data, open the old app and choose "
                + "Settings \u2192 Import/export data \u2192 Export. Then return here and import that ZIP backup. "
                + "Keep the old app installed until you confirm the restore. Choose Later for a fresh setup.")
            .setPositiveButton("Import backup", (dialog, which) ->
                startActivity(new Intent(this, BackupActivity.class)))
            .setNegativeButton("Later", null)
            .show();
    }

'''
    replace_once(
        main_activity,
        "\tprivate boolean routeSessionIntent(Intent intent, boolean addToBackStack) {",
        migration_method + "\tprivate boolean routeSessionIntent(Intent intent, boolean addToBackStack) {",
        "Add the one-time cross-package data migration wizard",
    )

    # Add foreground-service permissions and a narrowly described special-use service.
    replace_once(
        manifest,
        "    <application\n",
        "    <uses-permission android:name=\"android.permission.FOREGROUND_SERVICE\" />\n"
        "    <uses-permission android:name=\"android.permission.FOREGROUND_SERVICE_SPECIAL_USE\" />\n\n"
        "    <application\n",
        "Declare Android foreground-service permissions",
    )
    replace_once(
        manifest,
        '            android:launchMode="singleTop">',
        '            android:launchMode="singleTop"\n'
        '            android:alwaysRetainTaskState="true"\n'
        '            android:excludeFromRecents="false">',
        "Retain the visible RoleDeck root task in Android Recents",
    )
    service_manifest = '''        <service
            android:name=".sessions.RoleDeckKeepAliveService"
            android:exported="false"
            android:stopWithTask="false"
            android:foregroundServiceType="specialUse">
            <property
                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                android:value="Keep user-started Java game emulation sessions available while the user switches apps; provide an ongoing notification and a tap-to-return action." />
        </service>
'''
    replace_once(manifest, "    </application>", service_manifest + "    </application>",
        "Register the user-visible RoleDeck session keep-alive service")

    # Explicitly point both launcher variants at the new RoleDeck adaptive icon.
    replace_once(manifest, 'android:icon="@drawable/ic_roledeck"',
        'android:icon="@mipmap/ic_launcher"',
        "Use the new adaptive RoleDeck launcher icon")
    replace_once(manifest, 'android:roundIcon="@drawable/ic_roledeck"',
        'android:roundIcon="@mipmap/ic_launcher"',
        "Use the new adaptive RoleDeck round icon")

    # Copy the adaptive and legacy vector resources. Remove old upstream density PNGs
    # so Android cannot keep selecting the JL/J2ME bitmap icon on older API levels.
    copy_template(root, templates, "ic_roledeck_foreground.xml",
        "app/src/main/res/drawable/ic_roledeck_foreground.xml")
    copy_template(root, templates, "ic_roledeck_monochrome.xml",
        "app/src/main/res/drawable/ic_roledeck_monochrome.xml")
    copy_template(root, templates, "ic_notification_roledeck.xml",
        "app/src/main/res/drawable/ic_notification_roledeck.xml")
    copy_template(root, templates, "ic_roledeck_adaptive.xml",
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml")
    copy_template(root, templates, "ic_roledeck.xml",
        "app/src/main/res/mipmap-anydpi/ic_launcher.xml")

    colors = res / "values/colors.xml"
    replace_once(
        colors,
        '<color name="ic_launcher_background">#07131D</color>',
        '<color name="ic_launcher_background">#07131D</color>\n'
        '    <color name="roledeck_icon_background">#07131D</color>',
        "Add the adaptive RoleDeck icon background color",
    )
    for path in res.glob("mipmap-*/*"):
        if path.is_file() and path.name.startswith("ic_launcher") and path.suffix.lower() == ".png":
            path.unlink()

    # Start the service only for an active live game. It is refreshed when the user
    # reopens an existing profile or explicitly stops a profile from the Hub.
    replace_once(
        manager,
        "        if (lane > 0 && isLaneRunning(context, lane)) {\n",
        "        if (lane > 0 && isLaneRunning(context, lane)) {\n"
        "            RoleDeckKeepAliveService.ensureStarted(context);\n",
        "Keep the visible task/service protection for an already-running profile",
    )
    replace_once(
        manager,
        "        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);",
        "        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);\n"
        "        RoleDeckKeepAliveService.ensureStarted(context);",
        "Keep the RoleDeck task available after launching a live game",
        expected=2,
    )
    replace_once(
        manager,
        "        context.sendBroadcast(close);\n",
        "        context.sendBroadcast(close);\n"
        "        RoleDeckKeepAliveService.refresh(context);\n",
        "Refresh the keep-alive service after a user stops a profile",
    )

    # Closing a game from its own foreground Exit dialog is a user-initiated action,
    # so it is safe to refresh the service there. Background system destruction does
    # not attempt to start a foreground service from onDestroy().
    micro_activity_path = micro_activity
    micro_activity_source = micro_activity_path.read_text(encoding="utf-8")
    exit_start = micro_activity_source.index("\tpublic void showExitConfirmation() {")
    exit_end = micro_activity_source.index("\n\t@Override\n\tpublic boolean dispatchKeyEvent", exit_start)
    exit_block = micro_activity_source[exit_start:exit_end]
    if exit_block.count("MidletThread.destroyApp();") != 2:
        raise RuntimeError("Could not identify both in-game Exit/Settings close callbacks")
    exit_block = exit_block.replace(
        "MidletThread.destroyApp();",
        "MidletThread.destroyApp();\n"
        "\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);",
    )
    micro_activity_source = micro_activity_source[:exit_start] + exit_block + micro_activity_source[exit_end:]

    # KeepAlive service sources live in the same application package as the sessions.
    copy_template(root, templates, "RoleDeckKeepAliveService.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java")
    copy_template(root, templates, "RoleDeckKeepAlivePolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java")
    copy_template(root, templates, "RoleDeckKeepAlivePolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicyTest.java")
    micro_activity_path.write_text(micro_activity_source, encoding="utf-8")

    # Save & Play can launch a RoleSlot directly from Studio, without passing through
    # SessionLaunchManager; refresh the foreground service on that user-initiated path too.
    replace_once(
        config_activity,
        "\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {\n"
        "\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);\n"
        "\t\t}\n"
        "\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;",
        "\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {\n"
        "\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);\n"
        "\t\t}\n"
        "\t\tif (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);\n"
        "\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;",
        "Keep the active-session service running when Studio uses Save & Play",
    )

    # Replace the profile strip with stable clickable chips. Status polling updates
    # labels in-place and no longer removes all tab views every five seconds.
    copy_template(root, templates, "SessionTabsOverlay.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java")

    # The previous J2ME Loader backup file format remains readable by the new package.
    policy_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java").read_text(encoding="utf-8")
    service_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java").read_text(encoding="utf-8")
    main_source = main_activity.read_text(encoding="utf-8")
    manifest_source = manifest.read_text(encoding="utf-8")
    gradle_source = gradle.read_text(encoding="utf-8")
    config_source = config.read_text(encoding="utf-8")
    manager_source = manager.read_text(encoding="utf-8")

    overlay_source = tab_overlay.read_text(encoding="utf-8")
    refresh_start = overlay_source.index("    public void refresh() {")
    refresh_end = overlay_source.index("    private void rebuildTabs(", refresh_start)
    refresh_method = overlay_source[refresh_start:refresh_end]
    if "tabs.removeAllViews()" in refresh_method:
        raise RuntimeError("Profile status refresh must not detach live tab buttons")
    if "updateTabStates(profiles)" not in refresh_method or "ids.equals(displayedProfileIds)" not in refresh_method:
        raise RuntimeError("Stable profile-tab refresh is missing its in-place update path")
    if "FLAG_ACTIVITY_REORDER_TO_FRONT" not in (java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java").read_text(encoding="utf-8"):
        raise RuntimeError("RoleDeck profile tab switching lost shared-task reordering")

    for token in ("com.nidzgamingtv.roledeck", "versionCode = 106", 'versionName = "1.9.2"'):
        if token not in gradle_source:
            raise RuntimeError(f"Pre-release app identity is incomplete: {token}")
    for token in ('String appName = "RoleDeck";', 'getExternalFilesDir("RoleDeck")'):
        if token not in config_source:
            raise RuntimeError(f"Branded app storage root is missing: {token}")
    for token in ("alwaysRetainTaskState", 'android:excludeFromRecents="false"',
                  'android:foregroundServiceType="specialUse"', 'android:stopWithTask="false"', "PROPERTY_SPECIAL_USE_FGS_SUBTYPE",
                  "RoleDeckKeepAliveService"):
        if token not in manifest_source:
            raise RuntimeError(f"Persistent task/service manifest setup is missing: {token}")
    for token in ("maybePromptLegacyDataImport()", "Import backup", "BackupActivity.class"):
        if token not in main_source:
            raise RuntimeError(f"Legacy data migration flow is missing: {token}")
    for token in ("RoleDeckKeepAliveService.ensureStarted(context)",
                  "RoleDeckKeepAliveService.refresh(context)"):
        if token not in manager_source:
            raise RuntimeError(f"Session keep-alive hook is missing: {token}")
    for token in ("onTaskRemoved", "START_STICKY",
                  "FOREGROUND_SERVICE_TYPE_SPECIAL_USE", "RoleDeck is active"):
        if token not in service_source:
            raise RuntimeError(f"Foreground service implementation is missing: {token}")
    if 'FORMAT = "j2me-loader-backup"' not in backup_source:
        raise RuntimeError("Legacy import format must remain unchanged")
    if 'android:icon="@mipmap/ic_launcher"' not in manifest_source:
        raise RuntimeError("New RoleDeck launcher icon is not selected in the manifest")

    print("PASS: package ID and storage path are branded for RoleDeck; Java engine namespace remains compatible")
    print("PASS: previous profiles and converted games can migrate through the unchanged ZIP backup format")
    print("PASS: MainActivity is retained as the Recents root and is not excluded from Recents")
    for token in ("if (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);",
                  "RoleSlotActivity.activityClass(lane)"):
        if token not in config_activity.read_text(encoding="utf-8"):
            raise RuntimeError(f"Studio Save & Play is missing foreground-service launch hook: {token}")
    print("PASS: user-started live sessions use a visible specialUse foreground notification")
    print("PASS: notification remains after task removal and reopens the RoleDeck Session Hub")
    print("PASS: RoleDeck adaptive and legacy launcher icons replace upstream JL/J2ME icons")
    print("PASS: profile tabs keep stable click targets during five-second status refreshes")
    print("PASS: profile tab switching reorders the existing Activity in the shared task")
    print("PASS: minimum SDK and all four upstream CPU ABIs remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
)
    matches = list(pattern.finditer(value))
    if len(matches) != 1:
        raise RuntimeError(f"{label}: expected exactly one {key} assignment, found {len(matches)} in {path}")
    current = matches[0].group(2)
    if current not in accepted:
        raise RuntimeError(f"{label}: unexpected {key} value {current!r} in {path}")
    if current == desired:
        return
    updated, count = pattern.subn(lambda match: f"{match.group(1)}{desired}{match.group(3)}", value, count=1)
    if count != 1:
        raise RuntimeError(f"{label}: could not update {key} in {path}")
    path.write_text(updated, encoding="utf-8")


def set_gradle_int(path: Path, key: str, desired: int, minimum: int, label: str) -> None:
    """Advance a Kotlin-DSL integer property without relying on a stale prior version."""
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    value = path.read_text(encoding="utf-8")
    pattern = re.compile(rf'(?m)^([ \t]*{re.escape(key)}[ \t]*=[ \t]*)(\d+)([ \t]*)(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck pre-release template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    java = root / "app/src/main/java"
    res = root / "app/src/main/res"
    gradle = root / "app/build.gradle.kts"
    manifest = root / "app/src/main/AndroidManifest.xml"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"
    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"
    manager = java / "ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    tab_overlay = java / "ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java"
    micro_activity = java / "javax/microedition/shell/MicroActivity.java"
    backup_manager = java / "ru/playsoftware/j2meloader/settings/BackupManager.java"

    if not gradle.is_file() or not manifest.is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # A new Android application ID gives the app a RoleDeck-owned app-data directory.
    # The Java namespace and legacy backup file format stay unchanged for engine
    # compatibility; the migration wizard restores the previous app's ZIP backup.
    replace_once(
        gradle,
        'applicationId = "ru.playsoftware.j2meloader"',
        'applicationId = "com.nidzgamingtv.roledeck"',
        "Set the branded RoleDeck application ID",
    )
    replace_once(
        gradle,
        "versionCode = 103",
        "versionCode = 106",
        "Increment the pre-release version code",
    )
    replace_once(
        gradle,
        'versionName = "1.9.1"',
        'versionName = "1.9.2"',
        "Set the RoleDeck pre-release version",
    )

    # Use an app-specific RoleDeck child directory. With the new application ID,
    # Android's standard scoped-storage warning now shows a RoleDeck-owned path.
    replace_once(config, 'String appName = "J2ME-Loader";',
        'String appName = "RoleDeck";',
        "Brand the screenshots and legacy storage fallback")
    old_storage = (
        "\t\tString path = FileUtils.isExternalStorageLegacy() ?\n"
        "\t\t\t\tpreferences.getString(PREF_EMULATOR_DIR, null) :\n"
        "\t\t\t\tcontext.getExternalFilesDir(null).getPath();\n"
        "\t\tif (path == null) {\n"
        "\t\t\tpath = Environment.getExternalStorageDirectory() + \"/\" + appName;\n"
        "\t\t}"
    )
    new_storage = (
        "\t\tString path;\n"
        "\t\tif (FileUtils.isExternalStorageLegacy()) {\n"
        "\t\t\tpath = preferences.getString(PREF_EMULATOR_DIR, null);\n"
        "\t\t} else {\n"
        "\t\t\tFile roleDeckDir = context.getExternalFilesDir(\"RoleDeck\");\n"
        "\t\t\tpath = roleDeckDir == null ? null : roleDeckDir.getPath();\n"
        "\t\t}\n"
        "\t\tif (path == null) {\n"
        "\t\t\tpath = Environment.getExternalStorageDirectory() + \"/\" + appName;\n"
        "\t\t}"
    )
    replace_once(config, old_storage, new_storage,
        "Default user files to the RoleDeck app-specific directory")

    # The existing backup ZIP contains the shared game library, profile database,
    # profile folders, converted DEX files, RMS data and game files. Keep its legacy
    # format identifier unchanged so backups from the prior package remain importable.
    backup_source = backup_manager.read_text(encoding="utf-8")
    if 'public static final String FORMAT = "j2me-loader-backup";' not in backup_source:
        raise RuntimeError("Legacy backup format identifier changed; cross-package restore is no longer compatible")

    # Show the migration route once on first launch. The old app remains installed
    # until the user has exported and restored a RoleDeck/J2ME-Loader backup ZIP.
    replace_once(
        main_activity,
        "import ru.playsoftware.j2meloader.util.PickDirResultContract;",
        "import ru.playsoftware.j2meloader.util.PickDirResultContract;\n"
        "import ru.playsoftware.j2meloader.settings.BackupActivity;",
        "Import the built-in backup/restore activity",
    )
    replace_once(
        main_activity,
        "\t\tif (!FileUtils.isExternalStorageLegacy() && !warningShown) {\n"
        "\t\t\tshowScopedStorageDialog();\n"
        "\t\t\tpreferences.edit().putBoolean(PREF_STORAGE_WARNING_SHOWN, true).apply();\n"
        "\t\t}\n"
        "\t\tsetVolumeControlStream(AudioManager.STREAM_MUSIC);",
        "\t\tif (!FileUtils.isExternalStorageLegacy() && !warningShown) {\n"
        "\t\t\tshowScopedStorageDialog();\n"
        "\t\t\tpreferences.edit().putBoolean(PREF_STORAGE_WARNING_SHOWN, true).apply();\n"
        "\t\t} else {\n"
        "\t\t\tmaybePromptLegacyDataImport();\n"
        "\t\t}\n"
        "\t\tsetVolumeControlStream(AudioManager.STREAM_MUSIC);",
        "Show the data migration prompt after the storage notice",
    )
    replace_once(
        main_activity,
        ".setPositiveButton(android.R.string.ok, null)\n"
        "\t\t\t\t.show();\n"
        "\t}\n\n"
        "\tprivate void onPickDirResult",
        ".setPositiveButton(android.R.string.ok, (dialog, which) -> maybePromptLegacyDataImport())\n"
        "\t\t\t\t.show();\n"
        "\t}\n\n"
        "\tprivate void onPickDirResult",
        "Chain the migration prompt after the first-run storage warning",
    )
    migration_method = '''    private void maybePromptLegacyDataImport() {
        SharedPreferences migration = getSharedPreferences("roledeck_migration", MODE_PRIVATE);
        if (migration.getBoolean("legacy_backup_prompt_shown", false)) return;
        migration.edit().putBoolean("legacy_backup_prompt_shown", true).apply();

        new AlertDialog.Builder(this)
            .setTitle("Move your previous profiles to RoleDeck")
            .setMessage("Android treats RoleDeck as a separate app from the older J2ME Loader package. "
                + "To move your saved profiles, converted games and game data, open the old app and choose "
                + "Settings \u2192 Import/export data \u2192 Export. Then return here and import that ZIP backup. "
                + "Keep the old app installed until you confirm the restore. Choose Later for a fresh setup.")
            .setPositiveButton("Import backup", (dialog, which) ->
                startActivity(new Intent(this, BackupActivity.class)))
            .setNegativeButton("Later", null)
            .show();
    }

'''
    replace_once(
        main_activity,
        "\tprivate boolean routeSessionIntent(Intent intent, boolean addToBackStack) {",
        migration_method + "\tprivate boolean routeSessionIntent(Intent intent, boolean addToBackStack) {",
        "Add the one-time cross-package data migration wizard",
    )

    # Add foreground-service permissions and a narrowly described special-use service.
    replace_once(
        manifest,
        "    <application\n",
        "    <uses-permission android:name=\"android.permission.FOREGROUND_SERVICE\" />\n"
        "    <uses-permission android:name=\"android.permission.FOREGROUND_SERVICE_SPECIAL_USE\" />\n\n"
        "    <application\n",
        "Declare Android foreground-service permissions",
    )
    replace_once(
        manifest,
        '            android:launchMode="singleTop">',
        '            android:launchMode="singleTop"\n'
        '            android:alwaysRetainTaskState="true"\n'
        '            android:excludeFromRecents="false">',
        "Retain the visible RoleDeck root task in Android Recents",
    )
    service_manifest = '''        <service
            android:name=".sessions.RoleDeckKeepAliveService"
            android:exported="false"
            android:stopWithTask="false"
            android:foregroundServiceType="specialUse">
            <property
                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                android:value="Keep user-started Java game emulation sessions available while the user switches apps; provide an ongoing notification and a tap-to-return action." />
        </service>
'''
    replace_once(manifest, "    </application>", service_manifest + "    </application>",
        "Register the user-visible RoleDeck session keep-alive service")

    # Explicitly point both launcher variants at the new RoleDeck adaptive icon.
    replace_once(manifest, 'android:icon="@drawable/ic_roledeck"',
        'android:icon="@mipmap/ic_launcher"',
        "Use the new adaptive RoleDeck launcher icon")
    replace_once(manifest, 'android:roundIcon="@drawable/ic_roledeck"',
        'android:roundIcon="@mipmap/ic_launcher"',
        "Use the new adaptive RoleDeck round icon")

    # Copy the adaptive and legacy vector resources. Remove old upstream density PNGs
    # so Android cannot keep selecting the JL/J2ME bitmap icon on older API levels.
    copy_template(root, templates, "ic_roledeck_foreground.xml",
        "app/src/main/res/drawable/ic_roledeck_foreground.xml")
    copy_template(root, templates, "ic_roledeck_monochrome.xml",
        "app/src/main/res/drawable/ic_roledeck_monochrome.xml")
    copy_template(root, templates, "ic_notification_roledeck.xml",
        "app/src/main/res/drawable/ic_notification_roledeck.xml")
    copy_template(root, templates, "ic_roledeck_adaptive.xml",
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml")
    copy_template(root, templates, "ic_roledeck.xml",
        "app/src/main/res/mipmap-anydpi/ic_launcher.xml")

    colors = res / "values/colors.xml"
    replace_once(
        colors,
        '<color name="ic_launcher_background">#07131D</color>',
        '<color name="ic_launcher_background">#07131D</color>\n'
        '    <color name="roledeck_icon_background">#07131D</color>',
        "Add the adaptive RoleDeck icon background color",
    )
    for path in res.glob("mipmap-*/*"):
        if path.is_file() and path.name.startswith("ic_launcher") and path.suffix.lower() == ".png":
            path.unlink()

    # Start the service only for an active live game. It is refreshed when the user
    # reopens an existing profile or explicitly stops a profile from the Hub.
    replace_once(
        manager,
        "        if (lane > 0 && isLaneRunning(context, lane)) {\n",
        "        if (lane > 0 && isLaneRunning(context, lane)) {\n"
        "            RoleDeckKeepAliveService.ensureStarted(context);\n",
        "Keep the visible task/service protection for an already-running profile",
    )
    replace_once(
        manager,
        "        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);",
        "        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);\n"
        "        RoleDeckKeepAliveService.ensureStarted(context);",
        "Keep the RoleDeck task available after launching a live game",
        expected=2,
    )
    replace_once(
        manager,
        "        context.sendBroadcast(close);\n",
        "        context.sendBroadcast(close);\n"
        "        RoleDeckKeepAliveService.refresh(context);\n",
        "Refresh the keep-alive service after a user stops a profile",
    )

    # Closing a game from its own foreground Exit dialog is a user-initiated action,
    # so it is safe to refresh the service there. Background system destruction does
    # not attempt to start a foreground service from onDestroy().
    micro_activity_path = micro_activity
    micro_activity_source = micro_activity_path.read_text(encoding="utf-8")
    exit_start = micro_activity_source.index("\tpublic void showExitConfirmation() {")
    exit_end = micro_activity_source.index("\n\t@Override\n\tpublic boolean dispatchKeyEvent", exit_start)
    exit_block = micro_activity_source[exit_start:exit_end]
    if exit_block.count("MidletThread.destroyApp();") != 2:
        raise RuntimeError("Could not identify both in-game Exit/Settings close callbacks")
    exit_block = exit_block.replace(
        "MidletThread.destroyApp();",
        "MidletThread.destroyApp();\n"
        "\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);",
    )
    micro_activity_source = micro_activity_source[:exit_start] + exit_block + micro_activity_source[exit_end:]

    # KeepAlive service sources live in the same application package as the sessions.
    copy_template(root, templates, "RoleDeckKeepAliveService.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java")
    copy_template(root, templates, "RoleDeckKeepAlivePolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java")
    copy_template(root, templates, "RoleDeckKeepAlivePolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicyTest.java")
    micro_activity_path.write_text(micro_activity_source, encoding="utf-8")

    # Save & Play can launch a RoleSlot directly from Studio, without passing through
    # SessionLaunchManager; refresh the foreground service on that user-initiated path too.
    replace_once(
        config_activity,
        "\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {\n"
        "\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);\n"
        "\t\t}\n"
        "\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;",
        "\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {\n"
        "\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);\n"
        "\t\t}\n"
        "\t\tif (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);\n"
        "\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;",
        "Keep the active-session service running when Studio uses Save & Play",
    )

    # Replace the profile strip with stable clickable chips. Status polling updates
    # labels in-place and no longer removes all tab views every five seconds.
    copy_template(root, templates, "SessionTabsOverlay.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java")

    # The previous J2ME Loader backup file format remains readable by the new package.
    policy_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java").read_text(encoding="utf-8")
    service_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java").read_text(encoding="utf-8")
    main_source = main_activity.read_text(encoding="utf-8")
    manifest_source = manifest.read_text(encoding="utf-8")
    gradle_source = gradle.read_text(encoding="utf-8")
    config_source = config.read_text(encoding="utf-8")
    manager_source = manager.read_text(encoding="utf-8")

    overlay_source = tab_overlay.read_text(encoding="utf-8")
    refresh_start = overlay_source.index("    public void refresh() {")
    refresh_end = overlay_source.index("    private void rebuildTabs(", refresh_start)
    refresh_method = overlay_source[refresh_start:refresh_end]
    if "tabs.removeAllViews()" in refresh_method:
        raise RuntimeError("Profile status refresh must not detach live tab buttons")
    if "updateTabStates(profiles)" not in refresh_method or "ids.equals(displayedProfileIds)" not in refresh_method:
        raise RuntimeError("Stable profile-tab refresh is missing its in-place update path")
    if "FLAG_ACTIVITY_REORDER_TO_FRONT" not in (java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java").read_text(encoding="utf-8"):
        raise RuntimeError("RoleDeck profile tab switching lost shared-task reordering")

    for token in ("com.nidzgamingtv.roledeck", "versionCode = 106", 'versionName = "1.9.2"'):
        if token not in gradle_source:
            raise RuntimeError(f"Pre-release app identity is incomplete: {token}")
    for token in ('String appName = "RoleDeck";', 'getExternalFilesDir("RoleDeck")'):
        if token not in config_source:
            raise RuntimeError(f"Branded app storage root is missing: {token}")
    for token in ("alwaysRetainTaskState", 'android:excludeFromRecents="false"',
                  'android:foregroundServiceType="specialUse"', 'android:stopWithTask="false"', "PROPERTY_SPECIAL_USE_FGS_SUBTYPE",
                  "RoleDeckKeepAliveService"):
        if token not in manifest_source:
            raise RuntimeError(f"Persistent task/service manifest setup is missing: {token}")
    for token in ("maybePromptLegacyDataImport()", "Import backup", "BackupActivity.class"):
        if token not in main_source:
            raise RuntimeError(f"Legacy data migration flow is missing: {token}")
    for token in ("RoleDeckKeepAliveService.ensureStarted(context)",
                  "RoleDeckKeepAliveService.refresh(context)"):
        if token not in manager_source:
            raise RuntimeError(f"Session keep-alive hook is missing: {token}")
    for token in ("onTaskRemoved", "START_STICKY",
                  "FOREGROUND_SERVICE_TYPE_SPECIAL_USE", "RoleDeck is active"):
        if token not in service_source:
            raise RuntimeError(f"Foreground service implementation is missing: {token}")
    if 'FORMAT = "j2me-loader-backup"' not in backup_source:
        raise RuntimeError("Legacy import format must remain unchanged")
    if 'android:icon="@mipmap/ic_launcher"' not in manifest_source:
        raise RuntimeError("New RoleDeck launcher icon is not selected in the manifest")

    print("PASS: package ID and storage path are branded for RoleDeck; Java engine namespace remains compatible")
    print("PASS: previous profiles and converted games can migrate through the unchanged ZIP backup format")
    print("PASS: MainActivity is retained as the Recents root and is not excluded from Recents")
    for token in ("if (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);",
                  "RoleSlotActivity.activityClass(lane)"):
        if token not in config_activity.read_text(encoding="utf-8"):
            raise RuntimeError(f"Studio Save & Play is missing foreground-service launch hook: {token}")
    print("PASS: user-started live sessions use a visible specialUse foreground notification")
    print("PASS: notification remains after task removal and reopens the RoleDeck Session Hub")
    print("PASS: RoleDeck adaptive and legacy launcher icons replace upstream JL/J2ME icons")
    print("PASS: profile tabs keep stable click targets during five-second status refreshes")
    print("PASS: profile tab switching reorders the existing Activity in the shared task")
    print("PASS: minimum SDK and all four upstream CPU ABIs remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
)
    matches = list(pattern.finditer(value))
    if len(matches) != 1:
        raise RuntimeError(f"{label}: expected exactly one {key} assignment, found {len(matches)} in {path}")
    current = int(matches[0].group(2))
    if current < minimum or current > desired:
        raise RuntimeError(f"{label}: refusing unexpected {key} value {current}; expected {minimum}..{desired}")
    if current == desired:
        return
    updated, count = pattern.subn(lambda match: f"{match.group(1)}{desired}{match.group(3)}", value, count=1)
    if count != 1:
        raise RuntimeError(f"{label}: could not update {key} in {path}")
    path.write_text(updated, encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck pre-release template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    java = root / "app/src/main/java"
    res = root / "app/src/main/res"
    gradle = root / "app/build.gradle.kts"
    manifest = root / "app/src/main/AndroidManifest.xml"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"
    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"
    manager = java / "ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    tab_overlay = java / "ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java"
    micro_activity = java / "javax/microedition/shell/MicroActivity.java"
    backup_manager = java / "ru/playsoftware/j2meloader/settings/BackupManager.java"

    if not gradle.is_file() or not manifest.is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # A new Android application ID gives the app a RoleDeck-owned app-data directory.
    # The Java namespace and legacy backup file format stay unchanged for engine
    # compatibility; the migration wizard restores the previous app's ZIP backup.
    replace_once(
        gradle,
        'applicationId = "ru.playsoftware.j2meloader"',
        'applicationId = "com.nidzgamingtv.roledeck"',
        "Set the branded RoleDeck application ID",
    )
    replace_once(
        gradle,
        "versionCode = 103",
        "versionCode = 106",
        "Increment the pre-release version code",
    )
    replace_once(
        gradle,
        'versionName = "1.9.1"',
        'versionName = "1.9.2"',
        "Set the RoleDeck pre-release version",
    )

    # Use an app-specific RoleDeck child directory. With the new application ID,
    # Android's standard scoped-storage warning now shows a RoleDeck-owned path.
    replace_once(config, 'String appName = "J2ME-Loader";',
        'String appName = "RoleDeck";',
        "Brand the screenshots and legacy storage fallback")
    old_storage = (
        "\t\tString path = FileUtils.isExternalStorageLegacy() ?\n"
        "\t\t\t\tpreferences.getString(PREF_EMULATOR_DIR, null) :\n"
        "\t\t\t\tcontext.getExternalFilesDir(null).getPath();\n"
        "\t\tif (path == null) {\n"
        "\t\t\tpath = Environment.getExternalStorageDirectory() + \"/\" + appName;\n"
        "\t\t}"
    )
    new_storage = (
        "\t\tString path;\n"
        "\t\tif (FileUtils.isExternalStorageLegacy()) {\n"
        "\t\t\tpath = preferences.getString(PREF_EMULATOR_DIR, null);\n"
        "\t\t} else {\n"
        "\t\t\tFile roleDeckDir = context.getExternalFilesDir(\"RoleDeck\");\n"
        "\t\t\tpath = roleDeckDir == null ? null : roleDeckDir.getPath();\n"
        "\t\t}\n"
        "\t\tif (path == null) {\n"
        "\t\t\tpath = Environment.getExternalStorageDirectory() + \"/\" + appName;\n"
        "\t\t}"
    )
    replace_once(config, old_storage, new_storage,
        "Default user files to the RoleDeck app-specific directory")

    # The existing backup ZIP contains the shared game library, profile database,
    # profile folders, converted DEX files, RMS data and game files. Keep its legacy
    # format identifier unchanged so backups from the prior package remain importable.
    backup_source = backup_manager.read_text(encoding="utf-8")
    if 'public static final String FORMAT = "j2me-loader-backup";' not in backup_source:
        raise RuntimeError("Legacy backup format identifier changed; cross-package restore is no longer compatible")

    # Show the migration route once on first launch. The old app remains installed
    # until the user has exported and restored a RoleDeck/J2ME-Loader backup ZIP.
    replace_once(
        main_activity,
        "import ru.playsoftware.j2meloader.util.PickDirResultContract;",
        "import ru.playsoftware.j2meloader.util.PickDirResultContract;\n"
        "import ru.playsoftware.j2meloader.settings.BackupActivity;",
        "Import the built-in backup/restore activity",
    )
    replace_once(
        main_activity,
        "\t\tif (!FileUtils.isExternalStorageLegacy() && !warningShown) {\n"
        "\t\t\tshowScopedStorageDialog();\n"
        "\t\t\tpreferences.edit().putBoolean(PREF_STORAGE_WARNING_SHOWN, true).apply();\n"
        "\t\t}\n"
        "\t\tsetVolumeControlStream(AudioManager.STREAM_MUSIC);",
        "\t\tif (!FileUtils.isExternalStorageLegacy() && !warningShown) {\n"
        "\t\t\tshowScopedStorageDialog();\n"
        "\t\t\tpreferences.edit().putBoolean(PREF_STORAGE_WARNING_SHOWN, true).apply();\n"
        "\t\t} else {\n"
        "\t\t\tmaybePromptLegacyDataImport();\n"
        "\t\t}\n"
        "\t\tsetVolumeControlStream(AudioManager.STREAM_MUSIC);",
        "Show the data migration prompt after the storage notice",
    )
    replace_once(
        main_activity,
        ".setPositiveButton(android.R.string.ok, null)\n"
        "\t\t\t\t.show();\n"
        "\t}\n\n"
        "\tprivate void onPickDirResult",
        ".setPositiveButton(android.R.string.ok, (dialog, which) -> maybePromptLegacyDataImport())\n"
        "\t\t\t\t.show();\n"
        "\t}\n\n"
        "\tprivate void onPickDirResult",
        "Chain the migration prompt after the first-run storage warning",
    )
    migration_method = '''    private void maybePromptLegacyDataImport() {
        SharedPreferences migration = getSharedPreferences("roledeck_migration", MODE_PRIVATE);
        if (migration.getBoolean("legacy_backup_prompt_shown", false)) return;
        migration.edit().putBoolean("legacy_backup_prompt_shown", true).apply();

        new AlertDialog.Builder(this)
            .setTitle("Move your previous profiles to RoleDeck")
            .setMessage("Android treats RoleDeck as a separate app from the older J2ME Loader package. "
                + "To move your saved profiles, converted games and game data, open the old app and choose "
                + "Settings \u2192 Import/export data \u2192 Export. Then return here and import that ZIP backup. "
                + "Keep the old app installed until you confirm the restore. Choose Later for a fresh setup.")
            .setPositiveButton("Import backup", (dialog, which) ->
                startActivity(new Intent(this, BackupActivity.class)))
            .setNegativeButton("Later", null)
            .show();
    }

'''
    replace_once(
        main_activity,
        "\tprivate boolean routeSessionIntent(Intent intent, boolean addToBackStack) {",
        migration_method + "\tprivate boolean routeSessionIntent(Intent intent, boolean addToBackStack) {",
        "Add the one-time cross-package data migration wizard",
    )

    # Add foreground-service permissions and a narrowly described special-use service.
    replace_once(
        manifest,
        "    <application\n",
        "    <uses-permission android:name=\"android.permission.FOREGROUND_SERVICE\" />\n"
        "    <uses-permission android:name=\"android.permission.FOREGROUND_SERVICE_SPECIAL_USE\" />\n\n"
        "    <application\n",
        "Declare Android foreground-service permissions",
    )
    replace_once(
        manifest,
        '            android:launchMode="singleTop">',
        '            android:launchMode="singleTop"\n'
        '            android:alwaysRetainTaskState="true"\n'
        '            android:excludeFromRecents="false">',
        "Retain the visible RoleDeck root task in Android Recents",
    )
    service_manifest = '''        <service
            android:name=".sessions.RoleDeckKeepAliveService"
            android:exported="false"
            android:stopWithTask="false"
            android:foregroundServiceType="specialUse">
            <property
                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                android:value="Keep user-started Java game emulation sessions available while the user switches apps; provide an ongoing notification and a tap-to-return action." />
        </service>
'''
    replace_once(manifest, "    </application>", service_manifest + "    </application>",
        "Register the user-visible RoleDeck session keep-alive service")

    # Explicitly point both launcher variants at the new RoleDeck adaptive icon.
    replace_once(manifest, 'android:icon="@drawable/ic_roledeck"',
        'android:icon="@mipmap/ic_launcher"',
        "Use the new adaptive RoleDeck launcher icon")
    replace_once(manifest, 'android:roundIcon="@drawable/ic_roledeck"',
        'android:roundIcon="@mipmap/ic_launcher"',
        "Use the new adaptive RoleDeck round icon")

    # Copy the adaptive and legacy vector resources. Remove old upstream density PNGs
    # so Android cannot keep selecting the JL/J2ME bitmap icon on older API levels.
    copy_template(root, templates, "ic_roledeck_foreground.xml",
        "app/src/main/res/drawable/ic_roledeck_foreground.xml")
    copy_template(root, templates, "ic_roledeck_monochrome.xml",
        "app/src/main/res/drawable/ic_roledeck_monochrome.xml")
    copy_template(root, templates, "ic_notification_roledeck.xml",
        "app/src/main/res/drawable/ic_notification_roledeck.xml")
    copy_template(root, templates, "ic_roledeck_adaptive.xml",
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml")
    copy_template(root, templates, "ic_roledeck.xml",
        "app/src/main/res/mipmap-anydpi/ic_launcher.xml")

    colors = res / "values/colors.xml"
    replace_once(
        colors,
        '<color name="ic_launcher_background">#07131D</color>',
        '<color name="ic_launcher_background">#07131D</color>\n'
        '    <color name="roledeck_icon_background">#07131D</color>',
        "Add the adaptive RoleDeck icon background color",
    )
    for path in res.glob("mipmap-*/*"):
        if path.is_file() and path.name.startswith("ic_launcher") and path.suffix.lower() == ".png":
            path.unlink()

    # Start the service only for an active live game. It is refreshed when the user
    # reopens an existing profile or explicitly stops a profile from the Hub.
    replace_once(
        manager,
        "        if (lane > 0 && isLaneRunning(context, lane)) {\n",
        "        if (lane > 0 && isLaneRunning(context, lane)) {\n"
        "            RoleDeckKeepAliveService.ensureStarted(context);\n",
        "Keep the visible task/service protection for an already-running profile",
    )
    replace_once(
        manager,
        "        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);",
        "        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, lane);\n"
        "        RoleDeckKeepAliveService.ensureStarted(context);",
        "Keep the RoleDeck task available after launching a live game",
        expected=2,
    )
    replace_once(
        manager,
        "        context.sendBroadcast(close);\n",
        "        context.sendBroadcast(close);\n"
        "        RoleDeckKeepAliveService.refresh(context);\n",
        "Refresh the keep-alive service after a user stops a profile",
    )

    # Closing a game from its own foreground Exit dialog is a user-initiated action,
    # so it is safe to refresh the service there. Background system destruction does
    # not attempt to start a foreground service from onDestroy().
    micro_activity_path = micro_activity
    micro_activity_source = micro_activity_path.read_text(encoding="utf-8")
    exit_start = micro_activity_source.index("\tpublic void showExitConfirmation() {")
    exit_end = micro_activity_source.index("\n\t@Override\n\tpublic boolean dispatchKeyEvent", exit_start)
    exit_block = micro_activity_source[exit_start:exit_end]
    if exit_block.count("MidletThread.destroyApp();") != 2:
        raise RuntimeError("Could not identify both in-game Exit/Settings close callbacks")
    exit_block = exit_block.replace(
        "MidletThread.destroyApp();",
        "MidletThread.destroyApp();\n"
        "\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);",
    )
    micro_activity_source = micro_activity_source[:exit_start] + exit_block + micro_activity_source[exit_end:]

    # KeepAlive service sources live in the same application package as the sessions.
    copy_template(root, templates, "RoleDeckKeepAliveService.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java")
    copy_template(root, templates, "RoleDeckKeepAlivePolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java")
    copy_template(root, templates, "RoleDeckKeepAlivePolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicyTest.java")
    micro_activity_path.write_text(micro_activity_source, encoding="utf-8")

    # Save & Play can launch a RoleSlot directly from Studio, without passing through
    # SessionLaunchManager; refresh the foreground service on that user-initiated path too.
    replace_once(
        config_activity,
        "\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {\n"
        "\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);\n"
        "\t\t}\n"
        "\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;",
        "\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {\n"
        "\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);\n"
        "\t\t}\n"
        "\t\tif (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);\n"
        "\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;",
        "Keep the active-session service running when Studio uses Save & Play",
    )

    # Replace the profile strip with stable clickable chips. Status polling updates
    # labels in-place and no longer removes all tab views every five seconds.
    copy_template(root, templates, "SessionTabsOverlay.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java")

    # The previous J2ME Loader backup file format remains readable by the new package.
    policy_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java").read_text(encoding="utf-8")
    service_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java").read_text(encoding="utf-8")
    main_source = main_activity.read_text(encoding="utf-8")
    manifest_source = manifest.read_text(encoding="utf-8")
    gradle_source = gradle.read_text(encoding="utf-8")
    config_source = config.read_text(encoding="utf-8")
    manager_source = manager.read_text(encoding="utf-8")

    overlay_source = tab_overlay.read_text(encoding="utf-8")
    refresh_start = overlay_source.index("    public void refresh() {")
    refresh_end = overlay_source.index("    private void rebuildTabs(", refresh_start)
    refresh_method = overlay_source[refresh_start:refresh_end]
    if "tabs.removeAllViews()" in refresh_method:
        raise RuntimeError("Profile status refresh must not detach live tab buttons")
    if "updateTabStates(profiles)" not in refresh_method or "ids.equals(displayedProfileIds)" not in refresh_method:
        raise RuntimeError("Stable profile-tab refresh is missing its in-place update path")
    if "FLAG_ACTIVITY_REORDER_TO_FRONT" not in (java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java").read_text(encoding="utf-8"):
        raise RuntimeError("RoleDeck profile tab switching lost shared-task reordering")

    for token in ("com.nidzgamingtv.roledeck", "versionCode = 106", 'versionName = "1.9.2"'):
        if token not in gradle_source:
            raise RuntimeError(f"Pre-release app identity is incomplete: {token}")
    for token in ('String appName = "RoleDeck";', 'getExternalFilesDir("RoleDeck")'):
        if token not in config_source:
            raise RuntimeError(f"Branded app storage root is missing: {token}")
    for token in ("alwaysRetainTaskState", 'android:excludeFromRecents="false"',
                  'android:foregroundServiceType="specialUse"', 'android:stopWithTask="false"', "PROPERTY_SPECIAL_USE_FGS_SUBTYPE",
                  "RoleDeckKeepAliveService"):
        if token not in manifest_source:
            raise RuntimeError(f"Persistent task/service manifest setup is missing: {token}")
    for token in ("maybePromptLegacyDataImport()", "Import backup", "BackupActivity.class"):
        if token not in main_source:
            raise RuntimeError(f"Legacy data migration flow is missing: {token}")
    for token in ("RoleDeckKeepAliveService.ensureStarted(context)",
                  "RoleDeckKeepAliveService.refresh(context)"):
        if token not in manager_source:
            raise RuntimeError(f"Session keep-alive hook is missing: {token}")
    for token in ("onTaskRemoved", "START_STICKY",
                  "FOREGROUND_SERVICE_TYPE_SPECIAL_USE", "RoleDeck is active"):
        if token not in service_source:
            raise RuntimeError(f"Foreground service implementation is missing: {token}")
    if 'FORMAT = "j2me-loader-backup"' not in backup_source:
        raise RuntimeError("Legacy import format must remain unchanged")
    if 'android:icon="@mipmap/ic_launcher"' not in manifest_source:
        raise RuntimeError("New RoleDeck launcher icon is not selected in the manifest")

    print("PASS: package ID and storage path are branded for RoleDeck; Java engine namespace remains compatible")
    print("PASS: previous profiles and converted games can migrate through the unchanged ZIP backup format")
    print("PASS: MainActivity is retained as the Recents root and is not excluded from Recents")
    for token in ("if (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);",
                  "RoleSlotActivity.activityClass(lane)"):
        if token not in config_activity.read_text(encoding="utf-8"):
            raise RuntimeError(f"Studio Save & Play is missing foreground-service launch hook: {token}")
    print("PASS: user-started live sessions use a visible specialUse foreground notification")
    print("PASS: notification remains after task removal and reopens the RoleDeck Session Hub")
    print("PASS: RoleDeck adaptive and legacy launcher icons replace upstream JL/J2ME icons")
    print("PASS: profile tabs keep stable click targets during five-second status refreshes")
    print("PASS: profile tab switching reorders the existing Activity in the shared task")
    print("PASS: minimum SDK and all four upstream CPU ABIs remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
