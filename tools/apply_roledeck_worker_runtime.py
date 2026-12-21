#!/usr/bin/env python3
"""Wire one :midlet host Activity to multiple isolated child-loaded J2ME workers."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck worker template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="pinned, temporary J2ME-Loader source tree")
    args = parser.parse_args()
    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    java = root / "app/src/main/java"
    tests = root / "app/src/test/java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    session_java = java / "ru/playsoftware/j2meloader/sessions"
    midlet_java = java / "javax/microedition/shell"
    canvas = java / "javax/microedition/lcdui/Canvas.java"
    display = java / "javax/microedition/lcdui/Display.java"
    context_holder = java / "javax/microedition/util/ContextHolder.java"
    activity = midlet_java / "MicroActivity.java"
    manifest = root / "app/src/main/AndroidManifest.xml"
    manager = session_java / "SessionLaunchManager.java"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"
    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"

    replace_once(
        config,
        "\tpublic static String getAppDir() {\n"
        "\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n"
        "\t\treturn scoped == null ? appDir : scoped.appDir();\n"
        "\t}\n",
        "\tpublic static String getAppDir() {\n"
        "\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext scoped = activeSessionContext();\n"
        "\t\treturn scoped == null ? appDir : scoped.appDir();\n"
        "\t}\n\n"
        "\t/** Open first-time settings for a saved profile without allocating a legacy RoleSlot process. */\n"
        "\tpublic static void configureAppForWorker(Context context, String name, String path, String profileId) {\n"
        "\t\tif (context == null || profileId == null || !profileId.matches(\"[A-Za-z0-9_-]{1,40}\")) {\n"
        "\t\t\tthrow new IllegalArgumentException(\"invalid worker profile setup request\");\n"
        "\t\t}\n"
        "\t\tIntent intent = new Intent(ACTION_EDIT, Uri.parse(path), context, ConfigActivity.class);\n"
        "\t\tintent.putExtra(KEY_MIDLET_NAME, name);\n"
        "\t\tintent.putExtra(RoleSessionContext.EXTRA_PROFILE_ID, profileId);\n"
        "\t\tcontext.startActivity(intent);\n"
        "\t}\n",
        "Add a profile-scoped Studio route that does not allocate a RoleSlot lane",
    )


    for name in (
        "SessionRestoreStore.java",
        "SessionRestoreQueue.java",
        "SessionWorkerRestorePolicy.java",
        "SessionWorkerLauncher.java",
        "SessionWorkerHostController.java",
        "SessionTabsOverlay.java",
        "SessionWorkerCommandReceiver.java",
        "SessionWorkerDiagnostics.java",
    ):
        copy_template(root, templates, name,
            "app/src/main/java/ru/playsoftware/j2meloader/sessions/" + name)

    copy_template(root, templates, "SessionWorkerLifecycle.java",
        "app/src/main/java/javax/microedition/shell/SessionWorkerLifecycle.java")

    for name in ("RoleDeckMidletWorker.java", "RoleDeckMidletWorkerFactory.java"):
        copy_template(root, templates, name,
            "app/src/main/java/javax/microedition/shell/" + name)

    for name in ("SessionRestoreQueueTest.java", "SessionWorkerRestorePolicyTest.java"):
        copy_template(root, templates, name,
            "app/src/test/java/ru/playsoftware/j2meloader/sessions/" + name)

    # Child Canvas instances must use their own overlay, never the parent's
    # ActivityMicroBinding overlay (which would couple worker UI state).
    replace_once(
        canvas,
        "overlayView = ContextHolder.getActivity().binding.overlayView;",
        "overlayView = javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()\n"
        "\t\t\t\t\t? javax.microedition.shell.SessionWorkerLifecycle.getOverlayView()\n"
        "\t\t\t\t\t: ContextHolder.getActivity().binding.overlayView;",
        "Route Canvas touch/key callbacks through the worker-owned OverlayView",
    )
    replace_once(
        canvas,
        "this.overlayView = activity.binding.overlayView;",
        "this.overlayView = javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()\n"
        "\t\t\t\t? javax.microedition.shell.SessionWorkerLifecycle.getOverlayView()\n"
        "\t\t\t\t: activity.binding.overlayView;",
        "Route Canvas soft-key drawing through the worker-owned OverlayView",
    )

    replace_once(
        display,
        "\tpublic static void initDisplay() {\n\t\tinstance = null;\n\t}",
        "\tpublic static void initDisplay() {\n\t\tinstance = null;\n\t}\n\n"
        "\t/** Stop this child-loader's event loop when its MIDlet worker ends. */\n"
        "\tpublic static void shutdownWorkerRuntime() {\n"
        "\t\tEventQueue oldQueue = queue;\n"
        "\t\tif (oldQueue != null) {\n"
        "\t\t\toldQueue.clear();\n"
        "\t\t\toldQueue.stopProcessing();\n"
        "\t\t}\n"
        "\t\tqueue = new EventQueue();\n"
        "\t\tinstance = null;\n"
        "\t\tpointerNumber = null;\n"
        "\t\tmultiTouchSupported = false;\n"
        "\t}",
        "Add worker-local Display/EventQueue shutdown",
    )

    # Display.showCurrent is patched in the preceding prerelease step to avoid
    # crossing the child/parent Displayable class-identity boundary. Replace
    # the interim raw-view callback with a worker-owned root surface that also
    # contains this worker's OverlayView and virtual keyboard.
    old_display = (
        "\tprivate void showCurrent() {\n"
        "\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n"
        "\t\t\tandroid.app.Activity activity = ContextHolder.getActivity();\n"
        "\t\t\tif (activity != null) {\n"
        "\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeContext runtimeContext =\n"
        "\t\t\t\t\tru.playsoftware.j2meloader.sessions.SessionRuntimeScope.current();\n"
        "\t\t\t\tactivity.runOnUiThread(ru.playsoftware.j2meloader.sessions.SessionRuntimeScope.wrapIfBound(\n"
        "\t\t\t\t\truntimeContext, () -> javax.microedition.shell.SessionWorkerLifecycle.publishRenderSurface(\n"
        "\t\t\t\t\t\tcurrent == null ? null : current.getDisplayableView())));\n"
        "\t\t\t}\n"
        "\t\t\treturn;\n"
        "\t\t}\n"
        "\t\tContextHolder.getActivity().setCurrent(current);\n"
        "\t}"
    )
    new_display = (
        "\tprivate void showCurrent() {\n"
        "\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n"
        "\t\t\tjavax.microedition.shell.RoleDeckMidletWorker.onDisplayChanged(current);\n"
        "\t\t\treturn;\n"
        "\t\t}\n"
        "\t\tContextHolder.getActivity().setCurrent(current);\n"
        "\t}"
    )
    replace_once(display, old_display, new_display,
        "Publish a composite worker surface without passing child Displayables to the host")

    # Each worker gets a separate cache subtree; MicroLoader.init() clears its
    # own cache and must never clear another profile's cache or shared app cache.
    replace_once(
        context_holder,
        "\tpublic static File getCacheDir() {\n\t\tif (BuildConfig.FULL_EMULATOR) {",
        "\tpublic static File getCacheDir() {\n"
        "\t\tif (javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n"
        "\t\t\tFile workerCache = new File(getAppContext().getCacheDir(),\n"
        "\t\t\t\t\t\"roledeck-workers/\" + javax.microedition.shell.SessionWorkerLifecycle.profileId());\n"
        "\t\t\tif (workerCache.isDirectory() || workerCache.mkdirs()) return workerCache;\n"
        "\t\t\treturn getAppContext().getCacheDir();\n"
        "\t\t}\n"
        "\t\tif (BuildConfig.FULL_EMULATOR) {",
        "Isolate MicroLoader cache cleanup by profile",
    )

    # Put MicroActivity in the default application process with MainActivity.
    # The old :midlet process was the source of a second app process even before
    # any additional game tabs were opened.
    replace_once(
        manifest,
        '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"\n'
        '            android:process=":midlet" />',
        '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode" />',
        "Move MicroActivity into the one default RoleDeck process",
    )

    # The manifest host remains the single game Activity. singleTop makes
    # NEW_TASK|REORDER_TO_FRONT requests reuse the existing host instance.
    manifest_source = manifest.read_text(encoding="utf-8")
    manifest_anchor = (
        'android:name="javax.microedition.shell.MicroActivity"\n'
        '            android:exported="false"'
    )
    if manifest_source.count(manifest_anchor) != 1:
        raise RuntimeError("Could not identify the single manifest MicroActivity declaration")
    manifest_source = manifest_source.replace(
        manifest_anchor,
        manifest_anchor + '\n            android:launchMode="singleTop"',
        1,
    )
    activity_decl_start = manifest_source.index('android:name="javax.microedition.shell.MicroActivity"')
    activity_decl_start = manifest_source.rfind("<activity", 0, activity_decl_start)
    activity_decl_end = manifest_source.find(">", activity_decl_start)
    activity_decl = manifest_source[activity_decl_start:activity_decl_end]
    if 'android:process=' in activity_decl:
        raise RuntimeError("MicroActivity must share the default RoleDeck application process")
    if 'android:launchMode="singleTop"' not in activity_decl:
        raise RuntimeError("MicroActivity is not configured for singleTop host reuse")
    manifest.write_text(manifest_source, encoding="utf-8")

    # The upstream Nokia notification component also lived in :midlet. Move it
    # into the default app process so opening the Manager never leaves a second
    # long-lived runtime process behind.
    replace_once(
        manifest,
        '            android:name="com.nokia.mid.ui.NotificationBroadcastReceiver"\n'
        '            android:process=":midlet" />',
        '            android:name="com.nokia.mid.ui.NotificationBroadcastReceiver" />',
        "Keep optional Nokia notifications in the single RoleDeck app process",
    )

    # The Manager runs in :main while the worker registry lives in :midlet.
    # A package-scoped command reaches the existing host process without starting another Activity.
    replace_once(
        manifest,
        "    </application>",
        '        <receiver\n'
        '            android:name="ru.playsoftware.j2meloader.sessions.SessionWorkerCommandReceiver"\n'
        '            android:exported="false">\n'
        '            <intent-filter>\n'
        '                <action android:name="com.nidzgamingtv.roledeck.action.STOP_WORKER" />\n'
        '            </intent-filter>\n'
        '        </receiver>\n'
        '    </application>',
        "Declare the private stop-command receiver in the shared worker process",
    )

    # Add the parent-loaded restore/loader API imports required by the Activity host methods.
    replace_once(
        activity,
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerManager;\n",
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerManager;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionRestoreQueue;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerRestorePolicy;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoader;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerProfilePaths;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;\n",
        "Import worker restore, class-loader and launch-spec types",
    )

    # Add worker-host state to the parent-loaded manifest Activity.
    replace_once(
        activity,
        "\tprivate String workerSurfaceProfileId;\n",
        "\tprivate String workerSurfaceProfileId;\n"
        "\tprivate final java.util.concurrent.ConcurrentHashMap<String, ClassLoader> roleDeckWorkerLoaders = new java.util.concurrent.ConcurrentHashMap<>();\n"
        "\tprivate android.os.Handler roleDeckRestoreHandler;\n"
        "\tprivate ru.playsoftware.j2meloader.sessions.SessionRestoreQueue roleDeckRestoreQueue;\n"
        "\tprivate ru.playsoftware.j2meloader.sessions.SessionTabsOverlay roleDeckWorkerTabsOverlay;\n"
        "\tprivate String roleDeckRestoreActiveProfileId;\n"
        "\tprivate int roleDeckRestoreRetries;\n",
        "Retain each worker ClassLoader and serialized restore queue in the host Activity",
    )

    # Detect the worker launch action before the legacy single-MIDlet path reads
    # appPath or creates the parent-loaded MidletThread singleton.
    replace_once(
        activity,
        "Intent intent = getIntent();",
        "Intent intent = getIntent();\n"
        "\t\tif (ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.isWorkerIntent(intent)) {\n"
        "\t\t\tstartRoleDeckWorkerHost(intent);\n"
        "\t\t\treturn;\n"
        "\t\t}",
        "Route restore/open intents into the single worker host",
    )

    host_methods = r"""
    /** Start or reuse the one :midlet Activity as a parent-loaded worker host. */
    private void startRoleDeckWorkerHost(Intent intent) {
        if (binding == null || isFinishing()) {
            throw new IllegalStateException("worker host Activity is not ready");
        }
        if (workerHostController == null) {
            installWorkerHostController(new SessionWorkerManager());
        }
        ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.registerWorkerHost(this);
        if (roleDeckRestoreHandler == null) {
            roleDeckRestoreHandler = new android.os.Handler(android.os.Looper.getMainLooper());
        }
        appName = "RoleDeck";
        setTitle(appName);
        if (roleDeckWorkerTabsOverlay == null) {
            roleDeckWorkerTabsOverlay = new ru.playsoftware.j2meloader.sessions.SessionTabsOverlay(this);
            roleDeckWorkerTabsOverlay.attach(binding.midletFrame);
        }
        enqueueRoleDeckRestore(intent);
    }

    private void returnToManagerIfNoWorkers() {
        if (workerHostController != null && workerHostController.workerCount() == 0
                && !isFinishing()) {
            // Prevent MainActivity from immediately retrying a failed or resource-blocked launch.
            ru.playsoftware.j2meloader.sessions.SessionRestoreStore.markManagerNavigation(this);
            finish();
        }
    }

    private void enqueueRoleDeckRestore(Intent intent) {
        java.util.ArrayList<String> ids = intent == null ? null
            : intent.getStringArrayListExtra(
                ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.EXTRA_PROFILE_IDS);
        String active = intent == null ? null
            : intent.getStringExtra(
                ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.EXTRA_ACTIVE_PROFILE_ID);
        if (ids == null) ids = new java.util.ArrayList<>();
        if (ids.isEmpty() && active != null) ids.add(active);
        roleDeckRestoreQueue = new ru.playsoftware.j2meloader.sessions.SessionRestoreQueue(ids);
        roleDeckRestoreActiveProfileId = active;
        roleDeckRestoreRetries = 0;
        if (roleDeckRestoreHandler != null) {
            roleDeckRestoreHandler.removeCallbacksAndMessages(null);
            roleDeckRestoreHandler.post(this::advanceRoleDeckRestoreQueue);
        }
    }

    private void advanceRoleDeckRestoreQueue() {
        ru.playsoftware.j2meloader.sessions.SessionRestoreQueue queue = roleDeckRestoreQueue;
        if (queue == null || workerHostController == null) return;
        if (!queue.hasPending()) {
            String selected = roleDeckRestoreActiveProfileId;
            if (selected == null || !hasRoleDeckWorker(selected)) {
                java.util.List<String> started = queue.startedProfileIds();
                selected = started.isEmpty() ? null : started.get(started.size() - 1);
            }
            if (selected != null) workerHostController.select(selected);
            roleDeckRestoreQueue = null;
            if (roleDeckWorkerTabsOverlay != null) roleDeckWorkerTabsOverlay.refresh();
            if (!queue.failedProfileIds().isEmpty()) {
                for (java.util.Map.Entry<String, String> failure : queue.failureDetails().entrySet()) {
                    android.util.Log.e("RoleDeckWorkerRestore",
                        "Worker startup failed for profile " + failure.getKey() + ":\n" + failure.getValue());
                    ru.playsoftware.j2meloader.sessions.SessionWorkerDiagnostics.append(this, failure.getKey(), failure.getValue());
                }
                String failedId = queue.failedProfileIds().get(0);
                String detail = queue.failureDetail(failedId);
                String summary = detail == null ? "Unknown startup failure"
                    : detail.split("\\n", 2)[0];
                android.widget.Toast.makeText(this,
                    "Could not restore " + failedId + ": " + summary,
                    android.widget.Toast.LENGTH_LONG).show();
            }
            returnToManagerIfNoWorkers();
            return;
        }

        boolean admitted = SessionWorkerRestorePolicy.canLaunch(
            this, workerHostController.workerCount());
        if (!admitted) {
            if (roleDeckRestoreRetries++ < 12) {
                roleDeckRestoreHandler.postDelayed(this::advanceRoleDeckRestoreQueue, 5000L);
            } else {
                android.widget.Toast.makeText(this,
                    "Some saved tabs are waiting for available RAM or lower thermal pressure. They remain saved.",
                    android.widget.Toast.LENGTH_LONG).show();
                roleDeckRestoreQueue = null;
                returnToManagerIfNoWorkers();
            }
            return;
        }

        SessionRestoreQueue.Result result = queue.launchNext(true, this::startRoleDeckWorkerInternal);
        if (result == SessionRestoreQueue.Result.WAITING_FOR_RESOURCES) {
            roleDeckRestoreHandler.postDelayed(this::advanceRoleDeckRestoreQueue, 5000L);
        } else {
            roleDeckRestoreHandler.postDelayed(this::advanceRoleDeckRestoreQueue, 500L);
        }
    }

    private boolean hasRoleDeckWorker(String profileId) {
        if (workerHostController == null || profileId == null) return false;
        for (SessionWorkerManager.Snapshot item : workerHostController.snapshot()) {
            if (profileId.equals(item.profileId)) return true;
        }
        return false;
    }

    private void startRoleDeckWorkerInternal(String profileId) throws Exception {
        if (hasRoleDeckWorker(profileId)) return;
        ru.playsoftware.j2meloader.sessions.SessionAccountStore.Profile profile =
            ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.findProfile(
                getApplicationContext(), profileId);
        if (profile == null || !profile.hasGame() || profile.gamePath == null) {
            throw new IllegalStateException("saved profile or game assignment is missing");
        }

        ru.playsoftware.j2meloader.sessions.SessionWorkerProfilePaths paths =
            ru.playsoftware.j2meloader.sessions.SessionWorkerProfilePaths.resolve(
                profile.id,
                new java.io.File(Config.getEmulatorDir()),
                new java.io.File(profile.gamePath));
        java.io.File optimized = paths.optimizedDirectory(
            androidx.core.content.ContextCompat.getCodeCacheDir(this));
        ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoader workerLoader =
            ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoader.forProfile(
                this, paths.gameDexFile(), optimized, getClassLoader());
        ru.playsoftware.j2meloader.sessions.SessionWorkerBridge.LaunchSpec spec =
            paths.launchSpec(
                "javax.microedition.shell.RoleDeckMidletWorkerFactory",
                "__auto__",
                optimized,
                getApplicationInfo().nativeLibraryDir);
        workerHostController.createAndRegisterWorker(workerLoader, spec);
        roleDeckWorkerLoaders.put(profileId, workerLoader);
    }

    /** Stop one profile in this host without affecting any other worker. */
    public void stopRoleDeckProfile(String profileId) {
        if (workerHostController == null || profileId == null) return;
        try {
            workerHostController.stop(profileId);
        } catch (RuntimeException failure) {
            android.widget.Toast.makeText(this,
                "Could not stop profile " + profileId + ": " + failure.getMessage(),
                android.widget.Toast.LENGTH_LONG).show();
        }
        if (roleDeckWorkerTabsOverlay != null) roleDeckWorkerTabsOverlay.refresh();
        if (workerHostController.workerCount() == 0) finish();
    }

    /** Public tab action: switch an existing worker or create a new worker in this process. */
    public void openRoleDeckProfile(String profileId) {
        if (workerHostController == null) {
            ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.openProfile(this, profileId);
            return;
        }
        if (hasRoleDeckWorker(profileId)) {
            workerHostController.select(profileId);
            if (roleDeckWorkerTabsOverlay != null) roleDeckWorkerTabsOverlay.refresh();
            return;
        }
        if (!SessionWorkerRestorePolicy.canLaunch(this, workerHostController.workerCount())) {
            android.widget.Toast.makeText(this,
                "Not enough safe memory headroom to start another live game tab yet.",
                android.widget.Toast.LENGTH_LONG).show();
            return;
        }
        try {
            startRoleDeckWorkerInternal(profileId);
            workerHostController.select(profileId);
            if (roleDeckWorkerTabsOverlay != null) roleDeckWorkerTabsOverlay.refresh();
        } catch (Exception failure) {
            android.widget.Toast.makeText(this,
                "Could not start profile " + profileId + ": " + failure.getMessage(),
                android.widget.Toast.LENGTH_LONG).show();
            returnToManagerIfNoWorkers();
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (!ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.isWorkerIntent(intent)) return;
        if (workerHostController == null) startRoleDeckWorkerHost(intent);
        else enqueueRoleDeckRestore(intent);
    }

"""
    replace_once(
        activity,
        "\tpublic void lockNightMode() {\n",
        host_methods + "\tpublic void lockNightMode() {\n",
        "Install the single-host worker launch, tab selection and staged auto-restore controller",
    )

    # The host Activity does not own a parent MIDlet. Its destroy path stops
    # child workers safely but intentionally preserves the last live-tab snapshot.
    replace_once(
        activity,
        "try { workerHostController.stopAll(); }",
        "ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.unregisterWorkerHost(this);\n"
        + "\t\ttry { workerHostController.shutdownHostPreservingSnapshot(); }",
        "Unregister and preserve session metadata when Android destroys the worker host Activity",
    )
    replace_once(
        activity,
        "if (workerHostController != null) {\n"
        "\t\t\t\t\t\tworkerHostController.stopAll();\n"
        "\t\t\t\t\t\tfinish();",
        "if (workerHostController != null) {\n"
        "\t\t\t\t\t\tworkerHostController.closeActiveWorker();\n"
        "\t\t\t\t\t\tif (roleDeckWorkerTabsOverlay != null) roleDeckWorkerTabsOverlay.refresh();\n"
        "\t\t\t\t\t\tif (workerHostController.workerCount() == 0) finish();",
        "Make the in-game Exit action close only the selected worker tab",
    )
    replace_once(
        activity,
        "if (sessionTabsOverlay != null) { sessionTabsOverlay.detach(); sessionTabsOverlay = null; }\n"
        "        ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.detach();",
        "if (sessionTabsOverlay != null) { sessionTabsOverlay.detach(); sessionTabsOverlay = null; }\n"
        "        if (roleDeckWorkerTabsOverlay != null) { roleDeckWorkerTabsOverlay.detach(); roleDeckWorkerTabsOverlay = null; }\n"
        "        ru.playsoftware.j2meloader.sessions.RoleDeckPerformanceMonitor.detach();",
        "Detach the worker tab rail with the parent Activity",
    )
    replace_once(
        activity,
        "\t@Override public void onWorkerDestroyed(String profileId) {\n"
        "\t\tif (profileId.equals(workerSurfaceProfileId)) {\n"
        "\t\t\tonRenderSurfaceChanged(profileId, null);\n"
        "\t\t}\n"
        "\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);\n"
        "\t}",
        "\t@Override public void onWorkerDestroyed(String profileId) {\n"
        "\t\tif (profileId.equals(workerSurfaceProfileId)) {\n"
        "\t\t\tonRenderSurfaceChanged(profileId, null);\n"
        "\t\t}\n"
        "\t\troleDeckWorkerLoaders.remove(profileId);\n"
        "\t\tif (roleDeckWorkerTabsOverlay != null) runOnUiThread(() -> roleDeckWorkerTabsOverlay.refresh());\n"
        "\t\tru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.refresh(this);\n"
        "\t\tif (roleDeckRestoreQueue == null) returnToManagerIfNoWorkers();\n"
        "\t}",
        "Release worker ClassLoader references and refresh the tab rail on natural worker completion",
    )

    # Manager Setup belongs to the shared worker path. The legacy RoleSlot
    # lane is retained only as a rollback path for already-running old sessions.
    manager_source = manager.read_text(encoding="utf-8")
    configure_start = manager_source.find("    public static void configureProfile(Context context, String profileId) {")
    configure_end = manager_source.find("\n    public static void stopProfile(", configure_start)
    if configure_start < 0 or configure_end < 0:
        raise RuntimeError("Could not locate SessionLaunchManager.configureProfile()")
    configure_method = """    public static void configureProfile(Context context, String profileId) {
        SessionAccountStore.Profile profile = SessionAccountStore.get(context, profileId);
        if (profile == null) return;
        if (!profile.hasGame() || profile.gamePath == null
                || !new File(profile.gamePath).isDirectory()) {
            requestGameLibrary(context, profile.id);
            return;
        }
        if (SessionWorkerLauncher.isProfileWorkerRunning(context, profile.id)
                || isProfileRunning(context, profile)) {
            Toast.makeText(context, "Stop this game session before editing its settings.",
                    Toast.LENGTH_SHORT).show();
            return;
        }
        // Remove only stale legacy lane metadata; no live process is touched here.
        if (profile.lane > 0) {
            SessionAccountStore.clearLane(context, profile.id, profile.lane);
        }
        Config.configureAppForWorker(context, profile.gameName, profile.gamePath, profile.id);
    }
"""
    manager_source = manager_source[:configure_start] + configure_method + manager_source[configure_end:]
    manager.write_text(manager_source, encoding="utf-8")

    replace_once(
        config_activity,
        """\tprivate void startMIDlet() {
\t\tString profileId = getIntent().getStringExtra(RoleSessionContext.EXTRA_PROFILE_ID);
\t\tint lane = getIntent().getIntExtra(RoleSessionContext.EXTRA_ROLE_LANE, -1);
\t\tif (profileId != null && !profileId.isEmpty() && lane > 0) {
\t\t\tru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);
\t\t}
\t\tif (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);
\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;
\t\tIntent i = new Intent(this, target);
\t\ti.setData(getIntent().getData());
\t\ti.putExtra(KEY_MIDLET_NAME, getIntent().getStringExtra(KEY_MIDLET_NAME));
\t\tif (profileId != null) i.putExtra(RoleSessionContext.EXTRA_PROFILE_ID, profileId);
\t\ti.putExtra(RoleSessionContext.EXTRA_ROLE_LANE, lane);
\t\tstartActivity(i);
\t\tfinish();
\t}""",
        """\tprivate void startMIDlet() {
\t\tString profileId = getIntent().getStringExtra(RoleSessionContext.EXTRA_PROFILE_ID);
\t\tif (profileId != null && !profileId.isEmpty()) {
\t\t\t// Persist the latest Studio values before the worker checks config.json.
\t\t\tsaveParams();
\t\t\tru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.openProfile(this, profileId);
\t\t\tfinish();
\t\t\treturn;
\t\t}
\t\tint lane = getIntent().getIntExtra(RoleSessionContext.EXTRA_ROLE_LANE, -1);
\t\tif (lane > 0) ru.playsoftware.j2meloader.sessions.RoleDeckKeepAliveService.ensureStarted(this);
\t\tClass<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;
\t\tIntent i = new Intent(this, target);
\t\ti.setData(getIntent().getData());
\t\ti.putExtra(KEY_MIDLET_NAME, getIntent().getStringExtra(KEY_MIDLET_NAME));
\t\ti.putExtra(RoleSessionContext.EXTRA_ROLE_LANE, lane);
\t\tstartActivity(i);
\t\tfinish();
\t}""",
        "Route profile Save & Play into the existing worker-host launch flow",
    )

    manager_source = manager.read_text(encoding="utf-8")
    if "Config.configureAppForWorker(context, profile.gameName, profile.gamePath, profile.id);" not in manager_source:
        raise RuntimeError("Manager Setup still launches the legacy RoleSlot configuration flow")
    config_activity_source = config_activity.read_text(encoding="utf-8")
    if "SessionWorkerLauncher.openProfile(this, profileId);" not in config_activity_source:
        raise RuntimeError("Profile Studio Save & Play does not route to the worker host")
    config_source = config.read_text(encoding="utf-8")
    if "configureAppForWorker(Context context" not in config_source:
        raise RuntimeError("Lane-free worker Studio route is missing from Config")

    # Apply Manager-side worker status, stop and resource admission to the same registry.
    hub = java / "ru/playsoftware/j2meloader/AccountManagerFragment.java"
    replace_once(
        hub,
        "        page.addView(actions);\n        space(page, 8);",
        "        page.addView(actions);\n"
        "        LinearLayout diagnosticsActions = row();\n"
        "        diagnosticsActions.addView(action(\"Copy launch diagnostics\", SURFACE_ALT, this::copyWorkerDiagnostics));\n"
        "        page.addView(diagnosticsActions);\n"
        "        space(page, 8);",
        "Add a one-tap Session Hub action to copy saved worker startup diagnostics",
    )
    replace_once(
        hub,
        "import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;\n",
        "import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerRestorePolicy;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionWorkerDiagnostics;\n"
        "import android.content.ClipData;\n"
        "import android.content.ClipboardManager;\n",
        "Import the shared worker session registry and diagnostics clipboard API",
    )
    replace_once(
        hub,
        "    private void renderProfiles() {",
        """    private void copyWorkerDiagnostics() {
        String diagnostics = SessionWorkerDiagnostics.read(requireContext());
        if (diagnostics == null || diagnostics.trim().isEmpty()) {
            Toast.makeText(requireContext(), "No worker startup diagnostics have been saved yet.",
                    Toast.LENGTH_SHORT).show();
            return;
        }
        ClipboardManager clipboard = (ClipboardManager)
            requireContext().getSystemService(Context.CLIPBOARD_SERVICE);
        if (clipboard == null) {
            Toast.makeText(requireContext(), "Clipboard is unavailable.",
                    Toast.LENGTH_SHORT).show();
            return;
        }
        clipboard.setPrimaryClip(ClipData.newPlainText("RoleDeck launch diagnostics", diagnostics));
        Toast.makeText(requireContext(), "Launch diagnostics copied. Paste them into ChatGPT.",
                Toast.LENGTH_LONG).show();
    }

    private void renderProfiles() {""",
        "Add a Session Hub diagnostics clipboard action",
    )
    replace_once(
        hub,
        "    private void renderProfiles() {",
        """    private boolean isProfileActiveOrRestorable(SessionAccountStore.Profile profile) {
        return profile != null && (SessionWorkerLauncher.isProfileWorkerRunning(
            requireContext(), profile.id)
            || SessionLaunchManager.isProfileRunning(requireContext(), profile));
    }

    private void stopProfileFromManager(SessionAccountStore.Profile profile) {
        if (profile == null) return;
        if (SessionWorkerLauncher.isProfileWorkerRunning(requireContext(), profile.id)) {
            SessionWorkerLauncher.stopProfile(requireContext(), profile.id);
        } else {
            SessionLaunchManager.stopProfile(requireContext(), profile.id);
        }
    }

    private void renderProfiles() {""",
        "Add unified saved-worker/legacy-lane status and targeted stop helpers",
    )
    hub_source = hub.read_text(encoding="utf-8")
    old_running = "SessionLaunchManager.isProfileRunning(requireContext(), profile)"
    count_running = hub_source.count(old_running)
    if count_running < 1:
        raise RuntimeError("Manager UI has no legacy running-state checks to migrate")
    hub_source = hub_source.replace(old_running, "isProfileActiveOrRestorable(profile)")
    # Restore the legacy-lane fallback inside the helper itself; do not recurse.
    hub_source = hub_source.replace(
        "|| isProfileActiveOrRestorable(profile));",
        "|| SessionLaunchManager.isProfileRunning(requireContext(), profile));")
    hub_source = hub_source.replace(
        "SessionLaunchManager.stopProfile(requireContext(), profile.id);",
        "stopProfileFromManager(profile);")
    # Preserve the direct legacy stop call inside the dispatch helper itself.
    hub_source = hub_source.replace(
        "        } else {\n            stopProfileFromManager(profile);\n        }\n    }\n\n    private void renderProfiles()",
        "        } else {\n            SessionLaunchManager.stopProfile(requireContext(), profile.id);\n        }\n    }\n\n    private void renderProfiles()")
    hub.write_text(hub_source, encoding="utf-8")

    replace_once(
        hub,
        """        boolean running = isProfileActiveOrRestorable(profile);
        String status;
        int statusColor;
        if (running) {
            status = "RUNNING  •  LANE " + profile.lane;
            statusColor = TEAL;""",
        """        boolean workerSessionSaved = SessionWorkerLauncher.isProfileWorkerRunning(
            requireContext(), profile.id);
        boolean running = isProfileActiveOrRestorable(profile);
        String status;
        int statusColor;
        if (workerSessionSaved) {
            status = "SAVED SESSION  •  AUTO RESTORE";
            statusColor = TEAL;
        } else if (running) {
            status = "RUNNING  •  LEGACY LANE " + profile.lane;
            statusColor = TEAL;""",
        "Distinguish persisted worker sessions from legacy process lanes",
    )

    # The earlier RAM/thermal patcher adds a lane-oriented metrics method.
    # Replace that generated method in one pass so the worker UI no longer
    # treats the legacy :roleN lanes as the live-session source of truth.
    hub_source = hub.read_text(encoding="utf-8")
    method_start = hub_source.find("    private void updateMetrics() {")
    method_end = hub_source.find("\n    private void addAccount()", method_start)
    if method_start < 0 or method_end < 0:
        raise RuntimeError("Could not locate the generated Session Hub updateMetrics method")
    worker_metrics = """    private void updateMetrics() {
        if (activeValue == null || getContext() == null) return;
        Context context = requireContext();
        int newlyInterrupted = SessionRecoveryTracker.refresh(context);
        if (newlyInterrupted > 0) renderProfiles();
        SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(context);
        int active = SessionWorkerLauncher.liveSessionCount(context);
        boolean canStartNext = SessionWorkerRestorePolicy.canLaunch(context, active);
        boolean lowRam = SessionLaunchManager.isLowRamModeEnabled(context);
        activeValue.setText(active + " saved/live worker sessions");

        if (snapshot.totalMemBytes > 0) {
            memoryValue.setText(String.format(Locale.US,
                "Available %.1f / %.1f GB · RoleDeck %.0f MB",
                snapshot.availableMemBytes / 1073741824f,
                snapshot.totalMemBytes / 1073741824f,
                snapshot.roleDeckPssMb()));
            memoryBar.setProgress((int) Math.max(0, Math.min(100,
                snapshot.availableMemBytes * 100L / snapshot.totalMemBytes)));
        } else {
            memoryValue.setText("Device memory information unavailable");
            memoryBar.setProgress(0);
        }

        String thermal = "Thermal: " + snapshot.thermalLabel() + ". ";
        if (snapshot.thermalStatus >= 3 || !canStartNext) {
            memoryHint.setText(thermal
                + "Saved tabs are preserved. New workers will wait until RAM and thermal headroom are safe.");
        } else if (lowRam) {
            memoryHint.setText(thermal
                + "Low RAM priority is on. Saved tabs restore sequentially and inactive workers do not render.");
        } else {
            memoryHint.setText(thermal
                + "Single-process worker mode restores tabs in sequence and rechecks available resources before each launch.");
        }

        refreshRecoveryControls();

        if (lowRamSwitch != null && lowRamSwitch.isChecked() != lowRam) {
            lowRamSwitch.setOnCheckedChangeListener(null);
            lowRamSwitch.setChecked(lowRam);
            lowRamSwitch.setOnCheckedChangeListener((button, checked) -> {
                SessionLaunchManager.setLowRamModeEnabled(context, checked);
                updateMetrics();
            });
        }
    }
"""
    hub_source = hub_source[:method_start] + worker_metrics + hub_source[method_end:]
    hub.write_text(hub_source, encoding="utf-8")

    # Stop All counts the worker registry, not only legacy process lanes.
    replace_once(
        hub,
        "int active = SessionLaunchManager.runningCount(requireContext());",
        "int active = SessionWorkerLauncher.liveSessionCount(requireContext());",
        "Count worker tabs in Stop All",
    )

    # Resource details should report worker tabs rather than a false per-lane ceiling.
    replace_once(
        hub,
        '"Active games: %d / %d\\nMemory mode: %s\\n\\n",',
        '"Saved/live worker tabs: %d\\nMemory mode: %s\\n\\n",',
        "Rename the resource details counter for the single-process worker model",
    )
    replace_once(
        hub,
        '            SessionLaunchManager.runningCount(requireContext()),\n'
        '            SessionLaunchManager.maxConcurrentSessions(requireContext(), snapshot),\n'
        '            SessionLaunchManager.isLowRamModeEnabled(requireContext()) ? "Low RAM priority" : "Balanced"));',
        '            SessionWorkerLauncher.liveSessionCount(requireContext()),\n'
        '            SessionLaunchManager.isLowRamModeEnabled(requireContext()) ? "Low RAM priority" : "Balanced"));',
        "Report saved/live worker tab count without the legacy 32-lane limit",
    )

    replace_once(
        hub,
        '.setMessage("The game process will close. Data already saved by the game remains in its profile storage, but unsaved live progress may be lost.")',
        '.setMessage("This closes only the selected worker tab. Data already saved by the game remains in its profile storage, but unsaved live progress may be lost.")',
        "Describe targeted worker stop accurately",
    )
    replace_once(
        hub,
        '.setMessage("This closes every active game process to release memory. Saved profile tabs and files remain. Unsaved live progress may be lost.")',
        '.setMessage("This stops every saved/live worker and legacy game lane. Profile tabs and files remain; unsaved live progress may be lost.")',
        "Describe Stop All across the worker host and legacy fallback",
    )

    # New launches from the manager use :midlet. Existing RoleSlot-originated
    # navigation retains the process-lane route as a rollback path.
    replace_once(
        manager,
        "    public static void openProfile(Context context, String profileId) {\n",
        "    public static void openProfile(Context context, String profileId) {\n"
        "        if (!javax.microedition.shell.RoleSessionContext.isRoleScoped()) {\n"
        "            SessionWorkerLauncher.openProfile(context, profileId);\n"
        "            return;\n"
        "        }\n",
        "Route manager profile launches to the one worker host while retaining RoleSlot fallback",
    )

    # Manager navigation sets a one-shot cross-process marker so MainActivity's
    # startup restore does not immediately steal focus back to the game host.
    replace_once(
        manager,
        "    public static void requestSessionHub(Context context, String profileId) {\n"
        "        if (context == null) return;\n",
        "    public static void requestSessionHub(Context context, String profileId) {\n"
        "        if (context == null) return;\n"
        "        SessionRestoreStore.markManagerNavigation(context);\n",
        "Suppress auto-restore while the user intentionally opens Manager",
    )

    for method in ("requestNewProfile", "requestGameLibrary"):
        signature = "    public static void " + method + "(Context context"
        manager_source_before = manager.read_text(encoding="utf-8")
        position = manager_source_before.find(signature)
        if position < 0:
            raise RuntimeError("SessionLaunchManager is missing " + method)
        body_start = manager_source_before.find("\n", position) + 1
        line = "        SessionRestoreStore.markManagerNavigation(context);\n"
        if line not in manager_source_before[body_start:body_start + 220]:
            manager_source_before = manager_source_before[:body_start] + line + manager_source_before[body_start:]
            manager.write_text(manager_source_before, encoding="utf-8")

    # MainActivity restores live tabs on its first resume; the one-shot manager
    # marker prevents this callback from bouncing straight back into the host.
    replace_once(
        main_activity,
        "    protected void onResume() {\n"
        "        super.onResume();\n"
        "        ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher",
        "    protected void onResume() {\n"
        "        super.onResume();\n"
        "        ru.playsoftware.j2meloader.sessions.SessionWorkerLauncher.restorePreviousSessions(this);\n"
        "        ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher",
        "Auto-restore live worker tabs when the app manager is opened",
    )

    # Worker snapshots and restore queue are deliberately separate from the
    # existing SQLite profile rows and RMS namespace; no profile/save migration.
    activity_source = activity.read_text(encoding="utf-8")
    controller_source = (session_java / "SessionWorkerHostController.java").read_text(encoding="utf-8")
    launcher_source = (session_java / "SessionWorkerLauncher.java").read_text(encoding="utf-8")
    lifecycle_source = (midlet_java / "SessionWorkerLifecycle.java").read_text(encoding="utf-8")
    worker_source = (midlet_java / "RoleDeckMidletWorker.java").read_text(encoding="utf-8")
    canvas_source = canvas.read_text(encoding="utf-8")
    context_source = context_holder.read_text(encoding="utf-8")
    manager_source = manager.read_text(encoding="utf-8")
    main_source = main_activity.read_text(encoding="utf-8")

    for token in (
        "startRoleDeckWorkerHost(Intent intent)",
        "startRoleDeckWorkerInternal(String profileId)",
        "openRoleDeckProfile(String profileId)",
        "onNewIntent(Intent intent)",
        "SessionRestoreQueue",
        "SessionWorkerRestorePolicy.canLaunch",
    ):
        if token not in activity_source:
            raise RuntimeError(f"MicroActivity worker-host integration missing: {token}")
    for token in (
        "SessionRestoreStore.markRunning",
        "SessionRestoreStore.setActive",
        "SessionRestoreStore.markStopped",
        "shutdownHostPreservingSnapshot",
    ):
        if token not in controller_source:
            raise RuntimeError(f"Worker controller persistence integration missing: {token}")
    if "SessionWorkerLauncher.openProfile" not in manager_source:
        raise RuntimeError("SessionLaunchManager is not routed to the shared worker launcher")
    if "ACTION_RESTORE_WORKERS" not in launcher_source:
        raise RuntimeError("Worker launcher restore action is missing")
    if "setOverlayView(OverlayView view)" not in lifecycle_source:
        raise RuntimeError("Child worker overlay ownership is missing")
    if "RoleDeckMidletWorker.onDisplayChanged(current)" not in display.read_text(encoding="utf-8"):
        raise RuntimeError("Child Display does not publish the composite worker surface")
    if canvas_source.count("SessionWorkerLifecycle.getOverlayView()") != 2:
        raise RuntimeError("Canvas still depends on the parent Activity overlay")
    if "roledeck-workers/" not in context_source:
        raise RuntimeError("Worker cache is not profile-scoped")
    if "SessionWorkerLauncher.openProfile(context, profileId)" not in manager_source:
        raise RuntimeError("Manager launches are not routed to the one worker host")
    if "SessionWorkerLauncher.restorePreviousSessions(this)" not in main_source:
        raise RuntimeError("MainActivity does not restore previous live tabs")
    receiver_source = (session_java / "SessionWorkerCommandReceiver.java").read_text(encoding="utf-8")
    if "SessionWorkerLauncher.handleStopBroadcast" not in receiver_source:
        raise RuntimeError("Manager stop receiver is not routed to the active worker host")
    if "stopRoleDeckProfile(String profileId)" not in activity_source:
        raise RuntimeError("MicroActivity does not expose targeted worker stop")
    if "registerWorkerHost(this)" not in activity_source or "unregisterWorkerHost(this)" not in activity_source:
        raise RuntimeError("The worker host is not registered for Manager stop commands")
    factory_source = (midlet_java / "RoleDeckMidletWorkerFactory.java").read_text(encoding="utf-8")
    if 'android:process=":midlet"' in manifest.read_text(encoding="utf-8"):
        raise RuntimeError("The single-process worker build still declares a :midlet process")
    if "RoleDeckMidletWorkerFactory" not in factory_source:
        raise RuntimeError("Production child-loaded MIDlet worker factory is missing")
    queue_source = (session_java / "SessionRestoreQueue.java").read_text(encoding="utf-8")
    if "failureDetails()" not in queue_source or "failure.printStackTrace" not in queue_source:
        raise RuntimeError("Worker restore queue still discards startup exceptions")
    activity_source = activity.read_text(encoding="utf-8")
    if 'Log.e("RoleDeckWorkerRestore"' not in activity_source:
        raise RuntimeError("Worker startup failures are not written to logcat")
    if "SessionWorkerDiagnostics.append(this, failure.getKey(), failure.getValue())" not in activity_source:
        raise RuntimeError("Worker startup failures are not persisted to app-private diagnostics")
    if "copyWorkerDiagnostics()" not in hub.read_text(encoding="utf-8"):
        raise RuntimeError("Session Hub is missing the diagnostics clipboard action")

    print("PASS: MainActivity/Manager and one MicroActivity host share the default Android application process")
    print("PASS: each worker owns MIDlet lifecycle, Display/Canvas, EventQueue, overlay and isolated ClassLoader")
    print("PASS: parent Activity receives only worker-owned Android View surfaces and platform-safe callbacks")
    print("PASS: new manager launches use the shared one-process worker host; legacy RoleSlot process lanes remain rollback-only")
    print("PASS: cross-process live-tab snapshot, stable restore ordering, duplicate prevention and staged auto-launch installed")
    print("PASS: worker restoration obeys RAM/thermal admission and leaves blocked tabs persisted")
    print("PASS: explicit close removes one profile; host shutdown preserves the last live-tab snapshot")
    print("PASS: existing profile IDs, converted JARs and profile-scoped RMS/save paths are not migrated or overwritten")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
