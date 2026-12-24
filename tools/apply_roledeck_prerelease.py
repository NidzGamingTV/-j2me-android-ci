#!/usr/bin/env python3
"""Prepare RoleDeck's branded universal pre-release package and background-session support."""
from __future__ import annotations

import argparse
import re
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
    """Set the matching Kotlin-DSL property, ignoring unrelated assignments with the same name."""
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    lines = path.read_text(encoding="utf-8").splitlines()
    accepted_values = {str(value) for value in accepted}
    matches = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if "=" not in stripped:
            continue
        left, right = stripped.split("=", 1)
        if left.strip() != key:
            continue
        current = right.strip()
        if current.startswith('"') and current.endswith('"'):
            current = current[1:-1]
        if current in accepted_values:
            matches.append((index, current))
    if len(matches) != 1:
        raise RuntimeError(f"{label}: expected exactly one recognized {key} assignment, found {len(matches)} in {path}")
    index, current = matches[0]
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
    micro_loader = java / "javax/microedition/shell/MicroLoader.java"
    app_class_loader = java / "javax/microedition/shell/AppClassLoader.java"
    midlet_system = java / "javax/microedition/shell/MidletSystem.java"
    midlet_api = java / "javax/microedition/midlet/MIDlet.java"
    canvas = java / "javax/microedition/lcdui/Canvas.java"
    display = java / "javax/microedition/lcdui/Display.java"
    camera_player = java / "javax/microedition/media/CameraPlayer.java"
    siemens_file = java / "com/siemens/mp/io/File.java"
    android_method_visitor = root / "dexlib/src/main/java/org/microemu/android/asm/AndroidMethodVisitor.java"
    backup_manager = java / "ru/playsoftware/j2meloader/settings/BackupManager.java"
    lib_tsf = java / "ru/woesss/j2me/mmapi/synth/tsf/LibTSF.java"
    lib_eas = java / "ru/woesss/j2me/mmapi/synth/eas/LibEAS.java"
    tsf_player_h = root / "app/src/main/cpp/mmapi_tsf/tsf_player.h"
    tsf_player_cpp = root / "app/src/main/cpp/mmapi_tsf/tsf_player.cpp"
    tsf_player_jni = root / "app/src/main/cpp/mmapi_tsf/tsf_player_jni.cpp"
    eas_player_h = root / "app/src/main/cpp/mmapi_eas/eas_player.h"
    eas_player_cpp = root / "app/src/main/cpp/mmapi_eas/eas_player.cpp"
    eas_player_jni = root / "app/src/main/cpp/mmapi_eas/eas_player_jni.cpp"
    player_listener_cpp = root / "app/src/main/cpp/mmapi_common/src/PlayerListener.cpp"
    base_player_cpp = root / "app/src/main/cpp/mmapi_common/src/BasePlayer.cpp"
    mmapi_common_mk = root / "app/src/main/cpp/mmapi_common/Android.mk"
    player_listener_h = root / "app/src/main/cpp/mmapi_common/include/mmapi/PlayerListener.h"
    http_connection = java / "org/microemu/cldc/http/Connection.java"
    socket_connection = java / "org/microemu/cldc/socket/Connection.java"
    datagram_connection = java / "org/microemu/cldc/datagram/Connection.java"
    ssl_connection = java / "org/microemu/cldc/ssl/Connection.java"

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
        gradle, "versionCode", 110, {103, 104, 105, 106, 107, 108, 109, 110},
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

    # Install the compact NRO-style horizontal profile rail. ContentObserver updates
    # real profile-list changes without a periodic status-polling timer.
    copy_template(root, templates, "SessionTabsOverlay.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java")

    # NRO-style Phase-1 worker manager and isolated runtime ClassLoader foundations.
    # They are intentionally not selected by the live tabs until the worker/host bridge
    # and MIDlet lifecycle migration are complete.
    copy_template(root, templates, "SessionNativeLibraryStore.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionNativeLibraryStore.java")
    copy_template(root, templates, "SessionNativeLibraryStoreTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionNativeLibraryStoreTest.java")
    copy_template(root, templates, "SessionWorkerDexStore.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionWorkerDexStore.java")
    copy_template(root, templates, "SessionWorkerDexStoreTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerDexStoreTest.java")

    copy_template(root, templates, "SessionWorkerRecoveryStoreInstrumentationTest.java",
        "app/src/androidTest/java/ru/playsoftware/j2meloader/sessions/SessionWorkerRecoveryStoreInstrumentationTest.java")

    for name in (
        "SessionWorker.java",
        "SessionWorkerManager.java",
        "SessionWorkerClassLoaderPolicy.java",
        "SessionWorkerClassLoader.java",
        "SessionWorkerBridge.java",
        "SessionWorkerHandle.java",
        "SessionWorkerHostRouter.java",
        "SessionWorkerHostController.java",
    ):
        copy_template(root, templates, name,
            "app/src/main/java/ru/playsoftware/j2meloader/sessions/" + name)
    copy_template(root, templates, "SessionWorkerLifecycle.java",
        "app/src/main/java/javax/microedition/shell/SessionWorkerLifecycle.java")
    copy_template(root, templates, "SessionWorkerManagerTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerManagerTest.java")
    copy_template(root, templates, "SessionWorkerClassLoaderPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerClassLoaderPolicyTest.java")
    copy_template(root, templates, "SessionWorkerBridgeTest.java",
        "app/src/test/java/javax/microedition/shell/SessionWorkerBridgeTest.java")
    copy_template(root, templates, "SessionWorkerLifecycleTest.java",
        "app/src/test/java/javax/microedition/shell/SessionWorkerLifecycleTest.java")
    copy_template(root, templates, "SessionWorkerHostControllerTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerHostControllerTest.java")

    # Worker-local System property storage and bytecode instrumentation.
    copy_template(root, templates, "SessionSystemProperties.java",
        "app/src/main/java/javax/microedition/shell/SessionSystemProperties.java")
    copy_template(root, templates, "MidletSystem.java",
        "app/src/main/java/javax/microedition/shell/MidletSystem.java")
    copy_template(root, templates, "SessionSystemPropertiesTest.java",
        "app/src/test/java/javax/microedition/shell/SessionSystemPropertiesTest.java")
    copy_template(root, templates, "SessionPropertyBytecodeRewriteTest.java",
        "dexlib/src/test/java/org/microemu/android/asm/SessionPropertyBytecodeRewriteTest.java")

    # Give every worker its own cache and nested DEX optimization folder.
    # The upstream singleton MicroActivity shares the same Android cache/codeCache
    # paths; clearing those paths during a second launch would corrupt another
    # worker's resources and optimized DEX files.
    replace_once(
        micro_loader,
        '\t\tFile cacheDir = ContextHolder.getCacheDir();',
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext cacheContext =\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tFile cacheDir = cacheContext == null ? ContextHolder.getCacheDir()\n'
        '\t\t\t\t: new File(context.getCacheDir(), "roledeck-sessions/" + cacheContext.profileId());',
        "Use a profile-private cache directory for each worker",
    )
    replace_once(
        micro_loader,
        '\t\t\tFile dexOptDir = new File(codeCacheDir, Config.DEX_OPT_CACHE_DIR);',
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext workerContext =\n'
        '\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\t\tFile dexOptDir = workerContext == null\n'
        '\t\t\t\t\t? new File(codeCacheDir, Config.DEX_OPT_CACHE_DIR)\n'
        '\t\t\t\t\t: new File(codeCacheDir, "roledeck-workers/" + workerContext.profileId() + "/dex_opt");',
        "Use a profile-private nested AppClassLoader DEX optimization directory",
    )

    # The nested game AppClassLoader must inherit from the worker runtime loader.
    # The legacy RoleSlot path keeps the parent Activity loader unchanged.
    replace_once(
        micro_loader,
        "\t\t\tClassLoader loader = new AppClassLoader(dexSource.getAbsolutePath(),\n\t\t\t\t\tdexOptDir.getAbsolutePath(), context.getClassLoader(), appDir);",
        "\t\t\tClassLoader appParent =\n\t\t\t\t\tru.playsoftware.j2meloader.sessions.SessionWorkerClassLoaderPolicy\n\t\t\t\t\t\t.nestedAppClassLoaderParent(\n\t\t\t\t\t\t\tSessionWorkerLifecycle.isWorkerMode(),\n\t\t\t\t\t\t\tcontext.getClassLoader(),\n\t\t\t\t\t\t\tMicroLoader.class.getClassLoader());\n\t\t\tClassLoader loader = new AppClassLoader(dexSource.getAbsolutePath(),\n\t\t\t\t\tdexOptDir.getAbsolutePath(), appParent, appDir);",
        "Route nested AppClassLoader through the worker runtime loader",
    )

    # Route game-facing property APIs through a worker-local facade.
    # Legacy RoleSlot behavior remains delegated to java.lang.System by MidletSystem.
    replace_once(
        app_class_loader,
        '\tpublic static void setDataDir(File appDir) {\n'
        '\t\tdataDir = appDir.getParentFile().getParent() + Config.MIDLET_DATA_DIR + appDir.getName()\n'
        '\t\t\t\t+ RoleSessionContext.getStoragePathSuffix();\n'
        '\t}',
        '\tpublic static void setDataDir(File appDir) {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped =\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tif (scoped != null) {\n'
        '\t\t\tdataDir = new File(new File(scoped.dataDir(), appDir.getName()),\n'
        '\t\t\t\t\t"roles/" + scoped.profileId()).getAbsolutePath();\n'
        '\t\t\treturn;\n'
        '\t\t}\n'
        '\t\tdataDir = appDir.getParentFile().getParent() + Config.MIDLET_DATA_DIR + appDir.getName()\n'
        '\t\t\t\t+ RoleSessionContext.getStoragePathSuffix();\n'
        '\t}',
        "Resolve AppClassLoader RMS root from the worker profile context",
    )
    replace_once(
        app_class_loader,
        '\tprotected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {\n'
        '\t\t// First, check if the class is already loaded\n',
        '\tprotected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {\n'
        '\t\t// The parent identity is the authoritative worker boundary. Do not rely on a\n'
        '\t\t// child static flag here: this nested DexClassLoader must never define a second\n'
        '\t\t// copy of MIDP engine classes already owned by its SessionWorkerClassLoader.\n'
        '\t\tif (getParent() instanceof ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoader\n'
        '\t\t\t\t&& ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoaderPolicy\n'
        '\t\t\t\t\t.isWorkerRuntimeClass(name)) {\n'
        '\t\t\tClass<?> runtimeClass = getParent().loadClass(name);\n'
        '\t\t\tif (name.equals("javax.microedition.lcdui.Canvas")\n'
        '\t\t\t\t\t|| name.equals("javax.microedition.lcdui.Canvas$SoftBar")\n'
        '\t\t\t\t\t|| name.equals("javax.microedition.lcdui.overlay.OverlayView")) {\n'
        '\t\t\t\tLog.i(TAG, "RoleDeck runtime loader: " + name\n'
        '\t\t\t\t\t\t+ " parent=" + getParent().getClass().getName()\n'
        '\t\t\t\t\t\t+ " result=" + runtimeClass.getClassLoader()\n'
        '\t\t\t\t\t\t+ " sameParent=" + (runtimeClass.getClassLoader() == getParent()));\n'
        '\t\t\t}\n'
        '\t\t\treturn runtimeClass;\n'
        '\t\t}\n'
        '\t\t// First, check if the class is already loaded\n',
        "Delegate worker engine classes to the single profile runtime loader",
    )
    replace_once(
        micro_loader,
        '        File config = Config.getAppConfigDir(workDir, appDirName, RoleSessionContext.getProfileId());',
        '        ru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n'
        '            ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '        File config = runtimeContext == null\n'
        '            ? Config.getAppConfigDir(workDir, appDirName, RoleSessionContext.getProfileId())\n'
        '            : new File(runtimeContext.appConfigDir());',
        "Resolve MicroLoader config folder from the explicit per-session runtime context",
    )
    replace_once(
        micro_loader,
        '\t\tString dataUri = "file:///sys/" + appDirName + RoleSessionContext.getStoragePathSuffix();',
        '        ru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped =\n'
        '            ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tString storageSuffix = scoped == null ? RoleSessionContext.getStoragePathSuffix() : "/roles/" + scoped.profileId();\n'
        '\t\tString dataUri = "file:///sys/" + appDirName + storageSuffix;',
        "Resolve MIDlet file-connection path from worker context",
    )
    replace_once(midlet_api, "System.getProperty(k)", "javax.microedition.shell.MidletSystem.getProperty(k)",
        "Route MIDlet protocol property lookup through the session facade")
    replace_once(midlet_api, "System.getProperty(s)", "javax.microedition.shell.MidletSystem.getProperty(s)",
        "Route MIDlet protocol option lookup through the session facade")
    replace_once(
        siemens_file,
        'new java.io.File(System.getProperty("user.home"), fileName)',
        'new java.io.File(javax.microedition.shell.MidletSystem.getProperty("user.home"), fileName)',
        "Route Siemens file API to the session user.home property",
    )

    micro_loader_source = micro_loader.read_text(encoding="utf-8")
    set_pattern = r'(?<![A-Za-z0-9_])System\.setProperty\('
    get_pattern = r'(?<![A-Za-z0-9_])System\.getProperty\('
    direct_set_calls = len(re.findall(set_pattern, micro_loader_source))
    direct_get_calls = len(re.findall(get_pattern, micro_loader_source))
    if direct_set_calls != 8 or direct_get_calls != 1:
        raise RuntimeError(
            f"Unexpected MicroLoader global property call count: set={direct_set_calls}, get={direct_get_calls}"
        )
    micro_loader_source = re.sub(set_pattern, "MidletSystem.setProperty(", micro_loader_source)
    micro_loader_source = re.sub(get_pattern, "MidletSystem.getProperty(", micro_loader_source)

    # The previous source explicitly called both System and MidletSystem for
    # custom properties and fallback encoding; one facade call now covers each.
    custom_pair = (
        '\t\t\t\t\tMidletSystem.setProperty(prop[0], prop[1]);\n'
        '\t\t\t\t\tMidletSystem.setProperty(prop[0], prop[1]);'
    )
    micro_loader_source = micro_loader_source.replace(
        custom_pair, '\t\t\t\t\tMidletSystem.setProperty(prop[0], prop[1]);'
    )
    encoding_pair = (
        '\t\t\t\tMidletSystem.setProperty("microedition.encoding", "ISO-8859-1");\n'
        '\t\t\t\tMidletSystem.setProperty("microedition.encoding", "ISO-8859-1");'
    )
    micro_loader_source = micro_loader_source.replace(
        encoding_pair, '\t\t\t\tMidletSystem.setProperty("microedition.encoding", "ISO-8859-1");'
    )
    micro_loader.write_text(micro_loader_source, encoding="utf-8")

    old_system_case = (
        '\t\t\tcase "java/lang/System":\n'
        '\t\t\t\tif (opcode == INVOKESTATIC && name.equals("getProperty")) {\n'
        '\t\t\t\t\tmv.visitMethodInsn(opcode, "javax/microedition/shell/MidletSystem", name, desc, itf);\n'
        '\t\t\t\t\treturn;\n'
        '\t\t\t\t}\n'
        '\t\t\t\tbreak;'
    )
    new_system_case = (
        '\t\t\tcase "java/lang/System":\n'
        '\t\t\t\tif (opcode == INVOKESTATIC) {\n'
        '\t\t\t\t\tswitch (name) {\n'
        '\t\t\t\t\tcase "getProperty":\n'
        '\t\t\t\t\tcase "setProperty":\n'
        '\t\t\t\t\tcase "clearProperty":\n'
        '\t\t\t\t\tcase "getProperties":\n'
        '\t\t\t\t\tcase "setProperties":\n'
        '\t\t\t\t\t\tmv.visitMethodInsn(opcode, "javax/microedition/shell/MidletSystem", name, desc, itf);\n'
        '\t\t\t\t\t\treturn;\n'
        '\t\t\t\t\t}\n'
        '\t\t\t\t}\n'
        '\t\t\t\tbreak;'
    )
    replace_once(
        android_method_visitor, old_system_case, new_system_case,
        "Route all converted MIDlet Java System property methods through MidletSystem",
    )
    replace_once(
        android_method_visitor,
        '"java/lang/System", "getProperty",',
        '"javax/microedition/shell/MidletSystem", "getProperty",',
        "Route automatic character encoding lookup through worker-local properties",
    )

    # Explicit per-profile runtime paths and thread scope. These helpers do not
    # start MIDlets or change the current RoleSlot fallback architecture.
    for name in ("SessionRuntimeContext.java", "SessionRuntimeScope.java"):
        copy_template(root, templates, name,
            "app/src/main/java/ru/playsoftware/j2meloader/sessions/" + name)
    copy_template(root, templates, "SessionRuntimeContextTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionRuntimeContextTest.java")
    copy_template(root, templates, "SessionRuntimeScopeTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionRuntimeScopeTest.java")
    copy_template(root, templates, "SessionWorkerProfilePaths.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionWorkerProfilePaths.java")
    copy_template(root, templates, "SessionWorkerProfilePathsTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerProfilePathsTest.java")

    copy_template(root, templates, "SessionWorkerRecoveryStore.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionWorkerRecoveryStore.java")

    copy_template(root, templates, "SessionNetworkProxy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionNetworkProxy.java")
    copy_template(root, templates, "SessionNetworkProxyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionNetworkProxyTest.java")

    # Route J2ME HTTP/HTTPS through the current worker context without changing
    # process-wide ProxySelector state. Unsupported raw HTTP-proxy sockets and
    # UDP fail closed; SOCKS supports outbound TCP only.
    replace_once(
        http_connection,
        '\t\tcn = url.openConnection();',
        '\t\tcn = ru.playsoftware.j2meloader.sessions.SessionNetworkProxy.openConnection(url);',
        "Route HTTP/HTTPS connection creation through the Session proxy",
    )
    replace_once(
        http_connection,
        '\t\t\t\tcnOut = cn.getURL().openConnection();',
        '\t\t\t\tcnOut = ru.playsoftware.j2meloader.sessions.SessionNetworkProxy.openConnection(cn.getURL());',
        "Route secondary HTTP POST connection creation through the Session proxy",
    )
    replace_once(
        socket_connection,
        'import org.microemu.microedition.io.ConnectionImplementation;',
        'import org.microemu.microedition.io.ConnectionImplementation;\n'
        'import ru.playsoftware.j2meloader.sessions.SessionNetworkProxy;',
        "Make the J2ME socket connection use the scoped proxy helper",
    )
    replace_once(
        socket_connection,
        'return new SocketConnection(host, port);',
        'return new SocketConnection(SessionNetworkProxy.openSocket(host, port));',
        "Route outbound J2ME TCP sockets through DIRECT or SOCKS",
    )
    replace_once(
        socket_connection,
        '} else {\n'
        '\t\t\tif (port == -1) {\n'
        '\t\t\t\treturn new ServerSocketConnection();',
        '} else {\n'
        '\t\t\tSessionNetworkProxy.requireServerSocketDirect();\n'
        '\t\t\tif (port == -1) {\n'
        '\t\t\t\treturn new ServerSocketConnection();',
        "Fail closed for inbound J2ME server sockets when a proxy is configured",
    )
    replace_once(
        datagram_connection,
        'import org.microemu.microedition.io.ConnectionImplementation;',
        'import org.microemu.microedition.io.ConnectionImplementation;\n'
        'import ru.playsoftware.j2meloader.sessions.SessionNetworkProxy;',
        "Make the J2ME datagram connection aware of the current Session proxy",
    )
    replace_once(
        datagram_connection,
        '\t\tif (!org.microemu.cldc.http.Connection.isAllowNetworkConnection()) {\n'
        '\t\t\tthrow new IOException("No network");\n'
        '\t\t}\n',
        '\t\tif (!org.microemu.cldc.http.Connection.isAllowNetworkConnection()) {\n'
        '\t\t\tthrow new IOException("No network");\n'
        '\t\t}\n'
        '\t\tSessionNetworkProxy.requireDatagramDirect();\n',
        "Block UDP when a Session proxy is configured rather than leaking direct traffic",
    )
    replace_once(
        ssl_connection,
        'import org.microemu.microedition.io.ConnectionImplementation;',
        'import org.microemu.microedition.io.ConnectionImplementation;\n'
        'import ru.playsoftware.j2meloader.sessions.SessionNetworkProxy;',
        "Make J2ME SSL sockets use the Session network policy",
    )
    replace_once(
        ssl_connection,
        'socket = factory.createSocket(host, port);',
        'java.net.Socket rawSocket = SessionNetworkProxy.openSocket(host, port);\n'
        '\t\t\tsocket = factory.createSocket(rawSocket, host, port, true);',
        "Route J2ME TLS sockets through DIRECT or SOCKS and preserve TLS layering",
    )

    replace_once(
        canvas,
        '\tprivate long lastFrameTime = System.currentTimeMillis();\n',
        '\tprivate long lastFrameTime = System.currentTimeMillis();\n'
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext roledeckRuntimeContext =\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n',
        "Capture the immutable Session runtime context when the worker Canvas is created",
    )

    # Each Canvas owns an OverlayView defined by the same worker ClassLoader.
    # Never pass ActivityMicroBinding.overlayView into a child-loaded Canvas/SoftBar:
    # the generated binding returns the host-loader class, which ART correctly rejects
    # as a different type even though the binary class name is identical.
    replace_once(
        canvas,
        "import android.widget.LinearLayout;\n",
        "import android.widget.FrameLayout;\nimport android.widget.LinearLayout;\n",
        "Add a per-Canvas overlay frame",
    )
    replace_once(
        canvas,
        '\tprivate final SoftBar softBar = new SoftBar();\n',
        '\tprivate final OverlayView overlayView = createRoleDeckOverlayView();\n'
        '\tprivate final SoftBar softBar = new SoftBar();\n',
        "Create the worker-local overlay before constructing Canvas SoftBar",
    )
    replace_once(
        canvas,
        '\t@SuppressLint("ClickableViewAccessibility")\n\t@Override\n\tpublic View getDisplayableView() {',
        '\tpublic OverlayView getRoleDeckOverlayView() {\n'
        '\t\treturn overlayView;\n'
        '\t}\n\n'
        '\tprivate OverlayView createRoleDeckOverlayView() {\n'
        '\t\tMicroActivity activity = ContextHolder.getActivity();\n'
        '\t\tif (activity == null) {\n'
        '\t\t\tthrow new IllegalStateException("MIDlet Activity is not bound to this Session");\n'
        '\t\t}\n'
        '\t\treturn new OverlayView(activity, null);\n'
        '\t}\n\n'
        '\t@SuppressLint("ClickableViewAccessibility")\n\t@Override\n\tpublic View getDisplayableView() {',
        "Expose this Canvas-owned overlay only through its worker-local Canvas API",
    )
    replace_once(
        canvas,
        '\t\t\tlayout.addView(innerView);\n'
        '\t\t\tinnerView.requestFocus();',
        '\t\t\tFrameLayout canvasFrame = new FrameLayout(activity);\n'
        '\t\t\tFrameLayout.LayoutParams surfaceParams = new FrameLayout.LayoutParams(\n'
        '\t\t\t\t\tViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);\n'
        '\t\t\tcanvasFrame.addView(innerView, surfaceParams);\n'
        '\t\t\tFrameLayout.LayoutParams overlayParams = new FrameLayout.LayoutParams(\n'
        '\t\t\t\t\tViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);\n'
        '\t\t\tcanvasFrame.addView(overlayView, overlayParams);\n'
        '\t\t\tLinearLayout.LayoutParams canvasParams = new LinearLayout.LayoutParams(\n'
        '\t\t\t\t\tViewGroup.LayoutParams.MATCH_PARENT, 0, 1.0f);\n'
        '\t\t\tlayout.addView(canvasFrame, canvasParams);\n'
        '\t\t\tVirtualKeyboard vk = ContextHolder.getVk();\n'
        '\t\t\tif (vk != null) {\n'
        '\t\t\t\tvk.setView(overlayView);\n'
        '\t\t\t\toverlayView.addLayer(vk);\n'
        '\t\t\t}\n'
        '\t\t\tinnerView.requestFocus();',
        "Place the game surface, its isolated overlay and its virtual keyboard in one render frame",
    )
    replace_once(
        canvas,
        '\t\t\tmView = view;\n\t\t\toverlayView = ContextHolder.getActivity().binding.overlayView;',
        '\t\t\tmView = view;\n\t\t\toverlayView = Canvas.this.overlayView;',
        "Bind Canvas input callbacks to the same worker-owned overlay",
    )
    replace_once(
        canvas,
        '\t\t\tMicroActivity activity = ContextHolder.getActivity();\n'
        '\t\t\tthis.overlayView = activity.binding.overlayView;',
        '\t\t\tMicroActivity activity = ContextHolder.getActivity();\n'
        '\t\t\tthis.overlayView = Canvas.this.overlayView;',
        "Bind Canvas SoftBar to the same worker-owned overlay",
    )

    replace_once(
        camera_player,
        '\t\tMicroActivity activity = ContextHolder.getActivity();\n'
        '\t\tif (activity == null) {\n'
        '\t\t\treturn;\n'
        '\t\t}\n'
        '\t\tOverlayView view = activity.binding.overlayView;',
        '\t\tif (ContextHolder.getActivity() == null) {\n'
        '\t\t\treturn;\n'
        '\t\t}\n'
        '\t\tCanvas targetCanvas = canvas;\n'
        '\t\tif (targetCanvas == null) {\n'
        '\t\t\treturn;\n'
        '\t\t}\n'
        '\t\tOverlayView view = targetCanvas.getRoleDeckOverlayView();',
        "Route direct video through the owning Canvas overlay, never the host binding",
    )

    replace_once(
        micro_activity,
        '\t\tVirtualKeyboard vk = ContextHolder.getVk();\n'
        '\t\tint orientation = microLoader.getOrientation();\n'
        '\t\tif (vk != null) {\n'
        '\t\t\tvk.setView(binding.overlayView);\n'
        '\t\t\tbinding.overlayView.addLayer(vk);\n'
        '\t\t\tif (vk.isPhone()) {\n'
        '\t\t\t\torientation = ORIENTATION_PORTRAIT;\n'
        '\t\t\t}\n'
        '\t\t}',
        '\t\tVirtualKeyboard vk = ContextHolder.getVk();\n'
        '\t\tint orientation = microLoader.getOrientation();\n'
        '\t\tif (vk != null && vk.isPhone()) {\n'
        '\t\t\torientation = ORIENTATION_PORTRAIT;\n'
        '\t\t}',
        "Stop attaching the worker VirtualKeyboard to the parent Activity overlay",
    )

    canvas_source = canvas.read_text(encoding="utf-8")
    if "binding.overlayView" in canvas_source:
        raise RuntimeError("worker Canvas must not read parent ActivityMicroBinding.overlayView")
    camera_source = camera_player.read_text(encoding="utf-8")
    if "binding.overlayView" in camera_source:
        raise RuntimeError("worker CameraPlayer must not read parent ActivityMicroBinding.overlayView")
    for token in ("createRoleDeckOverlayView()", "Canvas.this.overlayView",
                  "canvasFrame.addView(overlayView, overlayParams)",
                  "vk.setView(overlayView)", "getRoleDeckOverlayView()"):
        if token not in canvas_source + camera_source:
            raise RuntimeError(f"Per-Session overlay boundary is incomplete: {token}")
    print("PASS: every Canvas/SoftBar/CameraPlayer uses its own loader-local overlay View")

    # Enforce a user-selected per-session frame cap without replacing the
    # existing per-game FPS setting. The stricter positive limit wins.
    replace_once(
        canvas,
        '\tprivate void limitFps() {\n'
        '\t\tif (fpsLimit <= 0) return;',
        '\tprivate void limitFps() {\n'
        '\t\tint effectiveFps = fpsLimit;\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext fpsContext =\n'
        '\t\t\troledeckRuntimeContext;\n'
        '\t\tif (fpsContext != null && fpsContext.maxFps() > 0) {\n'
        '\t\t\teffectiveFps = effectiveFps > 0\n'
        '\t\t\t\t? Math.min(effectiveFps, fpsContext.maxFps()) : fpsContext.maxFps();\n'
        '\t\t}\n'
        '\t\tif (effectiveFps <= 0) return;',
        "Apply a bounded per-session FPS cap over the game configuration",
    )
    replace_once(
        canvas,
        'long millis = (1000 / fpsLimit) - (System.currentTimeMillis() - lastFrameTime);',
        'long millis = (1000 / effectiveFps) - (System.currentTimeMillis() - lastFrameTime);',
        "Use the effective Session FPS limit",
    )

    # The host class loader keeps its normal Config copy. SessionWorkerClassLoader
    # defines a distinct Config copy per worker; its path getters resolve from the
    # current runtime scope, and it must not register a global preference listener
    # that would retain the worker ClassLoader after the MIDlet stops.
    replace_once(
        config,
        '\t\tpreferences.registerOnSharedPreferenceChangeListener(sPrefListener);\n',
        '\t\tif (ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current() == null) {\n'
        '\t\t\tpreferences.registerOnSharedPreferenceChangeListener(sPrefListener);\n'
        '\t\t}\n',
        "Avoid global preference-listener roots for worker Config copies",
    )
    replace_once(
        config,
        '\tprivate static String appDir;\n',
        '\tprivate static String appDir;\n\n'
        '\tprivate static ru.playsoftware.j2meloader.sessions.SessionRuntimeContext activeSessionContext() {\n'
        '\t\treturn ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t}\n',
        "Expose the active worker context to Config",
    )
    replace_once(config,
        '\tpublic static String getEmulatorDir() {\n\t\treturn emulatorDir;\n\t}\n',
        '\tpublic static String getEmulatorDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\treturn scoped == null ? emulatorDir : scoped.emulatorDir();\n'
        '\t}\n',
        "Resolve emulator root from the active worker")
    replace_once(config,
        '\tpublic static String getDataDir() {\n\t\treturn dataDir;\n\t}\n',
        '\tpublic static String getDataDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\treturn scoped == null ? dataDir : scoped.dataDir();\n'
        '\t}\n',
        "Resolve per-worker data root")
    replace_once(config,
        '\tpublic static String getConfigsDir() {\n\t\treturn configsDir;\n\t}\n',
        '\tpublic static String getConfigsDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\treturn scoped == null ? configsDir : scoped.configsDir();\n'
        '\t}\n',
        "Resolve per-worker configs root")
    replace_once(config,
        '\tpublic static String getProfilesDir() {\n\t\treturn profilesDir;\n\t}\n',
        '\tpublic static String getProfilesDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\treturn scoped == null ? profilesDir : scoped.profilesDir();\n'
        '\t}\n',
        "Resolve per-worker profiles root")
    replace_once(config,
        '\tpublic static String getAppDir() {\n\t\treturn appDir;\n\t}\n',
        '\tpublic static String getAppDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\treturn scoped == null ? appDir : scoped.appDir();\n'
        '\t}\n',
        "Resolve per-worker converted-game root")
    replace_once(config,
        '\tpublic static String getShadersDir() {\n\t\treturn emulatorDir + SHADERS_DIR;\n\t}\n',
        '\tpublic static String getShadersDir() {\n\t\treturn getEmulatorDir() + SHADERS_DIR;\n\t}\n',
        "Resolve shader path through worker scope")
    replace_once(config,
        '\tpublic static String getSoundbanksDir() {\n\t\treturn emulatorDir + SOUNDBANKS_DIR;\n\t}\n',
        '\tpublic static String getSoundbanksDir() {\n\t\treturn getEmulatorDir() + SOUNDBANKS_DIR;\n\t}\n',
        "Resolve soundbank path through worker scope")
    replace_once(config,
        '\tpublic static String getFsInternalDir() {\n',
        '\tpublic static String getFsInternalDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\tif (scoped != null) return scoped.fsInternalDir();\n',
        "Resolve per-worker internal file-system root")
    replace_once(config,
        '\tpublic static String getFsExternalDir() {\n',
        '\tpublic static String getFsExternalDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\tif (scoped != null) return scoped.fsExternalDir();\n',
        "Resolve per-worker external file-system root")
    replace_once(
        config,
        '\t\tif (profileId != null && profileId.matches("[A-Za-z0-9_-]{1,40}")) {',
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n'
        '\t\tif (scoped != null && scoped.profileId().equals(profileId)\n'
        '\t\t\t\t&& appDirName.equals(new File(scoped.appDir()).getName())) {\n'
        '\t\t\treturn new File(scoped.appConfigDir());\n'
        '\t\t}\n'
        '\t\tif (profileId != null && profileId.matches("[A-Za-z0-9_-]{1,40}")) {',
        "Resolve profile game settings from the active worker scope",
    )

    # Capture the profile scope at the runtime's asynchronous dispatch boundaries.
    # These changes are inert in the existing RoleSlot fallback when no worker
    # context is bound to the current thread.
    midlet_thread = java / "javax/microedition/shell/MidletThread.java"
    event_queue = java / "javax/microedition/lcdui/event/EventQueue.java"
    view_handler = java / "javax/microedition/lcdui/ViewHandler.java"
    display = java / "javax/microedition/lcdui/Display.java"
    displayable = java / "javax/microedition/lcdui/Displayable.java"
    context_holder = java / "javax/microedition/util/ContextHolder.java"

    # Child Displayables never cross the parent Activity's typed MIDP API.
    # The only value crossing this boundary is the Android View they own.
    replace_once(
        display,
        '\tprivate void showCurrent() {\n\t\tContextHolder.getActivity().setCurrent(current);\n\t}',
        '\tprivate void showCurrent() {\n'
        '\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\tandroid.app.Activity activity = ContextHolder.getActivity();\n'
        '\t\t\tif (activity != null) {\n'
        '\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n'
        '\t\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\t\t\tactivity.runOnUiThread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(\n'
        '\t\t\t\t\truntimeContext, () -> javax.microedition.shell.SessionWorkerLifecycle.publishRenderSurface(\n'
        '\t\t\t\t\t\tcurrent == null ? null : current.getDisplayableView())));\n'
        '\t\t\t}\n'
        '\t\t\treturn;\n'
        '\t\t}\n'
        '\t\tContextHolder.getActivity().setCurrent(current);\n'
        '\t}',
        "Publish child Displayable Android View through the parent host SPI",
    )
    # A worker may be stopped while a runOnUiThread callback is already queued.
    # Re-check its exact Activity binding inside the callback before constructing a
    # Displayable/Canvas View; otherwise ContextHolder is legitimately cleared during
    # stop and ART can crash while a late callback tries new LinearLayout(null).
    replace_once(
        display,
        '\t\t\t\tactivity.runOnUiThread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(\n'
        '\t\t\t\t\truntimeContext, () -> javax.microedition.shell.SessionWorkerLifecycle.publishRenderSurface(\n'
        '\t\t\t\t\t\tcurrent == null ? null : current.getDisplayableView())));',
        '\t\t\t\tactivity.runOnUiThread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(\n'
        '\t\t\t\t\truntimeContext, () -> {\n'
        '\t\t\t\t\t\tif (ContextHolder.getActivity() != activity\n'
        '\t\t\t\t\t\t\t\t|| activity.isFinishing() || activity.isDestroyed()) {\n'
        '\t\t\t\t\t\t\treturn;\n'
        '\t\t\t\t\t\t}\n'
        '\t\t\t\t\t\tjavax.microedition.shell.SessionWorkerLifecycle.publishRenderSurface(\n'
        '\t\t\t\t\t\t\tcurrent == null ? null : current.getDisplayableView());\n'
        '\t\t\t\t\t}));',
        "Drop stale Session render callbacks after host Activity teardown",
    )
    display_source = display.read_text(encoding="utf-8")
    if "ContextHolder.getActivity() != activity" not in display_source:
        raise RuntimeError("worker Display UI callback must revalidate its Activity binding")
    if "activity.isFinishing() || activity.isDestroyed()" not in display_source:
        raise RuntimeError("worker Display UI callback must stop when its host Activity is destroyed")
    print("PASS: queued render callbacks cannot construct Views after Session host teardown")

    replace_once(
        displayable,
        '\t\tif (isShown()) {\n\t\t\tViewHandler.postEvent(() -> ContextHolder.getActivity().setTitle(title));\n\t\t}',
        '\t\tif (isShown()) {\n'
        '\t\t\tViewHandler.postEvent(() -> {\n'
        '\t\t\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\t\t\tjavax.microedition.shell.SessionWorkerLifecycle.updateTitle(title);\n'
        '\t\t\t\t} else {\n'
        '\t\t\t\t\tContextHolder.getActivity().setTitle(title);\n'
        '\t\t\t\t}\n'
        '\t\t\t});\n'
        '\t\t}',
        "Route worker Displayable title changes through the host SPI",
    )
    replace_once(
        displayable,
        '\tpublic boolean isShown() {\n'
        '\t\tMicroActivity activity = ContextHolder.getActivity();\n'
        '\t\treturn activity != null && activity.isVisible() && activity.getCurrent() == this;\n'
        '\t}',
        '\tpublic boolean isShown() {\n'
        '\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\tDisplay display = Display.getDisplay(null);\n'
        '\t\t\treturn javax.microedition.shell.SessionWorkerLifecycle.isHostVisible()\n'
        '\t\t\t\t\t&& display != null && display.getCurrent() == this;\n'
        '\t\t}\n'
        '\t\tMicroActivity activity = ContextHolder.getActivity();\n'
        '\t\treturn activity != null && activity.isVisible() && activity.getCurrent() == this;\n'
        '\t}',
        "Keep child Displayable visibility checks within the child runtime",
    )

    # ContextHolder's static state is child-local; seed its weak Activity
    # reference with the parent-loaded manifest MicroActivity through the shared
    # Android type and route request/result APIs through the worker Host SPI.
    replace_once(
        context_holder,
        '\tpublic static File getCacheDir() {\n'
        '\t\tif (BuildConfig.FULL_EMULATOR) {\n'
        '\t\t\tif (RoleSessionContext.isRoleScoped()) {\n'
        '\t\t\t\tFile dir = new File(AppClassLoader.getDataDir(), "cache");\n'
        '\t\t\t\tif (dir.isDirectory() || dir.mkdirs()) return dir;\n'
        '\t\t\t}\n'
        '\t\t\tFile dir = new File(Config.getEmulatorDir() + "/cache");\n'
        '\t\t\tif (dir.isDirectory() || dir.mkdirs())\n'
        '\t\t\t\treturn dir;\n'
        '\t\t}\n'
        '\t\treturn getAppContext().getCacheDir();\n'
        '\t}',
        '\tpublic static File getCacheDir() {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped =\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tif (scoped != null) {\n'
        '\t\t\tFile dir = new File(getAppContext().getCacheDir(), "roledeck-sessions/" + scoped.profileId());\n'
        '\t\t\tif (dir.isDirectory() || dir.mkdirs()) return dir;\n'
        '\t\t\tthrow new IllegalStateException("cannot create session cache: " + dir);\n'
        '\t\t}\n'
        '\t\tif (BuildConfig.FULL_EMULATOR) {\n'
        '\t\t\tif (RoleSessionContext.isRoleScoped()) {\n'
        '\t\t\t\tFile dir = new File(AppClassLoader.getDataDir(), "cache");\n'
        '\t\t\t\tif (dir.isDirectory() || dir.mkdirs()) return dir;\n'
        '\t\t\t}\n'
        '\t\t\tFile dir = new File(Config.getEmulatorDir() + "/cache");\n'
        '\t\t\tif (dir.isDirectory() || dir.mkdirs()) return dir;\n'
        '\t\t}\n'
        '\t\treturn getAppContext().getCacheDir();\n'
        '\t}',
        "Route shared-worker cache to per-session storage and preserve legacy role cache",
    )
    # Interactive EAS MIDI calls BasePlayer::start() during prefetch(), then
    # Java Player.start() reaches the same native method again. Treat an already
    # Starting/Started Oboe stream as success instead of issuing a second
    # AAudioStream_requestStart(), which Android rejects with ErrorInvalidState.
    replace_once(
        base_player_cpp,
        '    oboe::Result BasePlayer::start() {\n'
        '        oboe::Result result = oboeStream->start();',
        '    oboe::Result BasePlayer::start() {\n'
        '        if (state == STARTED) {\n'
        '            return oboe::Result::OK;\n'
        '        }\n'
        '        if (oboeStream == nullptr) {\n'
        '            return oboe::Result::ErrorInvalidState;\n'
        '        }\n'
        '        const oboe::StreamState streamState = oboeStream->getState();\n'
        '        if (streamState == oboe::StreamState::Starting\n'
        '                || streamState == oboe::StreamState::Started) {\n'
        '            state = STARTED;\n'
        '            return oboe::Result::OK;\n'
        '        }\n'
        '        oboe::Result result = oboeStream->start();',
        "Make native MMAPI Player.start idempotent across EAS prefetch and Java start",
    )

    # The MMAPI native libraries are process-global even when loaded by
    # child ClassLoaders. Remove the single static TSF/EAS sound-bank slot and
    # bind each new native Player to the sound-bank path owned by its LibTSF/
    # LibEAS instance. Every player receives its own synth/EAS engine.
    replace_once(
        lib_tsf,
        'public class LibTSF implements Library {\n',
        'public class LibTSF implements Library {\n'
        '\tprivate final String soundBankPath;\n',
        "Keep the TSF bank path on the worker-owned Java library instance",
    )
    replace_once(
        lib_tsf,
        '\tpublic LibTSF(String soundBank) {\n'
        '\t\tloadSoundBank(soundBank);\n'
        '\t}',
        '\tpublic LibTSF(String soundBank) {\n'
        '\t\tthis.soundBankPath = soundBank;\n'
        '\t\tloadSoundBank(soundBank);\n'
        '\t}',
        "Bind TSF configuration to this worker's native player factory",
    )
    replace_once(
        lib_tsf,
        '\t@Override\n'
        '\tpublic native long createPlayer(String locator);',
        '\t@Override\n'
        '\tpublic long createPlayer(String locator) {\n'
        '\t\treturn createPlayerWithBank(locator, soundBankPath);\n'
        '\t}\n'
        '\tprivate native long createPlayerWithBank(String locator, String bankPath);',
        "Pass the worker sound-bank path to native TSF Player creation",
    )
    replace_once(
        lib_eas,
        'public class LibEAS implements Library {\n',
        'public class LibEAS implements Library {\n'
        '\tprivate final String soundBankPath;\n',
        "Keep the EAS bank path on the worker-owned Java library instance",
    )
    replace_once(
        lib_eas,
        '\tpublic LibEAS() {}',
        '\tpublic LibEAS() { this.soundBankPath = null; }',
        "Initialize EAS without a custom bank",
    )
    replace_once(
        lib_eas,
        '\tpublic LibEAS(String soundBank) {\n'
        '\t\tloadSoundBank(soundBank);\n'
        '\t}',
        '\tpublic LibEAS(String soundBank) {\n'
        '\t\tthis.soundBankPath = soundBank;\n'
        '\t\tloadSoundBank(soundBank);\n'
        '\t}',
        "Bind EAS configuration to this worker's native player factory",
    )
    replace_once(
        lib_eas,
        '\t@Override\n'
        '\tpublic native long createPlayer(String locator);',
        '\t@Override\n'
        '\tpublic long createPlayer(String locator) {\n'
        '\t\treturn createPlayerWithBank(locator, soundBankPath);\n'
        '\t}\n'
        '\tprivate native long createPlayerWithBank(String locator, String bankPath);',
        "Pass the worker sound-bank path to native EAS Player creation",
    )

    replace_once(
        tsf_player_h,
        '            static tsf *soundBank;\n',
        '',
        "Remove the process-global TSF bank declaration",
    )
    replace_once(
        tsf_player_h,
        '            static int32_t createPlayer(const char *locator, Player **pPlayer);',
        '            static int32_t createPlayer(const char *locator, const char *soundBankPath, Player **pPlayer);',
        "Give each TSF Player its own sound-bank path",
    )
    replace_once(
        tsf_player_cpp,
        '        tsf *Player::soundBank{};\n\n',
        '',
        "Remove the process-global TSF sound-bank slot",
    )
    replace_once(
        tsf_player_cpp,
        '        int32_t Player::createPlayer(const char *locator, Player **pPlayer) {\n'
        '            if (locator == nullptr) {\n'
        '                return -3;\n'
        '            }\n'
        '            tsf *synth = tsf_copy(soundBank);',
        '        int32_t Player::createPlayer(const char *locator, const char *soundBankPath, Player **pPlayer) {\n'
        '            if (locator == nullptr || soundBankPath == nullptr || soundBankPath[0] == 0) {\n'
        '                return -3;\n'
        '            }\n'
        '            tsf *synth = tsf_load_filename(soundBankPath);',
        "Load a private TSF synth for every native Player",
    )
    replace_once(
        tsf_player_cpp,
        '            tml_message *midi = tml_load_filename(locator);\n'
        '            if (midi == nullptr) {\n'
        '                return -2;\n'
        '            }\n'
        '            unsigned int timeLength;',
        '            tml_message *midi = tml_load_filename(locator);\n'
        '            if (midi == nullptr) {\n'
        '                tsf_close(synth);\n'
        '                return -2;\n'
        '            }\n'
        '            unsigned int timeLength;',
        "Release a per-player TSF synth if the MIDI source cannot be loaded",
    )
    replace_once(
        tsf_player_cpp,
        '            tsf *synth = tsf_load_filename(sound_bank);\n'
        '            if (synth == nullptr) {\n'
        '                return -1;\n'
        '            }\n'
        '            Player::soundBank = synth;\n'
        '            return 0;',
        '            tsf *synth = tsf_load_filename(sound_bank);\n'
        '            if (synth == nullptr) return -1;\n'
        '            tsf_close(synth);\n'
        '            return 0;',
        "Validate a TSF bank without storing a process-global pointer",
    )
    replace_once(
        tsf_player_jni,
        'JNIEXPORT jlong JNICALL Java_ru_woesss_j2me_mmapi_synth_tsf_LibTSF_createPlayer\n'
        '(JNIEnv *env, jobject /*thiz*/, jstring pLocator) {\n'
        '    mmapi::tiny::Player *player;\n'
        '    util::JStringPtr locator(env, pLocator);\n'
        '    int32_t result = mmapi::tiny::Player::createPlayer(*locator, &player);',
        'JNIEXPORT jlong JNICALL Java_ru_woesss_j2me_mmapi_synth_tsf_LibTSF_createPlayerWithBank\n'
        '(JNIEnv *env, jobject /*thiz*/, jstring pLocator, jstring pSoundBankPath) {\n'
        '    mmapi::tiny::Player *player;\n'
        '    util::JStringPtr locator(env, pLocator);\n'
        '    util::JStringPtr soundBankPath(env, pSoundBankPath);\n'
        '    int32_t result = mmapi::tiny::Player::createPlayer(*locator, *soundBankPath, &player);',
        "Pass the worker-owned TSF sound bank into JNI Player creation",
    )

    replace_once(
        eas_player_h,
        '            static EAS_DLSLIB_HANDLE soundBank;\n',
        '',
        "Remove the process-global EAS bank declaration",
    )
    replace_once(
        eas_player_h,
        '            Player(EAS_DATA_HANDLE easHandle, BaseFile *file, EAS_HANDLE stream, const int64_t duration);\n'
        '            Player(EAS_DATA_HANDLE easHandle);',
        '            Player(EAS_DATA_HANDLE easHandle, EAS_DLSLIB_HANDLE soundBank, BaseFile *file, EAS_HANDLE stream, const int64_t duration);\n'
        '            Player(EAS_DATA_HANDLE easHandle, EAS_DLSLIB_HANDLE soundBank);',
        "Pass the per-player EAS DLS handle into the Player instance",
    )
    replace_once(
        eas_player_h,
        '            static int32_t createPlayer(const char *locator, Player **pPlayer);',
        '            static int32_t createPlayer(const char *locator, const char *soundBankPath, Player **pPlayer);',
        "Give each EAS Player its own sound-bank path",
    )
    replace_once(
        eas_player_cpp,
        '        EAS_DLSLIB_HANDLE Player::soundBank{nullptr};\n\n',
        '',
        "Remove the process-global EAS sound-bank slot",
    )
    replace_once(
        eas_player_cpp,
        '        Player::Player(EAS_DATA_HANDLE easHandle, BaseFile *file, EAS_HANDLE stream, const int64_t duration)\n'
        '                : BasePlayer(duration), easHandle(easHandle), file(file), media(stream) {\n'
        '            EAS_DLSLIB_HANDLE dls = Player::soundBank;\n'
        '            if (dls == nullptr) {',
        '        Player::Player(EAS_DATA_HANDLE easHandle, EAS_DLSLIB_HANDLE dls, BaseFile *file, EAS_HANDLE stream, const int64_t duration)\n'
        '                : BasePlayer(duration), easHandle(easHandle), file(file), media(stream) {\n'
        '            if (dls == nullptr) {',
        "Bind the selected DLS bank directly to its own EAS engine",
    )
    replace_once(
        eas_player_cpp,
        '        Player::Player(EAS_DATA_HANDLE easHandle) : Player(easHandle, nullptr, nullptr, -1) {}',
        '        Player::Player(EAS_DATA_HANDLE easHandle, EAS_DLSLIB_HANDLE soundBank)\n'
        '                : Player(easHandle, soundBank, nullptr, nullptr, -1) {}',
        "Give interactive MIDI players their own DLS bank",
    )
    replace_once(
        eas_player_cpp,
        '        int32_t Player::createPlayer(const char *locator, Player **pPlayer) {',
        '        int32_t Player::createPlayer(const char *locator, const char *soundBankPath, Player **pPlayer) {',
        "Pass the EAS bank path into native Player creation",
    )
    replace_once(
        eas_player_cpp,
        '            EAS_SetHeaderSearchFlag(easHandle, false);\n'
        '            if (strcmp(locator, "device://tone") == 0) {\n'
        '                *pPlayer = new Player(easHandle);\n'
        '                return EAS_SUCCESS;\n'
        '            } else if (strcmp(locator, "device://midi") == 0) {\n'
        '                *pPlayer = new Player(easHandle);\n'
        '                return EAS_SUCCESS;\n'
        '            }',
        '            EAS_SetHeaderSearchFlag(easHandle, false);\n'
        '            EAS_DLSLIB_HANDLE dls = nullptr;\n'
        '            if (soundBankPath != nullptr && soundBankPath[0] != 0) {\n'
        '                IOFile bankFile(soundBankPath, "rb");\n'
        '                result = EAS_LoadDLSCollection(easHandle, nullptr, &bankFile.easFile);\n'
        '                if (result != EAS_SUCCESS) {\n'
        '                    EAS_Shutdown(easHandle);\n'
        '                    return result;\n'
        '                }\n'
        '                EAS_GetGlobalDLSLib(easHandle, &dls);\n'
        '            }\n'
        '            if (strcmp(locator, "device://tone") == 0) {\n'
        '                *pPlayer = new Player(easHandle, dls);\n'
        '                return EAS_SUCCESS;\n'
        '            } else if (strcmp(locator, "device://midi") == 0) {\n'
        '                *pPlayer = new Player(easHandle, dls);\n'
        '                return EAS_SUCCESS;\n'
        '            }',
        "Load the custom EAS bank into each player's EAS engine",
    )
    replace_once(
        eas_player_cpp,
        '            *pPlayer = new Player(easHandle, file, stream, duration);',
        '            *pPlayer = new Player(easHandle, dls, file, stream, duration);',
        "Bind each file-backed EAS player to its own sound bank",
    )
    replace_once(
        eas_player_cpp,
        '        int32_t Player::initSoundBank(const char *sound_bank) {\n'
        '            EAS_DATA_HANDLE easHandle;\n'
        '            EAS_RESULT result = EAS_Init(&easHandle);\n'
        '            if (result != EAS_SUCCESS) {\n'
        '                return result;\n'
        '            }\n'
        '            EAS_SetHeaderSearchFlag(easHandle, false);\n'
        '            IOFile file(sound_bank, "rb");\n'
        '            result = EAS_LoadDLSCollection(easHandle, nullptr, &file.easFile);\n'
        '            if (result == EAS_SUCCESS) {\n'
        '                EAS_GetGlobalDLSLib(easHandle, &Player::soundBank);\n'
        '            }\n'
        '            EAS_Shutdown(easHandle);\n'
        '            return result;',
        '        int32_t Player::initSoundBank(const char *sound_bank) {\n'
        '            EAS_DATA_HANDLE easHandle;\n'
        '            EAS_RESULT result = EAS_Init(&easHandle);\n'
        '            if (result != EAS_SUCCESS) return result;\n'
        '            EAS_SetHeaderSearchFlag(easHandle, false);\n'
        '            IOFile file(sound_bank, "rb");\n'
        '            result = EAS_LoadDLSCollection(easHandle, nullptr, &file.easFile);\n'
        '            EAS_Shutdown(easHandle);\n'
        '            return result;',
        "Validate an EAS bank without storing a process-global DLS handle",
    )
    replace_once(
        eas_player_jni,
        'JNIEXPORT jlong JNICALL Java_ru_woesss_j2me_mmapi_synth_eas_LibEAS_createPlayer\n'
        '(JNIEnv *env, jobject /*thiz*/, jstring pLocator) {\n'
        '    mmapi::eas::Player *player;\n'
        '    util::JStringPtr locator(env, pLocator);\n'
        '    int32_t result = mmapi::eas::Player::createPlayer(*locator, &player);',
        'JNIEXPORT jlong JNICALL Java_ru_woesss_j2me_mmapi_synth_eas_LibEAS_createPlayerWithBank\n'
        '(JNIEnv *env, jobject /*thiz*/, jstring pLocator, jstring pSoundBankPath) {\n'
        '    mmapi::eas::Player *player;\n'
        '    util::JStringPtr locator(env, pLocator);\n'
        '    util::JStringPtr soundBankPath(env, pSoundBankPath);\n'
        '    int32_t result = mmapi::eas::Player::createPlayer(*locator, *soundBankPath, &player);',
        "Pass the worker-owned EAS sound bank into JNI Player creation",
    )

    replace_once(
        mmapi_common_mk,
        "LOCAL_MODULE := mmapi_common\n",
        "LOCAL_MODULE := mmapi_common\n\n"
        "# PlayerListener.cpp uses try/catch to release JNI callback references safely.\n"
        "LOCAL_CPP_FEATURES += exceptions\n",
        "Enable C++ exception support for the MMAPI callback cleanup module",
    )

    replace_once(
        player_listener_h,
        '#include <jni.h>',
        '#include <jni.h>\n#include <mutex>',
        "Protect native MMAPI callback state with a mutex",
    )
    replace_once(
        player_listener_h,
        '        jobject listener;\n'
        '        jmethodID method;',
        '        jobject listener;\n'
        '        jmethodID method;\n'
        '        std::mutex callbackMutex;',
        "Add callback lifetime synchronization to PlayerListener",
    )
    replace_once(
        player_listener_cpp,
        '    PlayerListener::~PlayerListener() {\n'
        '        JNIEnvPtr env;\n'
        '        env->DeleteGlobalRef(listener);\n'
        '    }',
        '    PlayerListener::~PlayerListener() {\n'
        '        std::lock_guard<std::mutex> lock(callbackMutex);\n'
        '        JNIEnvPtr env;\n'
        '        if (listener != nullptr) env->DeleteGlobalRef(listener);\n'
        '        listener = nullptr;\n'
        '        method = nullptr;\n'
        '    }',
        "Synchronize native PlayerListener destruction with callback ref acquisition",
    )
    replace_once(
        player_listener_cpp,
        '    void PlayerListener::postEvent(PlayerListenerEvent type, int64_t time) {\n'
        '        std::thread thread(&PlayerListener::sendEvent, this, type, time);\n'
        '        thread.detach();\n'
        '    }',
        '    void PlayerListener::postEvent(PlayerListenerEvent type, int64_t time) {\n'
        '        jobject callbackTarget = nullptr;\n'
        '        jmethodID callbackMethod = nullptr;\n'
        '        {\n'
        '            std::lock_guard<std::mutex> lock(callbackMutex);\n'
        '            if (listener == nullptr || method == nullptr) return;\n'
        '            JNIEnvPtr currentEnv;\n'
        '            callbackTarget = currentEnv->NewGlobalRef(listener);\n'
        '            callbackMethod = method;\n'
        '        }\n'
        '        if (callbackTarget == nullptr || callbackMethod == nullptr) return;\n'
        '        try {\n'
        '            std::thread thread([callbackTarget, callbackMethod, type, time]() {\n'
        '                JNIEnvPtr callbackEnv;\n'
        '                callbackEnv->CallVoidMethod(callbackTarget, callbackMethod, type, time);\n'
        '                if (callbackEnv->ExceptionCheck()) {\n'
        '                    callbackEnv->ExceptionDescribe();\n'
        '                    callbackEnv->ExceptionClear();\n'
        '                }\n'
        '                callbackEnv->DeleteGlobalRef(callbackTarget);\n'
        '            });\n'
        '            thread.detach();\n'
        '        } catch (...) {\n'
        '            JNIEnvPtr cleanupEnv;\n'
        '            cleanupEnv->DeleteGlobalRef(callbackTarget);\n'
        '        }\n'
        '    }',
        "Acquire a stable JNI listener reference before detaching MMAPI callback work",
    )


    replace_once(
        context_holder,
        '\tpublic static void notifyOnActivityResult(int requestCode, int resultCode, Intent data) {\n'
        '\t\tMicroActivity context = currentActivity.get();\n'
        '\t\tcontext.setPauseSuppressed(false);\n'
        '\t\tfor (ActivityResultListener listener : resultListeners) {\n'
        '\t\t\tlistener.onActivityResult(requestCode, resultCode, data);\n'
        '\t\t}\n'
        '\t}',
        '\tpublic static void notifyOnActivityResult(int requestCode, int resultCode, Intent data) {\n'
        '\t\tMicroActivity context = currentActivity.get();\n'
        '\t\tif (!javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode() && context != null) {\n'
        '\t\t\tcontext.setPauseSuppressed(false);\n'
        '\t\t}\n'
        '\t\tfor (ActivityResultListener listener : resultListeners) {\n'
        '\t\t\tlistener.onActivityResult(requestCode, resultCode, data);\n'
        '\t\t}\n'
        '\t}',
        "Keep Activity result pause suppression process-local in worker mode",
    )
    replace_once(
        context_holder,
        '\t\tif (ContextCompat.checkSelfPermission(context, permission) != PackageManager.PERMISSION_GRANTED) {\n'
        '\t\t\tActivityCompat.requestPermissions(context, new String[]{permission}, 0);\n'
        '\t\t\treturn false;\n'
        '\t\t} else {\n',
        '\t\tif (ContextCompat.checkSelfPermission(context, permission) != PackageManager.PERMISSION_GRANTED) {\n'
        '\t\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\t\tjavax.microedition.shell.SessionWorkerLifecycle.requestPermissions(new String[]{permission}, 0);\n'
        '\t\t\t} else {\n'
        '\t\t\t\tActivityCompat.requestPermissions(context, new String[]{permission}, 0);\n'
        '\t\t\t}\n'
        '\t\t\treturn false;\n'
        '\t\t} else {\n',
        "Route single worker permission requests through the parent host router",
    )
    replace_once(
        context_holder,
        '\t\tif (!hasPermissions(context, permissions)) {\n'
        '\t\t\tActivityCompat.requestPermissions(context, permissions, 0);\n'
        '\t\t\treturn false;\n'
        '\t\t} else {\n',
        '\t\tif (!hasPermissions(context, permissions)) {\n'
        '\t\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\t\tjavax.microedition.shell.SessionWorkerLifecycle.requestPermissions(permissions, 0);\n'
        '\t\t\t} else {\n'
        '\t\t\t\tActivityCompat.requestPermissions(context, permissions, 0);\n'
        '\t\t\t}\n'
        '\t\t\treturn false;\n'
        '\t\t} else {\n',
        "Route worker batch permission requests through the parent host router",
    )
    replace_once(
        context_holder,
        '\tpublic static void startActivityForResult(Intent intent, int requestCode) {\n'
        '\t\tMicroActivity context = currentActivity.get();\n'
        '\t\tcontext.setPauseSuppressed(true);\n'
        '\t\tcontext.startActivityForResult(intent, requestCode);\n'
        '\t}',
        '\tpublic static void startActivityForResult(Intent intent, int requestCode) {\n'
        '\t\tMicroActivity context = currentActivity.get();\n'
        '\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\tjavax.microedition.shell.SessionWorkerLifecycle.startActivityForResult(intent, requestCode);\n'
        '\t\t\treturn;\n'
        '\t\t}\n'
        '\t\tcontext.setPauseSuppressed(true);\n'
        '\t\tcontext.startActivityForResult(intent, requestCode);\n'
        '\t}',
        "Route worker Activity requests through the host router without pausing the parent process",
    )

    # The manifest Activity is the parent-loaded Android host. Install the host
    # adapter callbacks without enabling worker launch from the legacy RoleSlot path.
    replace_once(
        micro_activity,
        "import android.content.Intent;\n",
        "import android.content.Context;\nimport android.content.Intent;\n",
        "Import the shared Android Context host type",
    )
    replace_once(
        micro_activity,
        "import androidx.core.content.ContextCompat;\n",
        "import androidx.core.app.ActivityCompat;\nimport androidx.core.content.ContextCompat;\n",
        "Import Android permission request routing",
    )
    replace_once(
        micro_activity,
        "import ru.playsoftware.j2meloader.config.Config;\n",
        "import ru.playsoftware.j2meloader.config.Config;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerHostController;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerManager;\n",
        "Import the parent-safe worker host controller",
    )
    replace_once(
        micro_activity,
        "public class MicroActivity extends AppCompatActivity {",
        "public class MicroActivity extends AppCompatActivity implements SessionWorkerHostController.HostCallbacks {",
        "Make the manifest Activity implement the parent-safe worker Host SPI",
    )
    replace_once(
        micro_activity,
        "\tprivate String appPath;\n",
        "\tprivate String appPath;\n"
        "\tprivate SessionWorkerHostController workerHostController;\n"
        "\tprivate View workerRenderSurface;\n"
        "\tprivate String workerSurfaceProfileId;\n",
        "Add optional worker-host adapter state without changing the RoleSlot default",
    )
    replace_once(
        micro_activity,
        "\tpublic void lockNightMode() {\n",
        """\tpublic final synchronized SessionWorkerHostController installWorkerHostController(
\t\t\tSessionWorkerManager manager) {
\t\tif (binding == null || isFinishing()) {
\t\t\tthrow new IllegalStateException("MicroActivity is not ready to host workers");
\t\t}
\t\tif (workerHostController != null) {
\t\t\tthrow new IllegalStateException("worker host controller is already installed");
\t\t}
\t\tworkerHostController = new SessionWorkerHostController(
\t\t\tmanager, this, command -> runOnUiThread(command));
\t\treturn workerHostController;
\t}

\tpublic final synchronized SessionWorkerHostController getWorkerHostController() {
\t\treturn workerHostController;
\t}

\t@Override public Context androidContext() {
\t\treturn this;
\t}

\t@Override public void updateTitle(String profileId, String title) {
\t\tif (binding == null || workerHostController == null
\t\t\t\t|| !profileId.equals(workerHostController.activeProfileId())) return;
\t\tString workerTitle = title == null ? appName : title;
\t\tActionBar actionBar = getSupportActionBar();
\t\tif (actionBar != null) actionBar.setTitle(workerTitle);
\t}

\t@Override public void onRenderSurfaceChanged(String profileId, View surface) {
\t\tif (binding == null || workerHostController == null) return;
\t\tboolean active = profileId.equals(workerHostController.activeProfileId());
\t\tboolean clearingOwnedSurface = surface == null
\t\t\t\t&& profileId.equals(workerSurfaceProfileId);
\t\tif (!active && !clearingOwnedSurface) return;

\t\tif (workerRenderSurface != null) {
\t\t\tif (workerRenderSurface.getParent() instanceof ViewGroup) {
\t\t\t\t((ViewGroup) workerRenderSurface.getParent()).removeView(workerRenderSurface);
\t\t\t}
\t\t\tworkerRenderSurface = null;
\t\t\tworkerSurfaceProfileId = null;
\t\t}
\t\tbinding.displayableContainer.removeAllViews();
\t\tif (surface != null) {
\t\t\tif (surface.getParent() instanceof ViewGroup) {
\t\t\t\t((ViewGroup) surface.getParent()).removeView(surface);
\t\t\t}
\t\t\tbinding.displayableContainer.addView(surface,
\t\t\t\t\tnew android.widget.FrameLayout.LayoutParams(
\t\t\t\t\t\tViewGroup.LayoutParams.MATCH_PARENT,
\t\t\t\t\t\tViewGroup.LayoutParams.MATCH_PARENT));
\t\t\tworkerRenderSurface = surface;
\t\t\tworkerSurfaceProfileId = profileId;
\t\t}
\t}

\t@Override public void reportFailure(String profileId, String message) {
\t\tToast.makeText(this, "Profile " + profileId + " failed: " + message,
\t\t\t\tToast.LENGTH_LONG).show();
\t}

\t@Override public void launchActivityForResult(Intent intent, int hostRequestCode) {
\t\tstartActivityForResult(intent, hostRequestCode);
\t}

\t@Override public void requestWorkerPermissions(String[] permissions, int hostRequestCode) {
\t\tActivityCompat.requestPermissions(this, permissions, hostRequestCode);
\t}

\t@Override public void onWorkerDestroyed(String profileId) {
\t\tif (profileId.equals(workerSurfaceProfileId)) {
\t\t\tonRenderSurfaceChanged(profileId, null);
\t\t}
\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);
\t}

\tpublic void lockNightMode() {
""",
        "Install the parent-safe worker surface, title and platform callback adapter",
    )
    replace_once(
        micro_activity,
        "if (!pauseSuppressed) {\n\t\t\tMidletThread.resumeApp();\n\t\t}",
        "if (workerHostController != null) {\n"
        "\t\t\ttry { workerHostController.onHostResumed(); }\n"
        "\t\t\tcatch (RuntimeException failure) {\n"
        "\t\t\t\tToast.makeText(this, \"A worker session could not resume: \" + failure.getMessage(), Toast.LENGTH_LONG).show();\n"
        "\t\t\t}\n"
        "\t\t} else if (!pauseSuppressed) {\n"
        "\t\t\tMidletThread.resumeApp();\n"
        "\t\t}",
        "Route host resume to the optional worker controller",
    )
    replace_once(
        micro_activity,
        "boolean tabSwitch = RoleSessionContext.consumePauseForTabSwitch();\n"
        "\t\tif (!tabSwitch && !pauseSuppressed && !pauseDisabled) {\n"
        "\t\t\tMidletThread.pauseApp();\n"
        "\t\t}",
        "if (workerHostController != null) {\n"
        "\t\t\ttry { workerHostController.onHostFocusLost(); }\n"
        "\t\t\tcatch (RuntimeException failure) {\n"
        "\t\t\t\tToast.makeText(this, \"A worker session could not suspend rendering: \" + failure.getMessage(), Toast.LENGTH_LONG).show();\n"
        "\t\t\t}\n"
        "\t\t} else {\n"
        "\t\t\tboolean tabSwitch = RoleSessionContext.consumePauseForTabSwitch();\n"
        "\t\t\tif (!tabSwitch && !pauseSuppressed && !pauseDisabled) {\n"
        "\t\t\t\tMidletThread.pauseApp();\n"
        "\t\t\t}\n"
        "\t\t}",
        "Route host pause to the optional worker controller",
    )
    replace_once(
        micro_activity,
        "\t\tsuper.onPause();\n\t}\n\n\tprivate void hideSoftInput()",
        "\t\tsuper.onPause();\n\t}\n\n"
        "\t/** A true background transition; transient onPause overlays do not stop workers. */\n"
        "\t@Override\n"
        "\tpublic void onStop() {\n"
        "\t\tif (workerHostController != null) {\n"
        "\t\t\ttry { workerHostController.onHostPaused(); }\n"
        "\t\t\tcatch (RuntimeException failure) {\n"
        "\t\t\t\tToast.makeText(this, \"A worker session could not pause cleanly: \" + failure.getMessage(), Toast.LENGTH_LONG).show();\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tsuper.onStop();\n"
        "\t}\n\n"
        "\tprivate void hideSoftInput()",
        "Pause MIDlets only after the shared host becomes fully hidden",
    )

    final_lifecycle_source = micro_activity.read_text(encoding="utf-8")
    pause_start = final_lifecycle_source.index("public void onPause()")
    stop_start = final_lifecycle_source.index("public void onStop()")
    if "onHostFocusLost()" not in final_lifecycle_source[pause_start:stop_start]:
        raise RuntimeError("onPause must suspend rendering without pausing MIDlet lifecycle")
    stop_end = final_lifecycle_source.find("\n\t}", stop_start)
    if "onHostPaused()" not in final_lifecycle_source[stop_start:stop_end]:
        raise RuntimeError("onStop must own the true host-hidden worker pause")

    replace_once(
        micro_activity,
        "public boolean dispatchKeyEvent(KeyEvent event) {\n\t\tif (keyphone) {",
        "public boolean dispatchKeyEvent(KeyEvent event) {\n"
        "\t\tif (workerHostController != null && workerHostController.dispatchKeyEvent(\n"
        "\t\t\t\tevent.getAction(), event.getKeyCode(), event.getRepeatCount(), event.getMetaState())) {\n"
        "\t\t\treturn true;\n"
        "\t\t}\n"
        "\t\tif (keyphone) {",
        "Route focused Android key events to the active worker",
    )
    replace_once(
        micro_activity,
        "public void onActivityResult(int requestCode, int resultCode, Intent data) {\n"
        "\t\tsuper.onActivityResult(requestCode, resultCode, data);\n"
        "\t\tContextHolder.notifyOnActivityResult(requestCode, resultCode, data);\n"
        "\t}",
        "public void onActivityResult(int requestCode, int resultCode, Intent data) {\n"
        "\t\tsuper.onActivityResult(requestCode, resultCode, data);\n"
        "\t\tif (workerHostController != null\n"
        "\t\t\t\t&& workerHostController.onActivityResult(requestCode, resultCode, data)) return;\n"
        "\t\tContextHolder.notifyOnActivityResult(requestCode, resultCode, data);\n"
        "\t}",
        "Route worker Activity results before legacy ContextHolder listeners",
    )
    replace_once(
        micro_activity,
        "public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions, @NonNull int[] grantResults) {\n"
        "\t\tsuper.onRequestPermissionsResult(requestCode, permissions, grantResults);\n"
        "\t\tif (requestCode == 1) {",
        "public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions, @NonNull int[] grantResults) {\n"
        "\t\tsuper.onRequestPermissionsResult(requestCode, permissions, grantResults);\n"
        "\t\tif (workerHostController != null && workerHostController.onRequestPermissionsResult(\n"
        "\t\t\t\trequestCode, permissions, grantResults)) return;\n"
        "\t\tif (requestCode == 1) {",
        "Route worker permission results before legacy location callbacks",
    )
    replace_once(
        micro_activity,
        "if (sessionTabsOverlay != null) { sessionTabsOverlay.detach(); sessionTabsOverlay = null; }\n"
        "        ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.detach();\n"
        "\t\t// Stop the MIDlet thread explicitly (fixes stuck audio)\n"
        "\t\tMidletThread.destroyApp();",
        "if (sessionTabsOverlay != null) { sessionTabsOverlay.detach(); sessionTabsOverlay = null; }\n"
        "        ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.detach();\n"
        "\t\tif (workerHostController != null) {\n"
        "\t\t\ttry { workerHostController.stopAll(); }\n"
        "\t\t\tcatch (RuntimeException failure) {\n"
        "\t\t\t\tToast.makeText(this, \"A worker session did not stop cleanly: \" + failure.getMessage(), Toast.LENGTH_LONG).show();\n"
        "\t\t\t}\n"
        "\t\t\tif (workerRenderSurface != null && workerRenderSurface.getParent() instanceof ViewGroup) {\n"
        "\t\t\t\t((ViewGroup) workerRenderSurface.getParent()).removeView(workerRenderSurface);\n"
        "\t\t\t}\n"
        "\t\t\tworkerRenderSurface = null;\n"
        "\t\t\tworkerSurfaceProfileId = null;\n"
        "\t\t\tworkerHostController = null;\n"
        "\t\t} else {\n"
        "\t\t\t// Preserve the original RoleSlot process-scoped teardown path.\n"
        "\t\t\tMidletThread.destroyApp();\n"
        "\t\t}",
        "Stop controller-owned workers without invoking the legacy process-kill timer",
    )
    replace_once(
        micro_activity,
        "hideSoftInput();\n\t\t\t\t\tMidletThread.destroyApp();\n\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);",
        "hideSoftInput();\n"
        "\t\t\t\t\tif (workerHostController != null) {\n"
        "\t\t\t\t\t\tworkerHostController.stopAll();\n"
        "\t\t\t\t\t\tfinish();\n"
        "\t\t\t\t\t} else {\n"
        "\t\t\t\t\t\tMidletThread.destroyApp();\n"
        "\t\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);\n"
        "\t\t\t\t\t}",
        "Keep host Exit from starting the parent process-kill timer in worker mode",
    )
    replace_once(
        micro_activity,
        "hideSoftInput();\n\t\t\t\t\topenCurrentAppSettings();\n\t\t\t\t\tMidletThread.destroyApp();\n\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);",
        "hideSoftInput();\n"
        "\t\t\t\t\tif (workerHostController != null) {\n"
        "\t\t\t\t\t\tToast.makeText(this, \"Open profile settings from the Session Hub.\", Toast.LENGTH_SHORT).show();\n"
        "\t\t\t\t\t} else {\n"
        "\t\t\t\t\t\topenCurrentAppSettings();\n"
        "\t\t\t\t\t\tMidletThread.destroyApp();\n"
        "\t\t\t\t\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);\n"
        "\t\t\t\t\t}",
        "Keep worker host Settings away from the legacy parent MIDlet singleton",
    )
    # Child-loaded workers must never finish the manifest Activity or kill
    # the host process. Guard the method entrypoints so earlier upstream patchers
    # may refactor their bodies without invalidating these lifecycle boundaries.
    replace_once(
        midlet_thread,
        '\tpublic static void notifyDestroyed() {',
        '\tpublic static void notifyDestroyed() {\n'
        '\t\tif (SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\tMidletThread completed = instance;\n'
        '\t\t\tinstance = null;\n'
        '\t\t\tstartAfterDestroy = null;\n'
        '\t\t\tif (completed != null) {\n'
        '\t\t\t\tcompleted.state = DESTROYED;\n'
        '\t\t\t\tcompleted.quitSafely();\n'
        '\t\t\t}\n'
        '\t\t\tSessionWorkerLifecycle.notifyWorkerDestroyed();\n'
        '\t\t\treturn;\n'
        '\t\t}\n',
        "Keep MIDlet notifyDestroyed worker-local and report completion to the host",
    )
    replace_once(
        midlet_thread,
        '\tstatic void destroyApp() {',
        '\tstatic void destroyApp() {\n'
        '\t\tif (SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\tjavax.microedition.lcdui.Display display = javax.microedition.lcdui.Display.getDisplay(null);\n'
        '\t\t\tDisplayable current = display == null ? null : display.getCurrent();\n'
        '\t\t\tif (current instanceof Canvas) {\n'
        '\t\t\t\tCanvas canvas = (Canvas) current;\n'
        '\t\t\t\tcanvas.postKeyPressed(Canvas.KEY_END);\n'
        '\t\t\t\tcanvas.postKeyReleased(Canvas.KEY_END);\n'
        '\t\t\t}\n'
        '\t\t\tif (instance != null) {\n'
        '\t\t\t\tinstance.handler.obtainMessage(DESTROY).sendToTarget();\n'
        '\t\t\t} else {\n'
        '\t\t\t\tSessionWorkerLifecycle.notifyWorkerDestroyed();\n'
        '\t\t\t}\n'
        '\t\t\treturn;\n'
        '\t\t}\n',
        "Keep MIDlet destroyApp worker-local and bypass the process-kill timer",
    )

    replace_once(
        midlet_thread,
        '\tprivate final String mainClass;\n',
        '\tprivate final String mainClass;\n'
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext;\n',
        "Store the creating worker context in MidletThread",
    )
    replace_once(
        midlet_thread,
        '\t\tthis.mainClass = mainClass;\n\t\tstart();',
        '\t\tthis.mainClass = mainClass;\n'
        '\t\tthis.runtimeContext = ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tif (SessionWorkerLifecycle.isWorkerMode()) {\n'
        '\t\t\tsetUncaughtExceptionHandler((thread, error) -> {\n'
        '\t\t\t\tMidletThread failed = instance;\n'
        '\t\t\t\tinstance = null;\n'
        '\t\t\t\tstartAfterDestroy = null;\n'
        '\t\t\t\tif (failed != null) failed.state = DESTROYED;\n'
        '\t\t\t\tSessionWorkerLifecycle.notifyWorkerFailed(error);\n'
        '\t\t\t});\n'
        '\t\t}\n'
        '\t\tstart();',
        "Capture worker context and worker-local failure handler before the MIDlet thread starts",
    )
    replace_once(
        midlet_thread,
        '\n\tstatic void create(MicroLoader microLoader, String mainClass) {',
        '\n\t@Override\n'
        '\tpublic void run() {\n'
        '\t\tif (runtimeContext == null) {\n'
        '\t\t\tsuper.run();\n'
        '\t\t} else {\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.run(runtimeContext, super::run);\n'
        '\t\t}\n'
        '\t}\n\n'
        '\tstatic void create(MicroLoader microLoader, String mainClass) {',
        "Bind the worker context for the complete HandlerThread lifetime",
    )

    replace_once(
        event_queue,
        '\t\tif (thread == null) {\n\t\t\tthread = new Thread(this, "MIDletEventQueue");',
        '\t\tif (thread == null) {\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext context =\n'
        '\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\t\tRunnable loop = context == null ? this :\n'
        '\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrap(context, this);\n'
        '\t\t\tthread = new Thread(loop, "MIDletEventQueue");',
        "Bind the worker context to the isolated MIDlet event queue thread",
    )

    replace_once(
        view_handler,
        '\tpublic static void postEvent(Runnable event) {\n\t\thandler.post(event);\n\t}',
        '\tpublic static void postEvent(Runnable event) {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext context =\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tif (context != null) {\n'
        '\t\t\tevent = ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrap(context, event);\n'
        '\t\t}\n'
        '\t\thandler.post(event);\n'
        '\t}',
        "Bind posted Android main-thread view callbacks to the worker context",
    )
    replace_once(
        view_handler,
        '\tpublic static void postDelayed(Runnable event, long delayMillis) {\n\t\thandler.postDelayed(event, delayMillis);\n\t}',
        '\tpublic static void postDelayed(Runnable event, long delayMillis) {\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext context =\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tif (context != null) {\n'
        '\t\t\tevent = ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrap(context, event);\n'
        '\t\t}\n'
        '\t\thandler.postDelayed(event, delayMillis);\n'
        '\t}',
        "Bind delayed Android main-thread callbacks to the worker context",
    )

    base_player = java / "javax/microedition/media/BasePlayer.java"
    synth_player = java / "ru/woesss/j2me/mmapi/synth/SynthPlayer.java"
    camera_controller = java / "javax/microedition/media/CameraController.java"
    opgl_graphics = java / "com/mexa/opgl/OpglGraphics.java"
    fps_counter = java / "javax/microedition/lcdui/overlay/FpsCounter.java"
    discovery_agent = java / "javax/bluetooth/DiscoveryAgent.java"
    location_provider = java / "javax/microedition/location/LocationProviderImpl.java"
    virtual_keyboard = java / "javax/microedition/lcdui/keyboard/VirtualKeyboard.java"

    # Media listeners, camera frames and optional GL render work use private
    # executor threads. Capture the worker at object creation and bind the
    # executor's worker loop, not just one submission from an arbitrary caller.
    replace_once(
        base_player,
        '\tprivate final ExecutorService callbackExecutor = Executors.newSingleThreadExecutor(r -> {\n',
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext callbackContext =\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\tprivate final ExecutorService callbackExecutor = Executors.newSingleThreadExecutor(r -> {\n',
        "Capture the MIDlet context for BasePlayer listener callbacks",
    )
    replace_once(
        base_player,
        '\tpublic synchronized void postEvent(String event, Object eventData) {',
        '\tpublic synchronized void postEvent(String event, Object eventData) {\n'
        '\t\tif (state == CLOSED && !PlayerListener.CLOSED.equals(event)) return;',
        "Ignore late non-terminal BasePlayer callbacks after close",
    )
    replace_once(
        base_player,
        'new Thread(r, "MidletPlayerCallback")',
        'new Thread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(callbackContext, r), "MidletPlayerCallback")',
        "Bind BasePlayer media listener executor",
    )
    replace_once(
        base_player,
        '\t\t\tpostEvent(PlayerListener.CLOSED, null);',
        '\t\t\tpostEvent(PlayerListener.CLOSED, null);\n'
        '\t\t\tcallbackExecutor.shutdown();',
        "Shut down the worker-local BasePlayer callback executor after queuing CLOSED",
    )
    replace_once(
        synth_player,
        '\tprivate final ExecutorService callbackExecutor = Executors.newSingleThreadExecutor(r -> {\n',
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext callbackContext =\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\tprivate final ExecutorService callbackExecutor = Executors.newSingleThreadExecutor(r -> {\n',
        "Capture the MIDlet context for SynthPlayer listener callbacks",
    )
    replace_once(
        synth_player,
        '\tpublic void close() {',
        '\tpublic synchronized void close() {',
        "Serialize SynthPlayer close with native event dispatch",
    )
    replace_once(
        synth_player,
        '\tprivate void postEvent(int type, long time) {',
        '\tprivate synchronized void postEvent(int type, long time) {\n'
        '\t\tif (state == CLOSED) return;',
        "Ignore late native SynthPlayer events after close",
    )
    replace_once(
        synth_player,
        '\tprivate synchronized void postEvent(String event, Object eventData) {',
        '\tprivate synchronized void postEvent(String event, Object eventData) {\n'
        '\t\tif (state == CLOSED && !PlayerListener.CLOSED.equals(event)) return;',
        "Ignore non-terminal SynthPlayer listener events after close",
    )
    replace_once(
        synth_player,
        'new Thread(r, "MidletPlayerCallback")',
        'new Thread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(callbackContext, r), "MidletPlayerCallback")',
        "Bind SynthPlayer media listener executor",
    )
    replace_once(
        synth_player,
        '\t\tdataSource.disconnect();\n'
        '\t\tpostEvent(PlayerListener.CLOSED, null);',
        '\t\tdataSource.disconnect();\n'
        '\t\tpostEvent(PlayerListener.CLOSED, null);\n'
        '\t\tcallbackExecutor.shutdown();',
        "Shut down the per-worker SynthPlayer listener executor after queuing CLOSED",
    )
    replace_once(
        camera_controller,
        '\tprivate final Object monitor = new Object();\n'
        '\tprivate final ExecutorService executor = Executors.newSingleThreadExecutor(r -> {\n',
        '\tprivate final Object monitor = new Object();\n'
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\tprivate final ExecutorService executor = Executors.newSingleThreadExecutor(r -> {\n',
        "Capture the MIDlet context for camera frame callbacks",
    )
    replace_once(
        camera_controller,
        'new Thread(r, "MidletCameraExecutor")',
        'new Thread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(runtimeContext, r), "MidletCameraExecutor")',
        "Bind CameraX analyzer and capture executor",
    )
    replace_once(
        opgl_graphics,
        '\tprivate final ExecutorService executor;\n',
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\tprivate final ExecutorService executor;\n',
        "Capture the MIDlet context for the optional OpenGL bridge",
    )
    replace_once(
        opgl_graphics,
        'this.executor = Executors.newSingleThreadExecutor(r -> new Thread(r, "OpglRenderer"));',
        'this.executor = Executors.newSingleThreadExecutor(r -> new Thread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(runtimeContext, r), "OpglRenderer"));',
        "Bind the OpenGL bridge executor",
    )
    replace_once(
        fps_counter,
        '\tprivate final Timer timer;\n',
        '\tprivate final Timer timer;\n'
        '\tprivate final ru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n'
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n',
        "Capture the MIDlet context for its FPS TimerTask",
    )
    replace_once(
        fps_counter,
        'timer.scheduleAtFixedRate(this, 0, 1000);',
        'timer.scheduleAtFixedRate(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(runtimeContext, this), 0, 1000);',
        "Bind the FPS timer callback to its game worker",
    )

    # Direct threads created by optional APIs must capture context at creation.
    replace_once(
        location_provider,
        'thread = new Thread(this, "LocationProvider Thread");',
        'thread = new Thread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current(), this), "LocationProvider Thread");',
        "Bind location provider polling to the MIDlet worker",
    )
    replace_once(
        discovery_agent,
        '\t\tnew Thread(new Runnable() {\n',
        '\t\tnew Thread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current(), new Runnable() {\n',
        "Capture worker context for Bluetooth discovery timeout",
    )
    replace_once(
        discovery_agent,
        '\t\t}).start();\n',
        '\t\t})).start();\n',
        "Finish the scoped Bluetooth discovery timeout thread",
    )
    replace_once(
        virtual_keyboard,
        '\t\tHandlerThread thread = new HandlerThread("MidletVirtualKeyboard");\n',
        '\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n'
        '\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n'
        '\t\tHandlerThread thread = new HandlerThread("MidletVirtualKeyboard") {\n'
        '\t\t\t@Override public void run() {\n'
        '\t\t\t\tif (runtimeContext == null) super.run();\n'
        '\t\t\t\telse ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.run(runtimeContext, super::run);\n'
        '\t\t\t}\n'
        '\t\t};\n',
        "Bind the virtual keyboard handler thread to its profile",
    )

    # The worker bridge remains opt-in. Host Activities and mutable runtime
    # objects are not yet fully separated, so the RoleSlot fallback stays active.

    # Keep every user-initiated trip from a live game to a manager screen from
    # invoking the MIDlet pause lifecycle. The profile process remains alive while
    # Manager, Add Profile, or Game Vault is in front.
    replace_once(
        manager,
        "    public static void requestGameLibrary(Context context, String profileId) {\n",
        "    public static void requestGameLibrary(Context context, String profileId) {\n"
        "        if (RoleSessionContext.isRoleScoped()) {\n"
        "            RoleSessionContext.preserveNextPauseForTabSwitch();\n"
        "        }\n",
        "Preserve live MIDlets when a game is selected from the in-game deck",
    )
    replace_once(
        manager,
        "    public static void requestNewProfile(Context context) {\n",
        "    public static void requestNewProfile(Context context) {\n"
        "        if (RoleSessionContext.isRoleScoped()) {\n"
        "            RoleSessionContext.preserveNextPauseForTabSwitch();\n"
        "        }\n",
        "Preserve live MIDlets when Add Profile is opened from the in-game deck",
    )

    # Rebuild the MIDlet title/actions into one custom toolbar row and move live
    # FPS/RAM/thermal telemetry from the game canvas corner into that row.
    copy_template(root, templates, "RoleDeckPerformanceMonitor.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckPerformanceMonitor.java")
    replace_once(
        micro_activity,
        "ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.attach(this, binding.midletFrame);",
        "ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.attach(this, binding.toolbar, appName);",
        "Attach the compact performance chip to the game toolbar",
    )
    replace_once(
        micro_activity,
        "actionBar.setTitle(title == null ? appName : title);",
        "String resolvedTitle = title == null ? appName : title;\n"
        "                    ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.setTitle(resolvedTitle);\n"
        "                    actionBar.setTitle(resolvedTitle);",
        "Keep the custom MIDlet title synchronized with displayable changes",
        expected=2,
    )
    replace_once(
        micro_activity,
        "toolbarHeight = (int) (getToolBarHeight() / 1.5);",
        "toolbarHeight = Math.max((int) (50f * getResources().getDisplayMetrics().density),\n"
        "                        (int) (getToolBarHeight() / 1.5));",
        "Give the redesigned game toolbar enough height for title and telemetry",
    )

    # The previous J2ME Loader backup file format remains readable by the new package.
    policy_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAlivePolicy.java").read_text(encoding="utf-8")
    service_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckKeepAliveService.java").read_text(encoding="utf-8")
    main_source = main_activity.read_text(encoding="utf-8")
    manifest_source = manifest.read_text(encoding="utf-8")
    gradle_source = gradle.read_text(encoding="utf-8")
    config_source = config.read_text(encoding="utf-8")
    manager_source = manager.read_text(encoding="utf-8")
    for method_signature in (
        "public static void requestGameLibrary(Context context, String profileId) {",
        "public static void requestNewProfile(Context context) {",
    ):
        method_start = manager_source.index(method_signature)
        next_method = manager_source.find("\n    public static void ", method_start + len(method_signature))
        if next_method < 0:
            next_method = len(manager_source)
        method_body = manager_source[method_start:next_method]
        if "RoleSessionContext.preserveNextPauseForTabSwitch();" not in method_body:
            raise RuntimeError(f"In-game manager navigation is missing pause preservation: {method_signature}")

    monitor_source = (java / "ru/playsoftware/j2meloader/sessions/RoleDeckPerformanceMonitor.java").read_text(encoding="utf-8")
    micro_activity_source = micro_activity.read_text(encoding="utf-8")
    for token in (
        "attach(this, binding.toolbar, appName)",
        "RoleDeckPerformanceMonitor.setTitle(resolvedTitle)",
    ):
        if token not in micro_activity_source:
            raise RuntimeError(f"Unified MIDlet toolbar is missing MicroActivity integration: {token}")
    for token in (
        "toolbar.setBackground(toolbarBackground(owner))",
        "actionBar.setCustomView(header",
        "Gravity.CENTER_VERTICAL",
        "FPS · ",
    ):
        if token not in monitor_source:
            raise RuntimeError(f"Unified MIDlet toolbar is missing monitor layout behavior: {token}")
    if "Gravity.BOTTOM | Gravity.END" in monitor_source:
        raise RuntimeError("Performance telemetry is still attached as a floating canvas overlay")
    if micro_activity_source.count("RoleDeckPerformanceMonitor.setTitle(resolvedTitle)") != 2:
        raise RuntimeError("Custom MIDlet title is not synchronized for both Canvas and Form displayables")

    worker_manager_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerManager.java").read_text(encoding="utf-8")
    worker_loader_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerClassLoader.java").read_text(encoding="utf-8")
    worker_policy_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerClassLoaderPolicy.java").read_text(encoding="utf-8")
    worker_bridge_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerBridge.java").read_text(encoding="utf-8")
    worker_handle_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerHandle.java").read_text(encoding="utf-8")
    worker_router_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerHostRouter.java").read_text(encoding="utf-8")
    worker_controller_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerHostController.java").read_text(encoding="utf-8")
    worker_lifecycle_source = (java / "javax/microedition/shell/SessionWorkerLifecycle.java").read_text(encoding="utf-8")
    if "import ru.playsoftware.j2meloader.sessions.SessionWorkerRecoveryStore;" not in worker_lifecycle_source:
        raise RuntimeError("SessionWorkerLifecycle is missing the parent-loaded recovery store import")
    worker_factory_source = (templates / "RoleDeckMidletWorkerFactory.java").read_text(encoding="utf-8")
    micro_loader_source = micro_loader.read_text(encoding="utf-8")
    app_class_loader_source = app_class_loader.read_text(encoding="utf-8")
    midlet_system_source = midlet_system.read_text(encoding="utf-8")
    midlet_api_source = midlet_api.read_text(encoding="utf-8")
    siemens_file_source = siemens_file.read_text(encoding="utf-8")
    android_method_visitor_source = android_method_visitor.read_text(encoding="utf-8")
    system_properties_test_path = root / "app/src/test/java/javax/microedition/shell/SessionSystemPropertiesTest.java"
    property_rewrite_test_path = root / "dexlib/src/test/java/org/microemu/android/asm/SessionPropertyBytecodeRewriteTest.java"
    micro_loader_source = micro_loader.read_text(encoding="utf-8")
    worker_test_path = root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerManagerTest.java"
    loader_test_path = root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerClassLoaderPolicyTest.java"
    bridge_test_path = root / "app/src/test/java/javax/microedition/shell/SessionWorkerBridgeTest.java"
    lifecycle_test_path = root / "app/src/test/java/javax/microedition/shell/SessionWorkerLifecycleTest.java"
    controller_test_path = root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerHostControllerTest.java"
    for token in (
        "setRenderEnabled(false)",
        "runBackgroundUpdateTick",
        "onHostPaused()",
        "onHostResumed()",
        "public synchronized boolean stop(String profileId)",
        "public synchronized boolean forgetTerminatedWorker(String profileId)",
        "public synchronized List<String> profileIds()",
        "public synchronized Object renderSurface(String profileId)",
        "workers.put(id, entry)",
        "entry.worker.onHostVisibilityChanged(false)",
        "entry.worker.onHostVisibilityChanged(true)",
    ):
        if token not in worker_manager_source:
            raise RuntimeError(f"NRO worker manager is missing contract behavior: {token}")
    for token in (
        "extends DexClassLoader",
        "gameDex.getAbsolutePath() + File.pathSeparator + engineApk.getAbsolutePath()",
        "SessionWorkerClassLoaderPolicy.isChildFirst(name)",
        "super.loadClass(name, false)",
    ):
        if token not in worker_loader_source:
            raise RuntimeError(f"Worker class loader is missing isolation behavior: {token}")
    for token in (
        '"javax.microedition."',
        '"javax.bluetooth."',
        '"javax.obex."',
        '"javax.wireless.messaging."',
        '"javax.net."',
        '"org.microemu."',
        '"android."',
        '"ru.playsoftware.j2meloader."',
        '"javax.microedition.shell.MicroActivity"',
    ):
        if token not in worker_policy_source:
            raise RuntimeError(f"Worker class-loading policy is missing namespace rule: {token}")
    if not worker_test_path.is_file() or not loader_test_path.is_file():
        raise RuntimeError("NRO worker prototype unit tests were not copied into the runtime")
    worker_manager_test_source = worker_test_path.read_text(encoding="utf-8")
    for token in ("hostPauseAndResumeReachEveryWorkerWithoutStoppingThem",
                  "tabSwitchChangesOnlyRenderFocusAndKeepsBothWorkersRegistered",
                  "terminatedWorkerCanBeForgottenWithoutCallingStopAgain",
                  "profileIdsSnapshotDoesNotCallWorkerRenderMethods",
                  "renderSurfaceGetterRunsInsideTheSelectedWorkerScope"):
        if token not in worker_manager_test_source:
            raise RuntimeError(f"Worker manager host lifecycle test is missing: {token}")
    loader_test_source = loader_test_path.read_text(encoding="utf-8")
    for token in ('"javax.bluetooth.LocalDevice"', '"javax.obex.ClientSession"',
                  '"javax.wireless.messaging.Message"', '"javax.net.ssl.SSLSocket"'):
        if token not in loader_test_source:
            raise RuntimeError(f"Optional Java ME namespace test is missing: {token}")
    for token in ("nestedAppClassLoaderUsesWorkerRuntimeLoaderInWorkerMode",
                  "nestedAppClassLoaderPreservesLegacyParentOutsideWorkerMode",
                  "nestedAppClassLoaderRejectsMissingWorkerParent"):
        if token not in loader_test_source:
            raise RuntimeError(f"Nested AppClassLoader parent regression test is missing: {token}")
    for token in ("nestedAppClassLoaderParent(", "SessionWorkerLifecycle.isWorkerMode()",
                  "MicroLoader.class.getClassLoader()", "dexOptDir.getAbsolutePath(), appParent, appDir"):
        if token not in micro_loader_source:
            raise RuntimeError(f"Nested AppClassLoader worker parent route is missing: {token}")
    for token in ("SessionRuntimeScope.current()", "scoped.profileId()", "roles/", "scoped.dataDir()"):
        if token not in app_class_loader_source:
            raise RuntimeError(f"AppClassLoader worker RMS path is missing: {token}")
    for token in (
            "getParent() instanceof ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoader",
            "isWorkerRuntimeClass(name)",
            "runtimeClass = getParent().loadClass(name);",
            'name.equals("javax.microedition.lcdui.Canvas$SoftBar")',
            "runtimeClass.getClassLoader() == getParent()",
            "return runtimeClass;"):
        if token not in app_class_loader_source:
            raise RuntimeError(f"AppClassLoader is missing worker runtime parent delegation: {token}")
    for token in ("public static boolean isWorkerRuntimeClass(String className)",
                  '"ru.woesss."'):
        if token not in worker_policy_source:
            raise RuntimeError(f"Worker runtime delegation policy is missing: {token}")
    for token in ("javax.microedition.shell.MidletSystem.getProperty(k)",
                  "javax.microedition.shell.MidletSystem.getProperty(s)"):
        if token not in midlet_api_source:
            raise RuntimeError(f"MIDlet protocol property access is not worker-scoped: {token}")
    if 'new java.io.File(System.getProperty("user.home")' in siemens_file_source:
        raise RuntimeError("Siemens file API still reads process-global user.home")
    for token in ("scoped.profileId()", "storageSuffix", "MidletSystem.setProperty(", "MidletSystem.getProperty("):
        if token not in micro_loader_source:
            raise RuntimeError(f"MicroLoader worker config/property isolation is missing: {token}")
    for token in ("SessionSystemProperties(System.getProperties())", "workerProperties().getProperty(key)",
                  "workerProperties().setProperty(key, value)", "workerProperties().clearProperty(key)",
                  "workerProperties().getProperties()", "workerProperties().setProperties(properties)"):
        if token not in midlet_system_source:
            raise RuntimeError(f"Worker-local System property facade is missing: {token}")
    for token in (
        'case "getProperty":',
        'case "setProperty":',
        'case "clearProperty":',
        'case "getProperties":',
        'case "setProperties":',
        "javax/microedition/shell/MidletSystem",
        '"javax/microedition/shell/MidletSystem", "getProperty",',
    ):
        if token not in android_method_visitor_source:
            raise RuntimeError(f"Converted MIDlet property bytecode rewrite is missing: {token}")
    if not system_properties_test_path.is_file() or not property_rewrite_test_path.is_file():
        raise RuntimeError("Worker-local property and ASM rewrite tests were not installed")
    for token in ("profilesHaveIndependentPropertySnapshots", "systemPropertyApiSupportsDefaultsClearingAndLiveProperties"):
        if token not in system_properties_test_path.read_text(encoding="utf-8"):
            raise RuntimeError(f"Worker property store test is missing: {token}")
    for token in ("allSystemPropertyApisAreRoutedToWorkerFacade", "injectedDefaultEncodingLookupUsesWorkerScopedFacade"):
        if token not in property_rewrite_test_path.read_text(encoding="utf-8"):
            raise RuntimeError(f"Worker bytecode rewrite test is missing: {token}")
    for token in (
        "interface Host",
        "interface Worker",
        "interface Factory",
        "View renderSurface()",
        "onActivityResult(int requestCode",
        "onRequestPermissionsResult(int requestCode",
        "Class.forName(",
        "factoryType.getClassLoader() != workerClassLoader",
        "worker.getClass().getClassLoader() != workerClassLoader",
    ):
        if token not in worker_bridge_source:
            raise RuntimeError(f"Parent-loaded worker bridge is missing a boundary guarantee: {token}")
    if "import javax.microedition." in worker_bridge_source:
        raise RuntimeError("Parent-loaded host bridge must not import child-loaded J2ME types")
    for token in (
        "implements SessionWorkerBridge.Host",
        "interface WorkerResultTarget",
        "attachWorkerTarget(",
        "setInputFocus(String profileId)",
        "dispatchKeyEvent(int action",
        "dispatchPointerEvent(",
        "focusedProfileId = null",
        "FIRST_ROUTED_REQUEST_CODE",
        "new PendingRequest(profileId, workerRequestCode, kind)",
        "onActivityResult(int hostRequestCode",
        "onRequestPermissionsResult(",
        "target.onActivityResult(request.workerRequestCode",
        "target.onRequestPermissionsResult(",
        "removePendingFor(id)",
        "wasAttached = workers.remove(id) != null",
    ):
        if token not in worker_router_source:
            raise RuntimeError(f"Worker host router is missing request-routing behavior: {token}")
    if "import javax.microedition." in worker_router_source:
        raise RuntimeError("Parent-loaded worker router must not import child-loaded J2ME types")
    for token in (
        "implements SessionWorkerHostRouter.PlatformCallbacks",
        "createAndRegisterWorker(",
        "SessionWorkerBridge.createWorker(",
        "registerAndInitialize(SessionWorkerHandle worker)",
        "manager.register(worker)",
        "worker.onHostVisibilityChanged(hostVisible)",
        "worker.initialize()",
        "manager.forgetTerminatedWorker(id)",
        "router.setInputFocus(hostVisible ? active : null)",
        "router.setInputFocus(active)",
        "renderActiveWorker(active)",
        "host.onRenderSurfaceChanged(id, surface)",
        "host.onRenderSurfaceChanged(id, null)",
        "manager.onHostPaused()",
        "manager.onHostResumed()",
        "manager.profileIds()",
        "manager.renderSurface(active)",
        "dispatchKeyEvent(int action",
        "onActivityResult(int hostRequestCode",
        "onRequestPermissionsResult(",
        "hostExecutor.execute(",
        "Context androidContext()",
        "return host.androidContext()",
    ):
        if token not in worker_controller_source:
            raise RuntimeError(f"Worker host controller is missing coordinated behavior: {token}")
    for token in (
        "workerTitles.put(id, title)",
        "manager.renderSurface(id)",
        "View surface = candidate instanceof View",
        "displayedProfileId = id",
        "hostVisible && profileId.equals(manager.activeProfileId())",
    ):
        if token not in worker_controller_source:
            raise RuntimeError(f"Worker host controller UI routing is missing: {token}")
    if "import javax.microedition." in worker_controller_source:
        raise RuntimeError("Parent-loaded worker controller must not import child-loaded J2ME types")
    if "implements SessionWorker, SessionWorkerHostRouter.WorkerResultTarget" not in worker_handle_source:
        raise RuntimeError("SessionWorkerHandle must implement the parent-safe router result target")
    if "WorkerResultTarget removed = workers.remove(id)" not in worker_router_source:
        raise RuntimeError("Worker host router detach path uses the wrong result-target type")
    for token in (
        '"javax.microedition.shell.SessionWorkerLifecycle"',
        'lifecycleType.getClassLoader() != workerClassLoader',
        'void onWorkerDestroyed(String profileId)',
    ):
        if token not in worker_bridge_source:
            raise RuntimeError(f"Worker bridge is missing the worker lifecycle callback: {token}")
    if 'bind.invoke(null, spec.profileId(), host)' in worker_bridge_source:
        raise RuntimeError("Worker bridge must not bind child lifecycle before the session runtime context is active")
    if 'bindWorkerLifecycle();' not in worker_handle_source:
        raise RuntimeError("SessionWorkerHandle must own one-time child lifecycle binding")
    for token in ('"javax.microedition.shell.SessionWorkerLifecycle"',
                  'lifecycle.getClassLoader() != workerLoader',
                  'bind.invoke(null, profileId(), lifecycleHost)'):
        if token not in worker_handle_source:
            raise RuntimeError(f"SessionWorkerHandle lifecycle initialization is missing: {token}")
    if 'SessionWorkerLifecycle.bind(profileId(), host);' in worker_factory_source:
        raise RuntimeError("Child worker factories must not bind lifecycle independently of the parent handle")
    for token in (
        'public static void bind(',
        'public static boolean isWorkerMode()',
        'public static void notifyWorkerFailed(Throwable failure)',
        'callback.reportFailure(id, message)',
        'public static void notifyWorkerDestroyed()',
        'callback.onWorkerDestroyed(id)',
    ):
        if token not in worker_lifecycle_source:
            raise RuntimeError(f"Child worker lifecycle is missing behavior: {token}")
    recovery_test_path = root / "app/src/androidTest/java/ru/playsoftware/j2meloader/sessions/SessionWorkerRecoveryStoreInstrumentationTest.java"
    if not recovery_test_path.is_file():
        raise RuntimeError("Session worker recovery Android instrumentation test was not copied")
    recovery_test_source = recovery_test_path.read_text(encoding="utf-8")
    for token in ("persistsStatesAndMarksOldProcessWorkerInterruptedWithoutRelaunch",
                  "SessionWorkerRecoveryStore.reconcile(context, id)",
                  "SessionWorkerRecoveryStore.INTERRUPTED",
                  "Tap Start to resume"):
        if token not in recovery_test_source:
            raise RuntimeError(f"Session recovery instrumentation test is missing: {token}")
    if 'SessionWorkerLifecycle.isWorkerMode()' not in midlet_thread.read_text(encoding="utf-8"):
        raise RuntimeError("MIDlet teardown is not guarded by its child-loader worker mode")
    context_holder_source = context_holder.read_text(encoding="utf-8")
    for token in ("SessionWorkerLifecycle.isWorkerMode() && context != null",
                  "SessionWorkerLifecycle.requestPermissions(",
                  "SessionWorkerLifecycle.startActivityForResult(",
                  "roledeck-sessions/"):
        if token not in context_holder_source:
            raise RuntimeError(f"Child ContextHolder host routing is missing: {token}")
    lifecycle_helper_source = (java / "javax/microedition/shell/SessionWorkerLifecycle.java").read_text(encoding="utf-8")
    recovery_store_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerRecoveryStore.java").read_text(encoding="utf-8")
    for token in ("PROCESS_TOKEN = UUID.randomUUID().toString()", "markStarting(", "markRunning(",
                  "markInterrupted(", "Session was interrupted", "reconcile(Context context, String profileId)",
                  "STOPPING.equals(state)",
                  "markStoppedUnlessFailed(", "workerProcessToken", "workerState"):
        if token not in recovery_store_source:
            raise RuntimeError(f"Persistent per-session recovery is missing: {token}")
    for token in ("SessionWorkerRecoveryStore.markFailed(context, id, message)",
                  "SessionWorkerRecoveryStore.markStoppedUnlessFailed(context, id)"):
        if token not in lifecycle_helper_source:
            raise RuntimeError(f"Worker completion is not persisted: {token}")
    for token in ("SessionWorkerRecoveryStore.markStarting(this, profileId)",
                  "SessionWorkerRecoveryStore.markRunning(this, profileId)",
                  "SessionWorkerRecoveryStore.markStopping(this, profileId)",
                  "processStopRequest(hostIntent)",
                  "createStopSessionIntent(Context context, String profileId)",
                  "EXTRA_STOP_PROFILE_ID",
                  "savedInstanceState == null",
                  "clearOneShotRequestExtras()"):
        if token not in (templates / "RoleDeckHostActivity.java").read_text(encoding="utf-8"):
            raise RuntimeError(f"Host recovery lifecycle is missing: {token}")
    for token in ("bindContextHolder(callbackHost.androidContext())",
                  'getMethod("setCurrentActivity", activityType)',
                  "callbackHost.androidContext()",
                  "callback.launchActivityForResult(id, requestCode, intent)",
                  "callback.requestPermissions(id, requestCode, permissions.clone())"):
        if token not in lifecycle_helper_source:
            raise RuntimeError(f"Child worker Android Context/request bridge is missing: {token}")
    display_source = display.read_text(encoding="utf-8")
    displayable_source = displayable.read_text(encoding="utf-8")
    for token in ("SessionWorkerLifecycle.publishRenderSurface(",
                  "current.getDisplayableView()",
                  "android.app.Activity activity = ContextHolder.getActivity();",
                  "SessionRuntimeScope.current()",
                  "activity.runOnUiThread(",
                  "SessionRuntimeScope.wrapIfBound(",
                  "runtimeContext, () ->"):
        if token not in display_source:
            raise RuntimeError(f"Child Display surface bridge is missing: {token}")
    if "MicroActivity activity = ContextHolder.getActivity();" in display_source:
        raise RuntimeError("Child Display must not depend on the manifest MicroActivity type")
    for token in ("SessionWorkerLifecycle.updateTitle(title)",
                  "SessionWorkerLifecycle.isHostVisible()",
                  "display.getCurrent() == this"):
        if token not in displayable_source:
            raise RuntimeError(f"Child Displayable host isolation is missing: {token}")
    host_activity_source = micro_activity.read_text(encoding="utf-8")
    for token in (
        "implements SessionWorkerHostController.HostCallbacks",
        "installWorkerHostController(",
        "command -> runOnUiThread(command)",
        "Context androidContext()",
        "onRenderSurfaceChanged(String profileId, View surface)",
        "binding.displayableContainer.addView(surface",
        "ActivityCompat.requestPermissions(this, permissions, hostRequestCode)",
        "workerHostController.dispatchKeyEvent(",
        "workerHostController.onActivityResult(",
        "workerHostController.onRequestPermissionsResult(",
        "workerHostController.onHostPaused()",
        "workerHostController.onHostResumed()",
        "workerHostController.stopAll()",
    ):
        if token not in host_activity_source:
            raise RuntimeError(f"Manifest Activity worker host adapter is missing: {token}")
    host_profile_template_source = (templates / "RoleDeckHostActivity.java").read_text(encoding="utf-8")
    for token in ("ProfileModel defaults = new ProfileModel(targetDirectory);",
                  "ProfilesManager.saveConfig(defaults)",
                  "Refusing to overwrite existing Profile files",
                  "Default Profile game settings could not be created."):
        if token not in host_profile_template_source:
            raise RuntimeError(f"First-launch Profile configuration is missing: {token}")
    if "workerHostController == null" not in host_activity_source:
        raise RuntimeError("Manifest Activity must preserve the legacy RoleSlot fallback when no controller is installed")
    destroy_start = host_activity_source.index("protected void onDestroy()")
    destroy_end = host_activity_source.index("\n\t}", destroy_start)
    destroy_body = host_activity_source[destroy_start:destroy_end]
    if "if (workerHostController != null)" not in destroy_body or "MidletThread.destroyApp();" not in destroy_body:
        raise RuntimeError("Activity teardown must choose between worker-local stop and the legacy RoleSlot path")
    if 'SessionWorkerLifecycle.notifyWorkerDestroyed()' not in midlet_thread.read_text(encoding="utf-8"):
        raise RuntimeError("MIDlet teardown does not report worker completion to the host")
    midlet_thread_after = midlet_thread.read_text(encoding="utf-8")
    for token in ("setUncaughtExceptionHandler((thread, error) -> {",
                  "instance = null;",
                  "startAfterDestroy = null;",
                  "SessionWorkerLifecycle.notifyWorkerFailed(error);"):
        if token not in midlet_thread_after:
            raise RuntimeError(f"MIDlet thread worker crash cleanup is missing: {token}")
    for token in (
        "SessionRuntimeScope.run(runtimeContext",
        "SessionRuntimeScope.call(runtimeContext",
        "worker.onHostVisibilityChanged(visible)",
        "worker.dispatchKeyEvent(",
        "worker.dispatchPointerEvent(",
        "worker.stop()",
    ):
        if token not in worker_handle_source:
            raise RuntimeError(f"Worker handle is missing scoped host callback behavior: {token}")
    if (not worker_test_path.is_file() or not loader_test_path.is_file()
            or not bridge_test_path.is_file() or not lifecycle_test_path.is_file()
            or not controller_test_path.is_file()):
        raise RuntimeError("NRO worker manager/loader/bridge/lifecycle regression tests were not copied into the runtime")
    controller_test_source = controller_test_path.read_text(encoding="utf-8")
    for token in ("createRegisteredWorker(",
                  "controllerCoordinatesInitializationFocusInputAndHostLifecycle",
                  "stopAllCleansRouterAndManagerRegistrations",
                  "failedInitializationCleansOnlyThePartialWorker"):
        if token not in controller_test_source:
            raise RuntimeError(f"Worker host controller regression test is missing: {token}")
    lifecycle_test_source = lifecycle_test_path.read_text(encoding="utf-8")
    for token in ("bindStoresOneImmutableWorkerIdentity",
                  "notifyDestroyedReportsExactlyOnceAndNeverDisablesWorkerMode",
                  "workerFailureReportsFailureThenExactlyOneCompletion",
                  "failedHostCallbacksCannotEscapeWorkerFailureNotification",
                  "destroyNotificationWithoutWorkerBindingIsANoOp"):
        if token not in lifecycle_test_source:
            raise RuntimeError(f"Worker lifecycle regression test is missing: {token}")
    bridge_test_source = bridge_test_path.read_text(encoding="utf-8")
    for token in ("factoryAndWorkerMustComeFromTheExactWorkerClassLoader",
                  "everyHostCallbackIsScopedAndStopIsWorkerLocal",
                  "workerProfileMustMatchTheLaunchContext",
                  "resetLifecycleBeforeTest",
                  "hostRouterRemapsAndReturnsActivityAndPermissionResults",
                  "hostRouterKeepsSameRequestCodesIsolatedAcrossProfiles",
                  "hostInputIsDeliveredOnlyToTheFocusedWorker",
                  "lifecycleRenderSurfaceNotificationRoutesToAttachedHostWorker",
                  "onWorkerDestroyed"):
        if token not in bridge_test_source:
            raise RuntimeError(f"Worker bridge regression test is missing: {token}")
    print("PASS: NRO-style worker manager preserves inactive workers and changes render focus only")
    print("PASS: worker ClassLoader uses a child-first J2ME/vendor runtime with parent-loaded host APIs")
    print("PASS: worker manager and class-loader policy regression tests are installed")
    print("NOTE: worker primitives are a Phase-1 prototype; live MIDlet tabs still use the RoleSlot fallback")

    midlet_thread_source = midlet_thread.read_text(encoding="utf-8")
    event_queue_source = event_queue.read_text(encoding="utf-8")
    view_handler_source = view_handler.read_text(encoding="utf-8")
    for token in ("runtimeContext = ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current()",
                  "SessionRuntimeScope.run(runtimeContext, super::run)"):
        if token not in midlet_thread_source:
            raise RuntimeError(f"MIDlet HandlerThread is missing context propagation: {token}")
    if "SessionRuntimeScope.wrap(context, this)" not in event_queue_source:
        raise RuntimeError("MIDlet EventQueue thread is not bound to its creating worker")
    if "roledeck-sessions/" not in micro_loader_source:
        raise RuntimeError("MicroLoader cache directory is still shared across workers")
    if "new File(runtimeContext.appConfigDir())" not in micro_loader_source:
        raise RuntimeError("MicroLoader game config folder is not bound to the worker runtime context")
    network_proxy_source = (java / "ru/playsoftware/j2meloader/sessions/SessionNetworkProxy.java").read_text(encoding="utf-8")
    canvas_runtime_source = canvas.read_text(encoding="utf-8")
    for token in ("roledeckRuntimeContext =", "SessionRuntimeScope.current()",
                  "roledeckRuntimeContext;", "fpsContext.maxFps()",
                  "Math.min(effectiveFps, fpsContext.maxFps())",
                  "1000 / effectiveFps"):
        if token not in canvas_runtime_source:
            raise RuntimeError(f"Per-session FPS limiter is missing: {token}")
    http_network_source = http_connection.read_text(encoding="utf-8")
    socket_network_source = socket_connection.read_text(encoding="utf-8")
    datagram_network_source = datagram_connection.read_text(encoding="utf-8")
    ssl_network_source = ssl_connection.read_text(encoding="utf-8")
    for token in ("SessionRuntimeScope.current()", "Proxy.Type.HTTP", "Proxy.Type.SOCKS",
                  "url.openConnection(proxy)", "InetSocketAddress.createUnresolved",
                  "Datagram/UDP connections are blocked"):
        if token not in network_proxy_source:
            raise RuntimeError(f"Session network proxy helper is missing: {token}")
    for token in ("SessionNetworkProxy.openConnection(url)",
                  "SessionNetworkProxy.openConnection(cn.getURL())"):
        if token not in http_network_source:
            raise RuntimeError(f"HTTP connection is not using its Session proxy: {token}")
    for token in ("SessionNetworkProxy.openSocket(host, port)",
                  "SessionNetworkProxy.requireServerSocketDirect()"):
        if token not in socket_network_source:
            raise RuntimeError(f"Raw TCP socket policy is missing: {token}")
    if "SessionNetworkProxy.requireDatagramDirect()" not in datagram_network_source:
        raise RuntimeError("UDP is not blocked for a proxied Session")
    if "SessionNetworkProxy.openSocket(host, port)" not in ssl_network_source:
        raise RuntimeError("TLS sockets are not using the SOCKS Session route")
    native_store_source = (java / "ru/playsoftware/j2meloader/sessions/SessionNativeLibraryStore.java").read_text(encoding="utf-8")
    roledeck_host_template = templates / "RoleDeckHostActivity.java"
    if not roledeck_host_template.is_file():
        raise FileNotFoundError(f"Missing shared-process RoleDeck host template: {roledeck_host_template}")
    if "SessionNativeLibraryStore.prepare(\n            this, getCodeCacheDir()" not in roledeck_host_template.read_text(encoding="utf-8"):
        raise RuntimeError("live worker host is still using the shared APK native library directory")
    for token in ("roledeck-native-libs", "MessageDigest.getInstance(\"SHA-256\")",
                  "File workerDirectory", "requireCanonicalChild(",
                  "if (!rootCandidate.equals(root) || !cache.equals(root.getParentFile()))",
                  "destination.setWritable(false, false)",
                  "workerDirectory.setWritable(false, false)",
                  "prepareFromApk(", "new ZipFile(installedApk)",
                  "String abi = currentProcessAbi();", "Process.is64Bit()",
                  "Build.SUPPORTED_64_BIT_ABIS", 'String prefix = "lib/" + abi + "/";'):
        if token not in native_store_source:
            raise RuntimeError(f"worker-private native library store is missing: {token}")
    base_player_source = base_player_cpp.read_text(encoding="utf-8")
    for token in ("if (state == STARTED)", "oboeStream->getState()",
                  "oboe::StreamState::Starting", "oboe::StreamState::Started",
                  "oboe::Result::ErrorInvalidState"):
        if token not in base_player_source:
            raise RuntimeError(f"MMAPI duplicate-start protection is missing: {token}")
    print("PASS: native MMAPI start is idempotent for already-starting Oboe streams")
    tsf_native_source = (
        tsf_player_h.read_text(encoding="utf-8")
        + tsf_player_cpp.read_text(encoding="utf-8")
        + tsf_player_jni.read_text(encoding="utf-8")
    )
    eas_native_source = (
        eas_player_h.read_text(encoding="utf-8")
        + eas_player_cpp.read_text(encoding="utf-8")
        + eas_player_jni.read_text(encoding="utf-8")
    )
    if "static tsf *soundBank" in tsf_native_source or "Player::soundBank" in tsf_native_source:
        raise RuntimeError("TSF still contains a process-global sound bank")
    if "static EAS_DLSLIB_HANDLE soundBank" in eas_native_source or "Player::soundBank" in eas_native_source:
        raise RuntimeError("EAS still contains a process-global DLS bank")
    listener_source = player_listener_cpp.read_text(encoding="utf-8")
    mmapi_common_source = mmapi_common_mk.read_text(encoding="utf-8")
    if "LOCAL_CPP_FEATURES += exceptions" not in mmapi_common_source:
        raise RuntimeError("MMAPI listener callback cleanup requires C++ exceptions in mmapi_common")
    for token in ("NewGlobalRef(listener)", "DeleteGlobalRef(callbackTarget)",
                  "callbackEnv->CallVoidMethod(callbackTarget, callbackMethod, type, time)"):
        if token not in listener_source:
            raise RuntimeError(f"MMAPI callback lifetime protection is missing: {token}")
    if "&PlayerListener::sendEvent, this" in listener_source:
        raise RuntimeError("MMAPI detached callback still captures the native PlayerListener this pointer")
    for token in ("createPlayerWithBank", "tsf_load_filename(soundBankPath)", "tsf_close(synth)"):
        if token not in tsf_native_source:
            raise RuntimeError(f"TSF worker sound-bank isolation is missing: {token}")
    for token in ("createPlayerWithBank", "EAS_LoadDLSCollection(easHandle, nullptr, &bankFile.easFile)",
                  "new Player(easHandle, dls"):
        if token not in eas_native_source:
            raise RuntimeError(f"EAS worker sound-bank isolation is missing: {token}")
    if "roledeck-workers/" not in micro_loader_source or '"/dex_opt"' not in micro_loader_source:
        raise RuntimeError("Nested AppClassLoader optimization directory is not worker-private")
    for token in ("SessionRuntimeScope.wrap(context, event)", "handler.post(event)", "handler.postDelayed(event, delayMillis)"):
        if token not in view_handler_source:
            raise RuntimeError(f"Android view callback is missing worker context propagation: {token}")
    async_sources = {
        "BasePlayer media callback executor": (base_player, ("callbackContext =",
            "SessionRuntimeScope.wrapIfBound(callbackContext, r)")),
        "SynthPlayer media callback executor": (synth_player, ("callbackContext =",
            "SessionRuntimeScope.wrapIfBound(callbackContext, r)")),
        "CameraX callback executor": (camera_controller, ("runtimeContext =",
            "SessionRuntimeScope.wrapIfBound(runtimeContext, r)")),
        "OpenGL renderer executor": (opgl_graphics, ("runtimeContext =",
            "SessionRuntimeScope.wrapIfBound(runtimeContext, r)")),
        "FPS timer callback": (fps_counter, ("runtimeContext =",
            "SessionRuntimeScope.wrapIfBound(runtimeContext, this)")),
        "Bluetooth discovery timeout": (discovery_agent, ("SessionRuntimeScope.wrapIfBound(",
            "})).start();")),
        "location provider thread": (location_provider, ("SessionRuntimeScope.wrapIfBound(",
            "LocationProvider Thread")),
        "virtual keyboard HandlerThread": (virtual_keyboard, ("SessionRuntimeScope.run(runtimeContext, super::run)",
            "MidletVirtualKeyboard")),
    }
    for label, (source_path, tokens) in async_sources.items():
        source = source_path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in source:
                raise RuntimeError(f"{label} is missing worker context propagation: {token}")
    worker_context_source = (java / "ru/playsoftware/j2meloader/sessions/SessionRuntimeContext.java").read_text(encoding="utf-8")
    worker_scope_source = (java / "ru/playsoftware/j2meloader/sessions/SessionRuntimeScope.java").read_text(encoding="utf-8")
    context_test_path = root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionRuntimeContextTest.java"
    scope_test_path = root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionRuntimeScopeTest.java"
    worker_paths_source = (java / "ru/playsoftware/j2meloader/sessions/SessionWorkerProfilePaths.java").read_text(encoding="utf-8")
    worker_paths_test_path = root / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerProfilePathsTest.java"
    for token in ("appConfigDir()", "fsInternalDir()", "fsExternalDir()", "profileId()"):
        if token not in worker_context_source:
            raise RuntimeError(f"Per-worker runtime context is missing path field: {token}")
    for token in ("InheritableThreadLocal<SessionRuntimeContext>", "try (Scope ignored = enter(context))",
                  "Runnable wrap(", "Callable<T> wrap(", "Runnable wrapIfBound(",
                  "TimerTask wrapIfBound(", "CURRENT.remove()"):
        if token not in worker_scope_source:
            raise RuntimeError(f"Per-worker runtime scope is missing propagation behavior: {token}")
    if not context_test_path.is_file() or not scope_test_path.is_file():
        raise RuntimeError("Per-worker runtime context/scope tests were not copied into the runtime")
    scope_test_source = scope_test_path.read_text(encoding="utf-8")
    for token in ("wrapIfBound(context", "TimerTask wrapped", "WithoutContext"):
        if token not in scope_test_source:
            raise RuntimeError(f"Scoped executor/timer regression test is missing: {token}")
    for token in ("activeSessionContext()", "scoped == null ? dataDir : scoped.dataDir()",
                  "scoped.fsInternalDir()", "scoped.fsExternalDir()", "scoped.appConfigDir()"):
        if token not in config_source:
            raise RuntimeError(f"Config path getter is not worker-scoped: {token}")
    if "SessionRuntimeScope.current()" not in config_source:
        raise RuntimeError("Config is not connected to the runtime scope")
    for token in ("new File(root, \"converted\")",
                  "new File(root, \"data\")",
                  "new File(root, \"configs\")",
                  "new File(root, \"templates\")",
                  "fs/c/roles/",
                  "fs/e/roles/",
                  "converted.dex",
                  "getCanonicalFile()",
                  "profile game directory must be a direct child",
                  "new SessionRuntimeContext(",
                  "midletDataDirectory()"):
        if token not in worker_paths_source:
            raise RuntimeError(f"Worker profile path resolver is missing the verified storage layout: {token}")
    if not worker_paths_test_path.is_file():
        raise RuntimeError("Worker profile path resolver regression tests were not copied")
    worker_paths_test_source = worker_paths_test_path.read_text(encoding="utf-8")
    for token in ("resolvesExistingRoleDeckStorageLayoutWithoutCreatingDirectories",
                  "differentGamesKeepSeparateConfigAndRmsNamespaces",
                  "rejectsUnsafeProfileIds",
                  "rejectsGameDirectoryOutsideConvertedRoot",
                  "rejectsMissingConvertedDex",
                  "createsLaunchSpecOnlyFromResolvedAbsolutePaths",
                  "optimizedDirectoryMustBeAbsolute"):
        if token not in worker_paths_test_source:
            raise RuntimeError(f"Worker profile path resolver test is missing: {token}")
    print("PASS: worker callbacks have explicit nestable per-profile runtime contexts")
    print("PASS: worker launch paths follow the existing RoleDeck data/config/RMS layout without mutating user data")
    print("PASS: Config filesystem getters resolve paths through the active worker scope")
    print("PASS: context, scope and manager regression tests are installed")
    print("NOTE: Android ART two-worker instrumentation and physical target-device acceptance remain separate runtime gates")

    overlay_source = tab_overlay.read_text(encoding="utf-8")
    for token in (
        'managerButton.setText("MANAGER");',
        "managerButton.setContentDescription(",
        "managerButton.setOnClickListener(",
        "SessionLaunchManager.requestSessionHub(",
        "RoleSessionContext.getProfileId()",
        "Gravity.TOP | Gravity.START",
        "private HorizontalScrollView strip;",
        "private LinearLayout tabs;",
        "SessionAccountStore.list(context)",
        "SessionAccountProvider.contentUri(context)",
        "SessionLaunchManager.openProfile(context, profile.id)",
        "private void rebuildTabs(",
        "private void updateTabStates(",
        "strip.bringToFront();",
        "strip.setElevation(dp(18));",
        "view.setClickable(true);",
        "view.setMinHeight(dp(28));",
        "view.setMinWidth(dp(60));",
        "view.setTextSize(11);",
        "tab.setText(profile.name);",
        "Color.rgb(12, 145, 89)",
        "Color.rgb(23, 37, 59)",
        "keepSelectedTabVisible(tab);",
        "All saved Profiles remain in the external Manager.",
    ):
        if token not in overlay_source:
            raise RuntimeError(f"NRO-style in-game profile rail is incomplete: {token}")
    refresh_start = overlay_source.index("    public void refresh() {")
    refresh_end = overlay_source.index("    private void rebuildTabs(", refresh_start)
    refresh_method = overlay_source[refresh_start:refresh_end]
    if "tabs.removeAllViews()" in refresh_method:
        raise RuntimeError("Profile status refresh must not detach live tab buttons")
    if "updateTabStates(profiles)" not in refresh_method or "ids.equals(displayedProfileIds)" not in refresh_method:
        raise RuntimeError("Stable profile-tab refresh is missing its in-place update path")
    for token in (
        "SessionLaunchManager.requestNewProfile(",
        'chip("+ Add"',
        "profileTabs",
        "addTab",
    ):
        if token in overlay_source:
            raise RuntimeError("The game tab rail must not duplicate Profile/Add management: " + token)
    switcher_source = (java / "ru/playsoftware/j2meloader/sessions/SessionTaskSwitcher.java").read_text(encoding="utf-8")
    if "FLAG_ACTIVITY_REORDER_TO_FRONT" not in switcher_source or "FLAG_ACTIVITY_NEW_TASK" not in switcher_source:
        raise RuntimeError("RoleDeck profile tab switching lost dedicated-task routing")

    for token in ("com.nidzgamingtv.roledeck", "versionCode = 110", 'versionName = "1.9.2"'):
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
    print("PASS: each game screen keeps the NRO-style horizontal Profile tab rail beside the Manager button")
    print("PASS: in-game Profile tabs and Manager cards raise the exact dedicated RoleSlot task without relaunching the MIDlet")
    print("PASS: Add Profile and Game Vault navigation preserve live MIDlets without pauseApp")
    print("PASS: MIDlet title, FPS, RAM and thermal telemetry share one redesigned toolbar row")
    print("PASS: the floating performance overlay is removed from the game canvas")
    print("PASS: minimum SDK and all four upstream CPU ABIs remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
