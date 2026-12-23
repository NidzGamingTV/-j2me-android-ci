# RoleDeck Clean-Room Phase 1 — Build and Test Scope

**Branch:** `feature/roledeck-nro-cleanroom`  
**Baseline:** Run #298, source commit `3d75a23bcf8a786d52b3221928ba9c8e03ae6089`  
**Preview version code:** 107  
**Status:** Session-to-Library assignment implemented in source; CI/device validation pending

## Delivered in this phase

- Added a new RoleDeck-owned Android shell controller in `branding/RoleDeckCleanRoomShell.java`.
- Added a small build injector that installs the shell into the pinned J2ME-Loader checkout without editing the upstream checkout in place outside the CI workspace.
- Added a persistent session-tab list stored separately under the `roledeck_cleanroom_tabs_v1` SharedPreferences namespace.
- Added a horizontal Manager + dynamic session tab rail, Add and Close actions, English-only Manager/Library/Settings navigation, and a Session Manager landing page.
- Retained the upstream Game Library fragment as the explicit Library destination so imported JAR/JAD management remains available.
- Kept startup on Manager. The new shell does not automatically launch or restore a game.
- Added static contract tests and CI steps for the shell injector.
- Incremented the debug preview version code to 107.

## Runtime boundary

Phase 1 implements the host UI and persisted tab metadata only. A saved tab may have no game or an assigned game. Selecting a game from the Library in assignment mode stores the game metadata and shows `GAME ASSIGNED / NOT STARTED`. It still does not instantiate or run a MIDlet inside that tab.

The existing J2ME-Loader compatibility and legacy launch path are retained as the rollback/fallback route. The existing upstream MicroActivity runtime remains in its current process/lifecycle model. The new tabs do not yet host separate live MIDlets inside one Android process.

No NRO APK code, NRO game assets, logos, obfuscated classes, or proprietary strings are reused.

## Not claimed by this build

- No NRO-style single-process multi-MIDlet runtime.
- No proof of distinct per-worker Class identities on Android ART.
- No two-live-MIDlet same-process test.
- No 100-switch persistence test with real games.
- No per-worker isolated Display, EventQueue, Java properties, RMS, files, GL/M3G, audio, JNI, or networking.
- No guarantee of screen-off/background continuity.
- No physical-device or emulator launch test has been performed by CI.

## CI gates

The workflow runs the existing pinned-runtime audit and Android unit tests, runs the new shell contract test, injects the shell, builds the Open Debug APK, and checks:

- APK contains arm64-v8a, armeabi-v7a, x86, and x86_64.
- Application ID is `com.nidzgamingtv.roledeck.debug`.
- Version code is 107.
- Minimum Android SDK is API 29.

A successful workflow validates build and automated checks only. Device acceptance remains a separate gate.

## Next gates

1. Install and launch the Phase 1 APK on the target Android device; verify Manager, Library import, Settings, Add/Close tab, and persistence after process restart.
2. Audit the pinned engine's process-global state and implement the isolated worker proof on Android ART without enabling it as the default launch route.
3. Pass two real MIDlets, 100 tab switches, single-worker Stop, render/input focus, and profile storage isolation before declaring multi-session support.
4. Keep the existing launch route available until the worker tests pass. Do not merge to main or publish a release without explicit approval.

## Parallel foundations added

- **Phase 2:** Android ART instrumentation test added for distinct child-loaded Display and ContextHolder class identities; it also checks that the shared parent-loaded Config class is still a blocker. CI compiles/packages the androidTest APK but does not execute it.
- **Phase 3:** Added a child-loaded `RoleDeckMidletWorkerFactory` foundation that initializes one profile's MicroLoader/MIDlet, routes key/pointer events, supports render-focus repaint, and uses the worker-mode destroy path. It is not wired to visible Session Launch yet.
- **Phase 4:** Added a pure memory/thermal worker admission policy and tests. The policy rejects new starts under pressure without stopping current workers; it is not yet connected to a live launch control.
- **Phase 5:** Legacy Profile/RoleSlot remains the fallback; no session auto-launch or default worker migration is enabled.

## Shared-process host Activity scaffold

A new `RoleDeckHostActivity` subclasses the parent-loaded `MicroActivity`, but the manifest registers it without a process suffix. It therefore inherits the default application process, while the original manifest `MicroActivity` remains explicitly in `:midlet` as the rollback path.

The base Activity now recognizes a host-only intent and returns before initializing the legacy singleton `MicroLoader`. The subclass installs `SessionWorkerHostController` and shows a host landing screen only. It can resolve an assigned game into a validated `LaunchSpec`, but it does not create or start a worker. This is intentional until ART class identity, Config/static state, two-real-MIDlet, surface/input, and worker teardown tests pass.

An Android instrumentation test checks manifest process names for the host and legacy Activity. CI compiles/packages this test; it does not execute it.
