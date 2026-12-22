# RoleDeck Parallel Phase Progress

**Branch:** `feature/roledeck-nro-cleanroom`  
**Preview version target:** 109  
**Baseline:** Run #298, commit `3d75a23bcf8a786d52b3221928ba9c8e03ae6089`  
**Updated:** 2026-12-22

This document records the parallel workstreams. A source implementation, a compiled test, an executed Android test, and a physical-device acceptance result are separate statuses.

## Phase 1 — Session shell and Library assignment

**Status: IMPLEMENTED IN SOURCE; CI PENDING**

- The Session detail view now has an explicit Add/Change Game action.
- That action opens the existing Game Library in a session-selection mode.
- Selecting an installed library entry intercepts the normal item click and saves its AppItem ID, title, and converted-game path to the selected session record.
- If Library is opened normally, its existing Config.startApp() launch behavior is unchanged.
- The row click callback resolves ContextWrapper chains before deciding whether the active MainActivity is in assignment mode.
- If the user imports a JAR/JAD while assignment mode is active, the user can select the imported title after it appears in the Library.
- Assignment state is persisted in the clean-room session SharedPreferences record.
- The session displays the assigned game and the explicit state `GAME ASSIGNED / NOT STARTED`.

**Boundary:** selecting a game attaches the game to the session metadata. It does not yet instantiate or run a MIDlet inside that tab. No game is auto-launched.

## Phase 2 — Android ART worker class-identity proof

**Status: INSTRUMENTATION TEST ADDED; EXECUTION NOT TESTED**

Added `SessionWorkerClassLoaderArtTest` to the Android instrumentation source set. It will check that separate worker DexClassLoaders define distinct `javax.microedition.lcdui.Display` and `javax.microedition.util.ContextHolder` Class identities.

The same test explicitly verifies a known blocker: `ru.playsoftware.j2meloader.config.Config` is still parent-loaded and shared by both workers. That global must be moved behind a worker-scoped facade or otherwise isolated before live worker launch is enabled.

CI compiles/packages the Android instrumentation tests but does not execute them on an emulator/device. The new manifest test checks that RoleDeckHostActivity uses the default process while legacy MicroActivity remains in :midlet. A successful compile is not an ART isolation pass.

## Phase 3 — Multi-MIDlet host and lifecycle

**Status: DEFAULT-PROCESS HOST ACTIVITY SCAFFOLD AND CHILD WORKER FACTORY FOUNDATION ADDED; LIVE MIDLET LAUNCH NOT ENABLED**

The branch contains the parent-loaded SessionWorkerBridge, HostRouter, HostController, WorkerManager, child ClassLoader policy, worker lifecycle helper, per-profile path resolver, a default-process RoleDeckHostActivity scaffold, and mock-worker tests. The legacy manifest MicroActivity remains declared in :midlet; the new host component has no process override and inherits the app's default process.

Next implementation gates:
1. Implement a concrete child-loaded J2ME WorkerFactory backed by a worker-owned MicroLoader/MIDlet lifecycle.
2. Bind the actual Session tab assignment record to a validated LaunchSpec.
3. Ensure Display, EventQueue, MicroLoader, MidletThread, ContextHolder, system properties, RMS, game files, audio/GL/native callbacks, and teardown are isolated.
4. Test two real MIDlets in one Android process, render/input focus, repeated tab switching, and worker-local Stop on Android ART.

The new Session tab is not yet wired to create that real worker. The shared host Activity installs the parent worker controller but shows a safe landing page only; its worker launch route is still gated. The factory now binds the child SessionWorkerLifecycle before MicroLoader initialization. Worker launch preparation requires an explicit MIDlet class name; multi-MIDlet games will need a MIDlet chooser before a Start action can be enabled. The existing Profile/RoleSlot route stays available as fallback.

## Phase 4 — Memory, thermal, and background safeguards

**Status: ADMISSION POLICY AND UNIT TESTS ADDED; NOT CONNECTED TO LIVE WORKER LAUNCH**

Added `SessionWorkerAdmissionPolicy`, which reuses the existing measured-memory/PSS/thermal policy to decide whether another live worker may start. It returns an explicit reason (allowed, live worker cap, thermal pressure, or memory pressure) and never stops an existing worker. The worker lifecycle also has a separate render-focus gate; inactive workers can remain initialized without drawing to the selected surface.

Unit tests cover available headroom, severe thermal pressure, low-memory rejection, max worker count, and unknown memory data. This gate must be called by the eventual worker launch controller before creating a worker. It does not itself measure device memory or run background tasks.

Per-worker FPS throttling, user-opt-in background scheduling, per-worker proxy routing, and lifecycle recovery remain separate implementation gates.

## Phase 5 — Gradual migration and fallback

**Status: FALLBACK PRESERVED**

- Legacy game Profile/RoleSlot launch remains the rollback path.
- The clean-room Session tabs do not auto-launch on startup.
- No user game archive, profile, converted DEX, RMS, or save directory is deleted or relocated.
- The old process-lane runtime must not be removed until worker acceptance tests pass.
- Do not merge to `main` or publish a release without explicit user approval.

## Current build validation

The next GitHub Actions run is expected to:
- Run the clean-room shell/Library assignment static contract tests.
- Run existing worker bridge/manager/profile path tests.
- Run the new worker admission policy unit tests.
- Compile (but not execute) the ART instrumentation test.
- Build and validate the universal Open Debug APK.

The physical-device test is still required for UI interaction, actual assignment persistence, process identity, ART class loading, and all live MIDlet/worker behavior.
