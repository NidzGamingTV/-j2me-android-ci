# RoleDeck Parallel Phase Progress

**Branch:** `feature/roledeck-nro-cleanroom`  
**Development version target:** 110  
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

**Boundary:** selecting a game attaches it to the session. The explicit Start action now resolves a MIDlet class and enters a gated default-process worker host. Real same-process MIDlet launch remains unverified until the ART and device acceptance gates pass. No game is auto-launched at app startup.

## Phase 2 — Android ART worker class-identity proof

**Status: ART AND TWO-WORKER INSTRUMENTATION IMPLEMENTED; CONNECTED EMULATOR EXECUTION PENDING**

Added `SessionWorkerClassLoaderArtTest` and `RoleDeckTwoWorkerInstrumentationTest` to the Android instrumentation source set. The tests check distinct worker Class identities across MIDP, RMS, M3G and MMAPI classes; launch two test MIDlets in the same host process; exercise separate RMS stores, per-worker `device://midi` Player initialization and STARTED callbacks, independent M3G Interface initialization, 100 focus switches, host pause/resume, and stopping one worker while the other remains active.

The same test explicitly records that `ru.playsoftware.j2meloader.config.Config` remains parent-loaded. Path getters are routed through `SessionRuntimeScope`, but mutable Config state still requires ART verification before any unrestricted live-worker claim.

The GitHub Actions workflow is configured to install an Android 35 Google APIs x86_64 emulator and run connectedOpenDebugAndroidTest, including two real test MIDlets and 100 worker focus switches. However, current push-triggered attempts have returned completed failure runs with zero jobs and no artifacts, so no connected Android test result or APK build is available yet. Physical-device acceptance remains separate. The manifest test checks that RoleDeckHostActivity uses the default process while legacy MicroActivity remains in :midlet. A source audit or successful compile alone is not an ART isolation pass.

## Phase 3 — Multi-MIDlet host and lifecycle

**Status: GATED WORKER START PATH AND END-TO-END TESTS IMPLEMENTED; ANDROID EXECUTION PENDING**

The branch contains the parent-loaded SessionWorkerBridge, HostRouter, HostController, WorkerManager, child ClassLoader policy, worker lifecycle helper, per-profile path resolver, a default-process RoleDeckHostActivity scaffold, and mock-worker tests. The legacy manifest MicroActivity remains declared in :midlet; the new host component has no process override and inherits the app's default process.

Implemented in source:
- Child-loaded RoleDeckMidletWorkerFactory creates a worker-owned MicroLoader and MIDlet lifecycle.
- Session tab assignment resolves to a per-session LaunchSpec; multi-MIDlet games use an explicit chooser.
- SessionRuntimeContext scopes MicroLoader descriptor inspection, config, property, RMS, files, cache and worker callbacks. Newly created game threads inherit their creating worker's immutable context; pre-existing shared executor threads remain explicitly wrapped.
- Display/EventQueue/MIDlet lifecycle, ContextHolder activity handoff, MMAPI callbacks, per-player audio state, and M3G classes use worker-local Java classes.
- Every worker ClassLoader receives its own SHA-256-verified, read-only JNI library directory, unique to that worker instance; the installed APK libraries are never modified.
- The host uses an explicit debug-only Enable Live Session Preview switch. It defaults off, has no app-start auto-launch, and only retries the Session the user explicitly opened.
- Duplicate lifecycle binding was removed: the child lifecycle is bound once, inside the worker initialization scope. The existing Profile/RoleSlot route remains the fallback.

Remaining acceptance gates: execute the Android ART manifest/class-identity tests and the two-MIDlet connected test; verify native MIDI/M3G loading through distinct .so paths; test on a physical target device and verify background/foreground behavior under actual memory and thermal load. Until these pass, the live-worker switch remains debug-only and disabled by default.

## Phase 4 — Memory, thermal, and background safeguards

**Status: ADMISSION POLICY CONNECTED; RESOURCE/FOREGROUND SAFEGUARDS PARTIALLY IMPLEMENTED**

Added `SessionWorkerAdmissionPolicy`, which reuses the existing measured-memory/PSS/thermal policy to decide whether another live worker may start. It returns an explicit reason (allowed, live worker cap, thermal pressure, or memory pressure) and never stops an existing worker. The worker lifecycle also has a separate render-focus gate; inactive workers can remain initialized without drawing to the selected surface. `MicroLoader` and `ContextHolder` now route cache clearing/access to per-session cache folders, and nested `AppClassLoader` optimized DEX files use per-session subfolders so a second launch cannot clear another worker's cache.

Unit tests cover available headroom, severe thermal pressure, low-memory rejection, max worker count, and unknown memory data. The host calls this policy before each worker start, using Android memory/PSS/thermal signals. It never stops a running worker and does not itself schedule background game updates.

Per-worker FPS caps, per-session HTTP/SOCKS routes (with UDP and unsupported raw routes fail-closed), and opt-in host-background pause/resume are now wired in source. Persistent worker status detects a previous process token and marks stale RUNNING/STARTING sessions as INTERRUPTED without auto-relaunch. Actual app-restart, background, native network, and device-load behavior still require emulator/physical-device tests. The current implementation does not claim full background immortality or native UDP proxy coverage. The foreground-service notification now includes same-process worker counts from the shared host.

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

## Explicit worker start path (gated)

- Session detail now exposes **Start Game Session** for an assigned game.
- The default-process host can inspect the converted game's MIDlet list using a temporary worker class loader, then release the temporary runtime binding without starting a MIDlet.
- Multi-MIDlet games show an explicit class chooser; no implicit first-MIDlet selection is used.
- Before actual worker creation, the host evaluates available/total memory, Android low-memory/low-RAM signals, process PSS estimate, thermal status, and the in-process worker cap.
- The host creates a new per-session DexClassLoader, registers the factory, selects render/input focus, and starts the foreground service only after an explicit user start.
- The live-worker preference is debug-only and defaults to false. The shared host provides an explicit **Enable Live Session Preview** control in debug builds; enabling it retries the current user-opened Session only. Startup never restores or auto-launches games.
- The in-process worker registry feeds the foreground notification count; a worker completion removes only its own session ID.

## Session configuration seeding

Before constructing a worker LaunchSpec, the shared host now checks for an existing per-session game settings file. If absent, it copies the existing shared game configuration directory into that session's own config directory. It never overwrites an existing session config. If the game has no completed initial configuration at all, worker start is blocked with a clear setup instruction rather than launching with missing settings.
