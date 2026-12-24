#!/usr/bin/env python3
"""Static checks for the default-process RoleDeck host integration."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOST = (ROOT / "branding" / "RoleDeckHostActivity.java").read_text(encoding="utf-8")
PROCESS_TEST = (ROOT / "branding" / "RoleDeckHostProcessManifestTest.java").read_text(encoding="utf-8")
PATCHER = (ROOT / "tools" / "apply_roledeck_shared_host.py").read_text(encoding="utf-8")
FACTORY = (ROOT / "branding" / "RoleDeckMidletWorkerFactory.java").read_text(encoding="utf-8")
BRIDGE = (ROOT / "branding" / "SessionWorkerBridge.java").read_text(encoding="utf-8")
NATIVE_STORE = (ROOT / "branding" / "SessionNativeLibraryStore.java").read_text(encoding="utf-8")
NETWORK_PROXY = (ROOT / "branding" / "SessionNetworkProxy.java").read_text(encoding="utf-8")
RUNTIME_PATCHER = (ROOT / "tools" / "apply_roledeck_prerelease.py").read_text(encoding="utf-8")


class SharedProcessHostContractTest(unittest.TestCase):

    def test_in_host_session_rail_switches_live_workers_without_relaunching(self):
        self.assertIn("HorizontalScrollView", HOST)
        self.assertIn("createSessionTabRail()", HOST)
        self.assertIn("refreshSessionTabRail()", HOST)
        self.assertIn('managerTab.setText("MANAGER")', HOST)
        self.assertIn('managerTab.setOnClickListener(v -> returnToManager())', HOST)
        self.assertIn("Profile tabs live only in RoleDeckHostActivity", (ROOT / "branding" / "RoleDeckCleanRoomShell.java").read_text(encoding="utf-8"))
        self.assertIn("openSavedSession(id)", HOST)
        self.assertIn("controller.containsWorker(profileId)", HOST)
        self.assertIn("controller.select(profileId)", HOST)
        self.assertIn("The worker remains registered in the same host process", HOST)
        self.assertIn('SESSION_PREFS = "roledeck_cleanroom_tabs_v1"', HOST)
        self.assertIn('SESSION_TABS_KEY = "tabs"', HOST)
        self.assertIn('SESSION_SELECTED_KEY = "selected"', HOST)
        open_saved = HOST[HOST.index("private void openSavedSession("):HOST.index("private void showMidletChooser(")]
        self.assertIn("controller.select(profileId)", open_saved)
        self.assertNotIn("startActivity(", open_saved)
        self.assertNotIn("finish()", open_saved)
        self.assertIn("processSessionRequest(createSessionIntent(", open_saved)
        self.assertIn("public void onResume()", HOST)
        self.assertIn("returnToManager()", HOST)

    def test_manager_hosts_multi_role_control_and_profile_runtime(self):
        self.assertIn("extends MicroActivity", HOST)
        self.assertIn("installWorkerHostController(new SessionWorkerManager())", HOST)
        self.assertIn("Profile runtime ready", HOST)
        self.assertNotIn("isLiveWorkerLaunchEnabled", HOST)
        self.assertNotIn("enable_experimental_workers", HOST)
        self.assertNotIn("BuildConfig", HOST)
        self.assertNotIn("livePreviewButton", HOST)
        self.assertNotIn("managerButton", HOST)
        self.assertNotIn("MANAGER  +", HOST)
        self.assertIn('hostTitleView.setText("PROFILE GAME")', HOST)
        self.assertNotIn('hostTitleView.setText("ROLEDECK MULTI-ROLE")', HOST)
        self.assertIn("createAndRegisterWorker(workerLoader, spec)", HOST)
        self.assertIn("SessionWorkerAdmissionPolicy.evaluate(", HOST)
        self.assertIn("createStopSessionIntent(Context context, String profileId)", HOST)
        self.assertIn("processStopRequest(hostIntent)", HOST)
        self.assertIn("processStopRequest(intent)", HOST)
        self.assertIn("isProfileLive(String profileId)", HOST)
        self.assertIn("profileLabel(session.optString", HOST)
        self.assertIn("createSessionTabRail()", HOST)
        self.assertIn("controller.select(profileId)", HOST)
        self.assertIn("seedSessionConfig(paths)", HOST)
        self.assertIn("FileUtils.copyFiles(", HOST)
        self.assertIn("binding.midletFrame.addView(panel, panelParams)", HOST)
        self.assertIn("controllerForIntegrationTests()", HOST)
        self.assertIn("hostProcessIdForIntegrationTests()", HOST)
        self.assertIn("if (targetConfig.isFile()) return;", HOST)
        self.assertIn("existingSessionFiles.length > 0", HOST)
        self.assertIn("Refusing to overwrite existing Profile files", HOST)
        self.assertIn("ProfileModel defaults = new ProfileModel(targetDirectory);", HOST)
        self.assertIn("ProfilesManager.saveConfig(defaults)", HOST)
        self.assertIn("Default Profile game settings could not be created.", HOST)
        self.assertIn("if (count == 1)", HOST)
        self.assertIn("startWorker(profileId, gameDirectory, gameTitle, midlets[0]);", HOST)
        self.assertIn("prepareWorkerLaunch(paths, mainClassName, workerNativeDirectory)", HOST)
        self.assertIn("workerNativeLibraryDirectory.getAbsolutePath()", HOST)
        self.assertIn("createWorkerNativeLibraryDirectory(paths, workerInstanceId)", HOST)
        self.assertLess(
            HOST.index("seedSessionConfig(paths);", HOST.index("private void startWorker(")),
            HOST.index("createWorkerNativeLibraryDirectory(paths, workerInstanceId)", HOST.index("private void startWorker(")),
        )
        self.assertIn("createSessionIntent(", HOST)
        self.assertIn("listMidlets", FACTORY)
        self.assertIn("Read MIDlet descriptor entries without initializing Display", FACTORY)
        self.assertIn("SessionRuntimeScope.call(", FACTORY)
        self.assertIn("runtimeContext, () ->", FACTORY)
        self.assertNotIn("SessionWorkerLifecycle.bind(profileId, host)", FACTORY)
        self.assertIn("select a MIDlet class before preparing the worker", HOST)
        self.assertIn("LIVE_PROFILE_IDS.add(profileId)", HOST)
        self.assertIn("controller.containsWorker(profileId)", HOST)
        self.assertIn("LIVE_PROFILE_IDS.remove(profileId)", HOST)
        self.assertIn("RoleDeckKeepAliveService.refresh(this)", HOST)


    def test_each_session_canvas_owns_a_loader_local_overlay_view(self):
        for token in (
            "createRoleDeckOverlayView()",
            "new OverlayView(activity, null)",
            "Canvas.this.overlayView",
            "canvasFrame.addView(overlayView, overlayParams)",
            "vk.setView(overlayView)",
            "targetCanvas.getRoleDeckOverlayView()",
            "worker Canvas must not read parent ActivityMicroBinding.overlayView",
            "worker CameraPlayer must not read parent ActivityMicroBinding.overlayView",
            "ContextHolder.getActivity() != activity",
            "activity.isFinishing() || activity.isDestroyed()",
        ):
            self.assertIn(token, RUNTIME_PATCHER)



    def test_two_worker_fixtures_signal_complete_start_app(self):
        for filename in ("RoleDeckWorkerTestMidlet.java", "RoleDeckWorkerTestMidletB.java"):
            source = (ROOT / "branding" / filename).read_text(encoding="utf-8")
            self.assertIn("public static volatile boolean startAppCompleted;", source)
            self.assertIn("startAppCompleted = true;", source)
        instrumentation = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn('readBooleanField(midletClass, "startAppCompleted")', instrumentation)
        self.assertIn("Session A MIDI setup failed:", instrumentation)
        self.assertIn("Session B MIDI setup failed:", instrumentation)


    def test_two_worker_test_waits_for_complete_midlet_startup(self):
        source = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn("awaitWorkerInitialization(midletA)", source)
        self.assertIn("awaitWorkerInitialization(midletB)", source)
        self.assertIn('readStringField(midletClass, "workerPropertyMarker")', source)
        self.assertIn('readStringField(midletClass, "workerPropertyReadback")', source)


    def test_host_manifest_uses_default_process_and_preserves_legacy_lane(self):
        self.assertIn('android:name=".sessions.RoleDeckHostActivity"', PATCHER)
        self.assertIn('android:launchMode="singleTask"', PATCHER)
        self.assertNotIn('android:process=', 'HOST_MANIFEST = """' + PATCHER.split('HOST_MANIFEST = """', 1)[1].split('"""', 1)[0])
        self.assertIn('android:process=":midlet"', PATCHER)
        self.assertIn("RoleDeckTwoWorkerInstrumentationTest.java", PATCHER)
        two_worker = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn("assertRmsIsolated(", two_worker)
        self.assertIn("awaitRenderSurface(controller)", two_worker)
        self.assertIn("controller::onHostPaused", two_worker)
        self.assertIn("for (int i = 0; i < 100; i++)", two_worker)
        self.assertIn("midiReadyCount", two_worker)
        self.assertIn("midiStartCallbacks", two_worker)
        self.assertIn("m3gReadyCount", two_worker)
        self.assertIn("Graphics3D.getProperties()", (ROOT / "branding" / "RoleDeckWorkerTestMidlet.java").read_text(encoding="utf-8"))
        self.assertIn("controller.stop(\"session-a\")", two_worker)
        self.assertIn("controller.dispatchKeyEvent(", two_worker)
        self.assertIn("controller.dispatchPointerEvent(", two_worker)
        self.assertIn("inactive Session B must not render over Session A", two_worker)
        self.assertIn("inactive Session A must not render over Session B", two_worker)
        worker_midlet = (ROOT / "branding" / "RoleDeckWorkerTestMidlet.java").read_text(encoding="utf-8")
        self.assertIn("extends Canvas", worker_midlet)
        worker_midlet_b = (ROOT / "branding" / "RoleDeckWorkerTestMidletB.java").read_text(encoding="utf-8")
        self.assertIn("class RoleDeckWorkerTestMidletB extends MIDlet", worker_midlet_b)
        self.assertIn("paintCount++", worker_midlet)
        self.assertIn("keyPressCount++", worker_midlet)
        self.assertIn("pointerPressCount++", worker_midlet)
        self.assertIn("SessionRuntimeScope.current()", worker_midlet)
        self.assertIn("Config.getFsInternalDir()", worker_midlet)
        self.assertIn("MidletSystem.setProperty(", worker_midlet)
        self.assertIn("workerPropertyReadback", two_worker)
        self.assertIn("worker property must not leak into process-global Java properties", two_worker)
        self.assertIn("RoleDeckWorkerTestMidlet.java", PATCHER)
        self.assertIn("RoleDeckWorkerTestMidletB.java", PATCHER)
        self.assertIn("MIDLET_CLASS_B", two_worker)
        art_source = (ROOT / "branding" / "SessionWorkerClassLoaderArtTest.java").read_text(encoding="utf-8")
        self.assertIn('parent, "config-worker-a")', art_source)
        self.assertIn('parent, "config-worker-b")', art_source)
        self.assertIn("different workers must use distinct MIDlet AppClassLoader instances", two_worker)
        self.assertIn("MIDlet A and B must resolve different Config class identities", two_worker)
        self.assertIn("import static org.junit.Assert.assertSame;", two_worker)
        self.assertIn('"javax.microedition.lcdui.Canvas$SoftBar"', two_worker)
        self.assertIn('"javax.microedition.lcdui.overlay.OverlayView"', two_worker)
        self.assertIn("assertSame(workerLoaderA, overlayA.getClassLoader())", two_worker)
        self.assertIn("workerLoaderA, gameLoaderA.getParent()", two_worker)
        self.assertIn("workerLoaderB, gameLoaderB.getParent()", two_worker)
        self.assertIn("assertSame(workerLoaderA, nestedSoftBarA.getClassLoader())", two_worker)
        self.assertIn("assertSame(workerLoaderB, nestedOverlayB.getClassLoader())", two_worker)
        policy = (ROOT / "branding" / "SessionWorkerClassLoaderPolicy.java").read_text(encoding="utf-8")
        policy_test = (ROOT / "branding" / "SessionWorkerClassLoaderPolicyTest.java").read_text(encoding="utf-8")
        self.assertIn("isWorkerRuntimeClass(String className)", policy)
        self.assertIn("nestedGameLoaderDelegatesEngineRuntimeClassesToWorkerParent", policy_test)
        self.assertIn('"ru.woesss."', policy)
        self.assertIn(
            "getParent() instanceof ru.playsoftware.j2meloader.sessions.SessionWorkerClassLoader",
            RUNTIME_PATCHER,
        )
        self.assertIn("isWorkerRuntimeClass(name)", RUNTIME_PATCHER)
        self.assertIn("runtimeClass = getParent().loadClass(name);", RUNTIME_PATCHER)
        self.assertIn('name.equals("javax.microedition.lcdui.Canvas$SoftBar")', RUNTIME_PATCHER)
        self.assertIn("runtimeClass.getClassLoader() == getParent()", RUNTIME_PATCHER)
        self.assertIn("return runtimeClass;", RUNTIME_PATCHER)
        self.assertIn('Canvas$SoftBar', art_source)
        self.assertIn('OverlayView', art_source)
        self.assertIn("assertEquals(defaultProcess, host.processName)", PROCESS_TEST)
        self.assertIn("RoleDeckKeepAliveService.class), 0)", PROCESS_TEST)
        self.assertIn("keepAlive.processName", PROCESS_TEST)
        self.assertIn('context.getPackageName() + ":role1"', PROCESS_TEST)
        self.assertIn("RoleSlot1Activity.class", PROCESS_TEST)
        self.assertNotIn('context.getPackageName() + ":midlet"', PROCESS_TEST)
        self.assertIn("AppClassLoader.setDataDir(gameDirectory);", FACTORY)
        self.assertLess(
            FACTORY.index("AppClassLoader.setDataDir(gameDirectory);"),
            FACTORY.index("if (!microLoader.init())"),
        )



    def test_worker_dex_is_copied_to_an_immutable_per_worker_cache(self):
        self.assertIn("SessionWorkerDexStore.java", RUNTIME_PATCHER)
        self.assertIn("SessionWorkerDexStoreTest.java", RUNTIME_PATCHER)
        self.assertIn("SessionRuntimeScope.current() == null", RUNTIME_PATCHER)
        self.assertIn("ru.playsoftware.j2meloader.config.Config", (ROOT / "branding" / "SessionWorkerClassLoaderPolicy.java").read_text(encoding="utf-8"))
        self.assertIn("engineConfigHasWorkerLocalIdentityAndSeparateHostCopy", (ROOT / "branding" / "SessionWorkerClassLoaderArtTest.java").read_text(encoding="utf-8"))
        dex_store = (ROOT / "branding" / "SessionWorkerDexStore.java").read_text(encoding="utf-8")
        self.assertIn("MessageDigest.getInstance(\"SHA-256\")", dex_store)
        self.assertIn("setWritable(false, false)", dex_store)
        self.assertIn("source DEX must not be a symbolic link", dex_store)
        class_loader = (ROOT / "branding" / "SessionWorkerClassLoader.java").read_text(encoding="utf-8")
        self.assertIn("SessionWorkerDexStore.prepare(", class_loader)

    def test_each_worker_gets_a_private_copy_path_for_jni_libraries(self):
        for token in (
            "roledeck-native-libs",
            "MessageDigest.getInstance(\"SHA-256\")",
            "File workerDirectory",
            "if (!candidate.equals(canonical) || !isChildOf(parent, canonical))",
            "requireCanonicalChild(",
            "destination.setWritable(false, false)",
            "workerDirectory.setWritable(false, false)",
            "prepareFromApk(",
            "new ZipFile(installedApk)",
            "String abi = currentProcessAbi();",
            "Process.is64Bit()",
            "Build.SUPPORTED_64_BIT_ABIS",
            "SessionNativeLibraryStore.prepare(",
            "String workerInstanceId",
        ):
            self.assertIn(token, NATIVE_STORE + HOST + FACTORY)
        self.assertNotIn("app.primaryCpuAbi", NATIVE_STORE)
        loader_source = (ROOT / "branding" / "SessionWorkerClassLoader.java").read_text(encoding="utf-8")
        self.assertIn("workerNativeLibraryDirectory.getAbsolutePath()", loader_source)
        self.assertIn("private SessionWorkerClassLoader(", loader_source)
        self.assertNotIn("new File(app.nativeLibraryDir), parent", loader_source)
        self.assertNotIn("new File(app.nativeLibraryDir), parent", loader_source)
        self.assertIn("SessionNativeLibraryStore.prepare(\n                host, host.getCodeCacheDir()", (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8"))
        two_worker_source = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn("launchSpec(host, pathsA, nativeA, MIDLET_CLASS_A)", two_worker_source)
        self.assertIn("launchSpec(host, pathsB, nativeB, MIDLET_CLASS_B)", two_worker_source)
        self.assertIn("UUID.randomUUID().toString()", HOST)
        self.assertIn("workerInstanceId", HOST)
        self.assertIn("inspectionInstanceId", HOST)
        self.assertIn("createWorkerLoader(\n                paths, inspectionInstanceId)", HOST)


    def test_network_routing_is_per_session_and_unsupported_protocols_fail_closed(self):
        for token in (
            "SessionRuntimeScope.current()",
            "Proxy.Type.HTTP",
            "Proxy.Type.SOCKS",
            "url.openConnection(proxy)",
            "InetSocketAddress.createUnresolved",
            "Datagram/UDP connections are blocked",
            "HTTP proxy mode supports HTTP/HTTPS connections only",
            "Server sockets are unavailable while a per-session proxy is configured",
        ):
            self.assertIn(token, NETWORK_PROXY)
        self.assertIn("SessionNetworkProxy.openConnection(url)", RUNTIME_PATCHER)
        self.assertIn("SessionNetworkProxy.openConnection(cn.getURL())", RUNTIME_PATCHER)
        self.assertIn("SessionNetworkProxy.openSocket(host, port)", RUNTIME_PATCHER)
        self.assertIn("SessionNetworkProxy.requireDatagramDirect()", RUNTIME_PATCHER)
        self.assertIn("SessionNetworkProxy.openSocket(host, port)", RUNTIME_PATCHER)


    def test_frame_rate_cap_is_scoped_and_never_overrides_a_stricter_game_limit(self):
        for token in (
            "SessionRuntimeScope.current()",
            "fpsContext.maxFps()",
            "Math.min(effectiveFps, fpsContext.maxFps())",
            "1000 / effectiveFps",
        ):
            self.assertIn(token, RUNTIME_PATCHER)
        self.assertIn("maxFps() { return maxFps; }", (ROOT / "branding" / "SessionRuntimeContext.java").read_text(encoding="utf-8"))

    def test_background_play_is_explicit_and_pauses_only_on_host_visibility(self):
        source = (ROOT / "branding" / "RoleDeckMidletWorkerFactory.java").read_text(encoding="utf-8")
        self.assertIn("spec.runtimeContext().backgroundAllowed()", source)
        self.assertIn("MidletThread.pauseApp()", source)
        self.assertIn("MidletThread.resumeApp()", source)
        self.assertIn("onHostVisibilityChanged(boolean visible)", source)
        self.assertIn("Activity/background visibility only", source)
        self.assertIn("tab changes render focus but never pauses this MIDlet", source)
        self.assertIn("if (!visible && !keepPlaying && !pausedForHiddenHost)", source)
        self.assertIn("else if (visible && pausedForHiddenHost)", source)


    def test_session_recovery_is_persistent_and_never_auto_relaunches(self):
        store = (ROOT / "branding" / "SessionWorkerRecoveryStore.java").read_text(encoding="utf-8")
        for token in (
            "PROCESS_TOKEN = UUID.randomUUID().toString()",
            "STARTING", "RUNNING", "STOPPING", "STOPPED", "FAILED", "INTERRUPTED",
            "SessionWorkerRecoveryStore.markFailed(context, id, message)",
            "markStoppedUnlessFailed",
            "PROCESS_TOKEN.equals(owner)",
        ):
            self.assertIn(token, store + (ROOT / "branding" / "SessionWorkerLifecycle.java").read_text(encoding="utf-8"))
        self.assertIn("SessionWorkerRecoveryStore.reconcile(activity, id)", (ROOT / "branding" / "RoleDeckCleanRoomShell.java").read_text(encoding="utf-8"))
        self.assertIn("savedInstanceState == null", HOST)
        self.assertIn("clearOneShotRequestExtras()", HOST)
        self.assertIn("processStopRequest(hostIntent)", HOST)
        self.assertNotIn("processSessionRequest(getIntent())", HOST)
        self.assertIn("SessionWorkerRecoveryStore.markStarting(this, profileId)", HOST)
        self.assertIn("SessionWorkerRecoveryStore.markRunning(this, profileId)", HOST)
        self.assertIn("SessionWorkerRecoveryStore.markStopping(this, profileId)", HOST)
        self.assertIn("RESUME PROFILE GAME", (ROOT / "branding" / "RoleDeckCleanRoomShell.java").read_text(encoding="utf-8"))


    def test_new_game_threads_inherit_only_their_creating_session_scope(self):
        scope = (ROOT / "branding" / "SessionRuntimeScope.java").read_text(encoding="utf-8")
        scope_test = (ROOT / "branding" / "SessionRuntimeScopeTest.java").read_text(encoding="utf-8")
        self.assertIn("InheritableThreadLocal<SessionRuntimeContext>", scope)
        self.assertIn("newlyCreatedGameThreadsInheritTheirCreatingSessionContext", scope_test)
        self.assertIn("childThreadCannotChangeItsParentThreadScope", scope_test)
        self.assertIn("pre-existing executor threads still use wrap", (ROOT / "branding" / "SessionWorkerManager.java").read_text(encoding="utf-8"))


    def test_session_fps_cap_is_captured_per_canvas_for_ui_thread_repaints(self):
        self.assertIn("Capture the immutable Session runtime context when the worker Canvas is created", RUNTIME_PATCHER)
        self.assertIn("roledeckRuntimeContext;", RUNTIME_PATCHER)
        self.assertIn("roledeckRuntimeContext =", RUNTIME_PATCHER)
        self.assertIn("Math.min(effectiveFps, fpsContext.maxFps())", RUNTIME_PATCHER)
        self.assertIn("1000 / effectiveFps", RUNTIME_PATCHER)


    def test_two_worker_instrumentation_covers_both_background_policies(self):
        source = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn('resolve("session-a", root, gameA, false)', source)
        self.assertIn('resolve("session-b", root, gameB, true)', source)
        self.assertIn("transient Activity focus loss must not call pauseApp", source)
        self.assertIn("true host backgrounding pauses the foreground-only Session", source)
        self.assertIn("opt-in background Session continues when host is hidden", source)
        self.assertIn("tab switching must not add a pause to Session A", source)
        self.assertIn("for (int i = 0; i < 100; i++)", source)
        self.assertIn("only the selected surface belongs to the host container", source)
        self.assertIn("awaitHostSurface(host, controller, selected)", source)
        self.assertIn("hostSessionIntentLaunchesAndDisplaysCanvas", source)



    def test_host_start_intent_reaches_a_visible_and_painting_game_canvas(self):
        source = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn("hostSessionIntentLaunchesAndDisplaysCanvas", source)
        self.assertIn("RoleDeckHostActivity.createSessionIntent(", source)
        self.assertIn("awaitWorkerInitialization(midlet)", source)
        self.assertIn('awaitIntField(midlet, "paintCount", 1)', source)
        self.assertIn("awaitHostSurface(host, controller, profileId)", source)

    def test_android_two_worker_fixture_clicks_the_real_host_rail(self):
        source = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")
        self.assertIn("refreshHostSessionTabs(railHost)", source)
        self.assertIn('findHostSessionTab(railHost, "Switch to Session B")', source)
        self.assertIn('findHostSessionTab(railHost, "Switch to Session A")', source)
        self.assertIn("tabB.performClick()", source)
        self.assertIn("tabA.performClick()", source)
        self.assertIn('assertEquals(2, controller.workerCount())', source)
        self.assertIn("host.hostProcessIdForIntegrationTests()", source)


    def test_mmapi_listener_cleanup_builds_with_cpp_exceptions_enabled(self):
        self.assertIn('mmapi_common_mk = root / "app/src/main/cpp/mmapi_common/Android.mk"', RUNTIME_PATCHER)
        self.assertIn("LOCAL_CPP_FEATURES += exceptions", RUNTIME_PATCHER)
        self.assertIn("Enable C++ exception support for the MMAPI callback cleanup module", RUNTIME_PATCHER)
        self.assertIn("MMAPI listener callback cleanup requires C++ exceptions in mmapi_common", RUNTIME_PATCHER)

    def test_native_mmapi_player_start_is_idempotent(self):
        for token in (
            'base_player_cpp = root / "app/src/main/cpp/mmapi_common/src/BasePlayer.cpp"',
            "Make native MMAPI Player.start idempotent across EAS prefetch and Java start",
            "if (state == STARTED)",
            "oboeStream->getState()",
            "oboe::StreamState::Starting",
            "oboe::StreamState::Started",
            "oboe::Result::ErrorInvalidState",
        ):
            self.assertIn(token, RUNTIME_PATCHER)


    def test_native_audio_sound_banks_are_scoped_to_each_player(self):
        for token in (
            "private final String soundBankPath;",
            "createPlayerWithBank(locator, soundBankPath)",
            "Player::createPlayer(*locator, *soundBankPath, &player)",
            "tsf_load_filename(soundBankPath)",
            "tsf_close(synth)",
            "EAS_LoadDLSCollection(easHandle, nullptr, &bankFile.easFile)",
            "new Player(easHandle, dls, file, stream, duration)",
            "NewGlobalRef(listener)",
            "DeleteGlobalRef(callbackTarget)",
            "callbackEnv->CallVoidMethod(callbackTarget, callbackMethod, type, time)",
            "callbackExecutor.shutdown()",
        ):
            self.assertIn(token, RUNTIME_PATCHER)
        self.assertIn("TSF still contains a process-global sound bank", RUNTIME_PATCHER)
        self.assertIn("EAS still contains a process-global DLS bank", RUNTIME_PATCHER)
        self.assertIn("MMAPI detached callback still captures the native PlayerListener this pointer", RUNTIME_PATCHER)
        self.assertIn("dataSource.disconnect();", RUNTIME_PATCHER)

    def test_host_only_mode_skips_legacy_midlet_initialization(self):
        self.assertIn("EXTRA_ROLEDECK_HOST_MODE", PATCHER)
        self.assertIn("getBooleanExtra(EXTRA_ROLEDECK_HOST_MODE, false)", PATCHER)
        self.assertIn('appPath = "";', PATCHER)
        self.assertIn("return;", PATCHER)

    def test_worker_lifecycle_is_bound_once_by_parent_handle_inside_scoped_initialization(self):
        handle = (ROOT / "branding" / "SessionWorkerHandle.java").read_text(encoding="utf-8")
        self.assertIn("bindWorkerLifecycle();", handle)
        self.assertIn('bind.invoke(null, profileId(), lifecycleHost)', handle)
        self.assertIn("SessionRuntimeScope.call(runtimeContext", handle)
        self.assertNotIn("SessionWorkerLifecycle.bind(profileId(), host);", FACTORY)
        self.assertNotIn("bind.invoke(null, spec.profileId(), host)", BRIDGE)
        self.assertIn("lifecycleType.getClassLoader() != workerClassLoader", BRIDGE)

    def test_parent_handle_binds_child_lifecycle_before_worker_initialization(self):
        handle = (ROOT / "branding" / "SessionWorkerHandle.java").read_text(encoding="utf-8")
        self.assertIn("initializationAttempted = true", handle)
        self.assertIn("bindWorkerLifecycle();", handle)
        self.assertIn("worker.initialize();", handle)
        self.assertLess(handle.index("bindWorkerLifecycle();"), handle.index("worker.initialize();"))
        self.assertNotIn("SessionWorkerLifecycle.bind(profileId(), host);", FACTORY)


if __name__ == "__main__":
    unittest.main(verbosity=2)
