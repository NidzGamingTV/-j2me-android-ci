# RoleDeck pending-milestone test candidate

This branch is a test candidate built on top of successful checkpoint Run #74. It preserves the thirty-two isolated Android process lanes while adding per-profile configuration and bounded, visible user controls.

## Implemented in this branch

### Per-profile graphics and key settings

Each RoleDeck profile now uses its own J2ME config directory:

\`configs/roles/<profile-id>/<converted-game-directory>/\`

The first profile-scoped setup copies the existing shared game configuration into the new profile directory as a starting point. Subsequent graphics, virtual-keyboard layout and key-mapping changes are saved to that profile directory and do not overwrite the shared game defaults or another profile's settings. Existing profile save/RMS namespaces are unchanged.

### Per-profile proxy selection

Each profile can select \`DIRECT\`, \`HTTP\` or \`SOCKS\`, with a host and port for HTTP/SOCKS. The selected Java \`ProxySelector\` is installed inside the profile's isolated \`:roleN\` process before the MIDlet is loaded, so profiles do not overwrite each other's selector.

Scope limitation: this controls Java networking APIs that consult \`ProxySelector\` (including ordinary URL/HTTP connections). It is not a VPN or device-wide tunnel. Native/JNI sockets, UDP and other traffic that bypasses Java's selector may use the normal network route. Loopback and \`.local\` destinations bypass the proxy.

### Explicit profile input macros

The Session Hub stores a comma-separated sequence of supported key presses for each profile. The in-game menu exposes **Play profile macro**. Playback requires an explicit user action, is limited to 16 key presses and an 80–500 ms inter-press delay, and stops issuing input when the activity is finishing. It does not run in the background, loop unattended or automate network actions. Supported tokens are \`UP\`, \`DOWN\`, \`LEFT\`, \`RIGHT\`, \`FIRE\`, \`A\`, \`B\`, \`SOFT_LEFT\`, \`SOFT_RIGHT\` and \`0\`–\`9\`.

## Original RoleDeck Studio interface

The settings experience has been redesigned as a RoleDeck-owned workspace:
- Distinct graphite/orchid/citrus theme and game identity header.
- Live resolution, renderer and control summary.
- Horizontal jumps for Display, Type, Controls, Sound, Performance and System.
- One-tap access to resolution presets, font presets and key mappings.
- Fixed Save & Play / Save Profile Preset action dock.
- Advanced system-property editor collapsed by default and opened only on demand.

The settings model and existing engine controls are preserved; this is a presentation and navigation redesign, not a replacement emulator implementation.

## Smart renderer, controls and live telemetry

The Studio build now provides the following six renderer choices: Software, OpenGL ES, Hardware Window, Hardware Surface, Auto and Compatibility. These resolve to upstream renderer IDs 0–3; Surface falls back to Window below API 23, Auto selects Surface on API 23+ and OpenGL ES on older devices, and Compatibility resolves to Software. The UI does not claim six independent rendering engines.

The graphics preset selector applies Balanced, Performance, Visual Quality or Compatibility to the existing renderer, filter, anti-aliasing, lighting and FPS controls. Presets are starting points, not measured per-device guarantees.

Five additional touch layouts are stored using the existing virtual-keyboard layout file format: Compact D-pad, Arcade 4-button, Minimal controls, Numeric + action, and Split landscape. The seven legacy options and Custom editor remain available. Existing key-map profiles are unchanged.

Per-profile external controller settings support an enable toggle and a 10–90% analog deadzone. The runtime already handles joystick axes and gamepad keys; the new settings allow users to gate those inputs and tune stick sensitivity. Device/controller-specific compatibility still needs hardware testing.

The optional per-role telemetry pill displays estimated render-request FPS, the current role process's PSS memory estimate, and Android thermal status when available. It polls every two seconds and stops polling while the Activity is paused/covered. FPS is an estimate of queued game render requests, not a hardware GPU measurement.

## Profile lifecycle and tab switching

The in-game Session Hub menu route previously used `FLAG_ACTIVITY_CLEAR_TOP`, which could destroy RoleSlot Activities and their MIDlet processes. MainActivity now remains the single visible Recents root, while each RoleSlot1–RoleSlot32 has its own `singleTask` task affinity (`${applicationId}.roleN`) and stays excluded from Recents. Profile switching finds the exact lane task and calls `AppTask.moveToFront()`; the fallback always uses `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP`, including when invoked from another RoleSlot Activity. This is important for switching from Profile 2 back to Profile 1: the target must be launched/resolved into Profile 1's affinity, not reordered within the caller's task. The one-shot pause-suppression marker remains attached to the outgoing process so a tab switch does not force its MIDlet through another `pauseApp()/startApp()` cycle.

Normal Android Home/background still follows the standard J2ME pause/resume lifecycle; it does not intentionally finish the role Activity. Android can reclaim background processes during severe memory pressure, so the app cannot promise that a live in-memory MIDlet will survive OS process reclamation. Use the game's own save feature before backgrounding long sessions.

## Not claimed as completed

### Unbounded simultaneous sessions

The runtime now has a 32-lane technical ceiling, while Memory Guard dynamically gates launches using available RAM, measured game PSS and thermal pressure. The current architecture has one MIDlet per Android process; the app loader, resource access and runtime context contain process-wide/static state. Merely changing the lane constant or placing multiple MIDlets behind another Activity would risk cross-profile corruption of display state, MIDlet threads, RMS, resource lookup and file paths.

A safe unbounded-session project requires a per-session runtime context across the class loader, resource loader, display/canvas, MIDlet thread/lifecycle, virtual keyboard, file connection and RMS services, followed by concurrency and memory-pressure tests. This branch intentionally does not remove the thirty-two-lane guard.

### Full network isolation

Java proxy selection is implemented, but a true per-profile route for native sockets and UDP requires a separately designed Android network/VPN layer and explicit user-granted permissions. That is not claimed in this test build.

### Low-RAM/background tuning

The existing PSS/available-memory/thermal-aware Memory Guard and critical-pressure-only recovery behavior remain in place. This branch does not change admission thresholds without measurements from target devices. Android can reclaim cached/background game processes under severe system pressure; unsaved live state is not guaranteed.

## Validation status

CI validates compilation, JVM/unit tests and Open Debug APK assembly. These checks do not replace device testing.

Physical-device validation is **NOT TESTED** by this workflow. On the target phone, check:
1. Existing profiles launch and resume; pre-existing RMS/private save data is intact.
2. Change graphics scale/filter and key mappings in Profile A; verify Profile B retains its own settings for the same game.
3. Test DIRECT, a reachable HTTP proxy, and a reachable SOCKS proxy with a Java networking test. Confirm that local destinations bypass the proxy. Do not assume UDP/native traffic is routed through it.
4. Save a short macro and invoke it manually from the in-game menu. Confirm cancellation by leaving the activity, key ordering, and expected game response.
5. Test low-RAM behavior with one heavy game, several lighter games, background/foreground transitions, thermal pressure and Android process reclamation. Verify Resume uses the game's saved data.
6. Check Android Recents/back-stack behavior and profile switching on the actual OEM build.

Never use important save data as the only copy during early testing. Back up profile saves before installing a test build.


## Current RoleDeck Studio cleanup candidate

- The isolated Android runtime pool is expanded to 32 generated RoleSlot processes. This remains a finite architecture pool; RAM/thermal-aware admission is still authoritative and can block additional launches. Saved profile tabs remain uncapped.
- The stock J2ME Loader Canvas FPS overlay is forced off both when saving Studio settings and at MIDlet initialization. The RoleDeck per-role monitor remains the only FPS display. The upstream FPS class remains in source for compatibility but is not activated.
- Studio's configuration overflow actions and key-mapping subpage use RoleDeck labels/theme instead of the stock configuration menu presentation.
- The Runtime Monitor avoids boxed PID/lane collections during PSS sampling to reduce recurring allocation pressure.
- This is a targeted integration cleanup, not destructive deletion of upstream emulator code. Unused engine paths cannot safely be removed without import-level compatibility coverage.


## Game Vault and settings routing regression fixes

- Game Vault conversion work is retained by the Activity-scoped AppListModel. Fragment Back/destroy-view no longer disposes the converter or invokes UI callbacks against a detached Fragment. One import runs at a time because the JAR installer shares a temporary folder; users can leave the Vault and return to see progress/results.
- In-game Exit → Settings now uses the current profile ID and lane through Config.configureAppInRole. ConfigActivity Save & Play restores the lane assignment and launches the matching RoleSlotActivity. Initial setup fallback uses the same routing.


## Universal RoleDeck pre-release 1.9.2

- Android application ID: com.nidzgamingtv.roledeck; the Open Debug preview uses com.nidzgamingtv.roledeck.debug. The internal Java package/namespace is retained for J2ME engine compatibility.
- Default app-specific data directory: Android/data/<RoleDeck application ID>/files/RoleDeck; screenshots are stored under Pictures/RoleDeck. Old J2ME Loader data is not silently deleted or adopted.
- Migration: export the old app using Settings → Import/export data → Export; launch RoleDeck and choose Import backup. Keep the old package installed until profiles, converted games and saves have been verified. The ZIP backup format identifier stays backwards-compatible.
- MainActivity remains the explicit visible Recents root (alwaysRetainTaskState, excludeFromRecents=false). Active game sessions start a user-visible specialUse foreground service with an ongoing notification and an action that reopens the Session Hub. The service continues when a Recents task is removed and self-stops only after two confirmed empty process snapshots. Android/OEM force-stop and severe memory reclaim can still terminate it; no app can guarantee immunity.
- The universal Open Debug APK must contain native libraries for arm64-v8a, armeabi-v7a, x86, and x86_64; minimum Android remains 10/API 29. The workflow validates the package ID, minimum SDK and all four ABIs.
- This is a debug-signed pre-release. Production distribution requires a persistent release keystore and, for Play, review/approval of the Android 14+ special-use foreground-service declaration.


## Profile 1 tab touch fix and release publishing

- `SessionTabsOverlay.refresh()` no longer calls `removeAllViews()` for normal five-second process-status refreshes. Existing profile chip views/listeners stay attached when profile IDs/order are unchanged; labels, selection and running dots update in place. Rebuild is limited to profile list/order changes.
- `SessionTaskSwitcher.bringLaneToFront()` resolves the selected `RoleSlotNActivity` task root and uses `AppTask.moveToFront()`; fallback always includes `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP`, even for Activity callers from another lane. The Profile 1-from-Profile 2 case is covered by five pure task-routing regression tests. In-game tabs are raised above the game surface with a 48dp height and 88dp minimum touch width.
- Version code incremented to 105; version name remains 1.9.2. CI validates versionCode 105 and all four universal ABIs.
- GitHub pre-release publishing is available after this workflow change reaches the default branch. Use Actions → Build RoleDeck Android Emulator → Run workflow, select the source branch, set publish_prerelease=true and tag `v1.9.2-preview.2`. The release job runs only after build/test/ABI verification succeeds and attaches the APK plus SHA-256 checksum. A push of a `v1.9.2-preview.*` tag uses the same automated release path.


## NRO V5 static audit and adopted optimization

Static inspection only (no APK/game code executed) shows that NRO V5 uses a LibGDX host with separate GameInstanceWorker tabs. Its manager changes the active worker, applies the worker-specific context before execution, disables rendering for the outgoing worker, and registers/unregisters it with a background-update dispatcher. Tab IDs/names persist through preferences. That model is well suited to NRO's single LibGDX runtime and is not a drop-in replacement for J2ME Loader's MIDlet/Canvas internals.

RoleDeck retains its separate Android :roleN process per profile and its SQLite-backed persistent profile order. These give stronger per-MIDlet isolation and richer profile metadata than replacing them with an in-process ThreadLocal/LibGDX worker or preferences-only tab list.

Adopted safely: **render focus is separated from MIDlet lifecycle**. A hidden RoleSlot disables Canvas PaintEvent processing, SurfaceView flushes and OpenGL frame requests; its MIDlet/application process and RMS continue for an intentional tab switch. Re-selecting the tab re-enables rendering and requests a new frame without relaunching the MIDlet. Normal Android Home/background transitions still use pauseApp/resumeApp. Four pure policy tests cover the visible/hidden and active/background combinations.

Explicitly not copied: NRO's custom ClassLoader/ThreadLocal runtime, LibGDX coordinate-based tab UI, game-specific RMS/setup-store copying and WakeLock/WifiLock usage. RoleDeck's package/data store is different. Setup sync must not copy credentials, RMS, tokens or saves without a user-visible allowlist and per-title compatibility tests.

Version code 106 (version name 1.9.2); Android API 29 minimum; four ABI checks remain in CI. Device-level FPS/power and MIDlet background update behavior still need physical testing on representative phones.


---

## Continuation checkpoint — 2026-12-21

- CI run #129 passed on commit `daba4ea4ba07031aa3740b79199954966ec55c2b`: runtime patching, upstream verification, Java 21, SDK setup, Gradle wrapper, JUnit and Open Debug APK assembly.
- `SessionMemoryPolicy.projectedSessionCostMb()` now saturates before multiplying and rounds PSS upward without overflow. New tests cover `Long.MAX_VALUE`, negative and zero PSS. This is a policy hardening change, not device tuning.
- `docs/ROLEDECK_RUNTIME_ISOLATION_RFC.md` documents the shared mutable runtime state and staged work required before removing the 32-lane limit. The cap remains in place.
- `docs/ROLEDECK_NETWORK_ISOLATION_PLAN.md` documents the current Java HTTP/SOCKS ProxySelector scope. Native/JNI and UDP routing remain unimplemented; the global ProxySelector must be made session-scoped before a shared-process runtime.
- `docs/ROLEDECK_DEVICE_VALIDATION_PLAN.md` defines the low-RAM, thermal and device test matrix. Physical-device validation remains NOT TESTED; thresholds have not been tuned without measurements.

### Current milestone status

| Milestone | Status |
|---|---|
| CI build #129 baseline | PASS |
| Extreme PSS overflow guard | Implemented; awaiting new CI run |
| Per-session J2ME runtime context | Design documented; implementation pending |
| Remove 32-lane ceiling | Blocked on runtime-context implementation and regression tests |
| Native/UDP per-profile network isolation | Not implemented |
| Java HTTP/SOCKS profile proxy | Implemented within documented scope |
| Low-RAM policy unit coverage | Implemented |
| Physical-device tuning | Not tested |


---

## Profile 1 tab switching hotfix candidate — 2026-12-21

- Root cause found in the generated APK source: `apply_roledeck_single_task_deck.py` converted all RoleSlot Activities to `singleTop` and removed their per-lane `taskAffinity`, placing every game under the MainActivity task. However, `SessionTaskSwitcher` still located RoleSlots by looking for a task whose base/root Activity was the selected RoleSlot class. In the unified-task layout the root is MainActivity, so that lookup cannot identify a dedicated Profile 1 task.
- Corrected the task model: MainActivity remains the one visible Recents root; RoleSlot1–RoleSlot32 retain `singleTask`, `taskAffinity=${applicationId}.roleN`, `excludeFromRecents=true`, and their isolated `:roleN` processes.
- The switcher now verifies the exact lane root with `SessionTaskSwitcherPolicy`, uses `AppTask.moveToFront()` when available, and always adds `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP` in the fallback—even when the caller is another RoleSlot Activity.
- In-game tabs are now explicitly brought to front above the game surface, with a 56dp strip and 48dp-high / 88dp-minimum-width clickable chips.
- Added five pure JUnit regression tests covering Profile 1 root matching from another visible profile, rejecting a shared MainActivity root, rejecting Profile 2 as Profile 1, package mismatch, and mandatory target-task routing.
- This candidate is awaiting CI and physical-device confirmation. The fix changes Android task routing but does not alter saved profile IDs, game paths, RMS roots or game data. Main remains untouched and the PR stays open.

## Continuation checkpoint — 2026-12-21 (CI #132 and runtime audit gate)

- CI run #132 **PASS** on commit `a30c9766ea8ba251354da0ab357b662d1f736d2d`: source pin verification, patch pipeline, Java 21/Android SDK setup, Gradle wrapper, JUnit, universal Open Debug APK assembly, package/version/API checks and all four ABI checks.
- Run #132 produced `roledeck-universal-prerelease-apk` (artifact ID `17397346502`, SHA-256 `245c7a318e5a7ee87766864385b4454b520ad0ecdcd787e3947761ce17ab1b72`) and a recovery bundle (artifact ID `17397027576`). Both are retained until 2027-03-21.
- Added `tools/audit_runtime_isolation.py`, a read-only audit that verifies the exact upstream source revision and 8 known static-state hotspot files before any RoleDeck patcher runs.
- Added `tools/test_audit_runtime_isolation.py` with four unit tests: expected anchors pass, a missing anchor fails closed, the audit does not mutate inspected source files, and an unexpected upstream revision is rejected. CI runs these tests before the live source audit.
- The CI workflow now runs the audit before patching and copies its JSON report into the per-run recovery bundle. The audit intentionally checks documented anchors only; it is not a complete Java AST scan and does not prove that a shared-process runtime is safe.
- CI validation of the new audit gate is pending the next workflow run. The last passing build #132 predates this gate.
- Physical-device low-RAM, thermal, rendering, proxy and migration validation remains **NOT TESTED**. No reserve thresholds or session limits were tuned from CI-only data.

### Current milestone status

| Milestone | Status |
|---|---|
| CI #132 on existing branch head | PASS |
| Extreme PSS arithmetic guard and unit tests | PASS in CI #130/#132 |
| Pinned-source runtime hotspot audit gate | Implemented; pending CI |
| Per-session J2ME runtime context | Design + known-source audit; implementation pending |
| Remove 32-lane ceiling | Blocked on the complete runtime-context refactor and multi-MIDlet regression gates |
| Native/UDP per-profile network isolation | Not implemented |
| Java HTTP/SOCKS profile proxy | Implemented within documented Java ProxySelector scope |
| Low-RAM policy automated coverage | Implemented; device tuning pending |
| Physical-device validation | NOT TESTED |


## In-game navigation lifecycle and performance toolbar hotfix — 2026-12-21

Source inspection of CI run #153's hash-verified recovery bundle found that profile-to-profile and Manager navigation set the one-shot pause-preservation marker, but `requestNewProfile()` and `requestGameLibrary()` did not. Those two in-game routes now set the same marker before opening MainActivity, so adding a tab or selecting a game from a running profile does not deliberately call the outgoing MIDlet's normal `pauseApp()` callback.

The FPS/process-PSS/thermal monitor is moved from the bottom-right of the MIDlet frame into a redesigned custom Toolbar row beside the MIDlet title. Existing keyboard, screenshot and overflow actions remain the Toolbar action items. The previous floating canvas overlay is removed. CI compilation and policy/source checks are required; physical-device confirmation remains pending.


## NRO-style worker architecture supersedes the 32-process model — 2026-12-21

The 32 RoleSlot Android processes are no longer the intended long-term session architecture. The target is one host Activity with a per-profile SessionWorker registry, worker-scoped J2ME runtime/class-loader context and NRO-style active-render/background-update switching. This is a substantial runtime refactor because the pinned J2ME engine has mutable process-wide static state in AppClassLoader, MidletThread, Display/EventQueue, ContextHolder, MIDlet properties, Canvas, RMS, media and other APIs.

The detailed design, host/worker bridge boundary, migration phases and acceptance tests are in `docs/ROLEDECK_NRO_WORKER_ARCHITECTURE.md`.

| Milestone | Status |
|---|---|
| NRO session-deck behavior audit | PASS (static/recording audit) |
| J2ME mutable static-state inventory | PASS (read-only source audit) |
| Parent host / per-worker runtime loader | Not implemented |
| Worker-owned MIDlet lifecycle | Not implemented |
| Single-host NRO-style session manager | Not implemented |
| Per-worker render focus/background scheduler | Existing partial render gate only; worker integration not implemented |
| RMS/profile storage preservation plan | Documented; implementation not yet adapted for one-process workers |
| Concurrent worker regression tests | Not implemented |
| Physical-device NRO-style switching validation | NOT TESTED |

The previous RoleSlot implementation remains in place only as a rollback path. Do not remove it until the new worker model passes the full acceptance matrix.


## NRO worker Phase-1 prototype committed — 2026-12-21

Added `SessionWorker`, `SessionWorkerManager`, `SessionWorkerClassLoader` and `SessionWorkerClassLoaderPolicy` to the generated RoleDeck runtime via the prerelease patcher. Added 7 worker-manager unit tests and 4 class-loading policy tests.

The current test target validates the non-destructive worker-manager contract and the intended parent/child class-loading namespace policy. The worker manager is not yet connected to live MIDlet creation or the existing profile tabs. Phase-1 Android ART proof (two actual class loaders loading the same mutable J2ME class) and the host/worker bridge remain pending.


## Parent-loaded worker bridge SPI checkpoint — 2026-12-21

- Added `SessionWorkerBridge`: parent-loaded Host/Worker/Factory interfaces and an immutable LaunchSpec. Its boundary uses only Android `View`/`Intent`, profile IDs, strings, primitive input values and result arrays; it does not import child-loaded J2ME APIs.
- Added strict factory/worker class-loader identity checks. A factory or worker implementation not defined by the exact profile child loader is rejected. The launch profile ID must match the immutable runtime context.
- Added `SessionWorkerHandle`, which adapts the SPI Worker to SessionWorkerManager and binds initialization, surface access, render focus, host visibility, key/pointer events, Android results, background ticks and stop to that worker's SessionRuntimeScope.
- Added regression tests for path/class-name validation, parent-loader rejection, profile identity, scoped callbacks and worker-local stop. Classloader policy tests now check that the host SPI remains parent-first and the proposed shell entrypoint is child-first.
- Updated `apply_roledeck_prerelease.py` to copy the new templates/tests and fail the patch pipeline if the boundary or tests are missing.

**Status: SPI contract and scoped adapter implemented; production integration remains BLOCKED.** There is still no real child-loaded factory/MIDlet worker, no Activity-side surface/input/result adapter, no removal of parent Activity's typed J2ME calls, and no per-worker replacement for the upstream Process.killProcess lifecycle. Keep RoleSlot as the supported fallback. Android ART class-identity and concurrent live-MIDlet tests remain NOT TESTED.


## Expanded worker boundary audit — 2026-12-21

- Added `tools/audit_worker_host_boundary.py` and five source-audit regression tests. The CI gate scans every pinned Java source and C/C++ native source before any RoleDeck patch is applied.
- The JSON report records parent `MicroActivity` and `ContextHolder` coupling, typed Displayable APIs, static MidletThread lifecycle entry points, process-kill calls, Java-global properties, AppClassLoader data-root/static state, MIDlet property maps, RecordStore manager state, native-created threads, JNI attach calls and JNI-to-Java callback sites.
- The scan hashes each inspected Java/native source file and fails closed on an unexpected upstream revision or missing required boundary source.
- Expanded class-loader policy tests now explicitly assert that `AppClassLoader`, `MicroLoader`, `MidletSystem`, `MIDlet` and `AndroidRecordStoreManager` are child-first worker classes, while the host SPI remains parent-first.

**Status:** audit/tests and CI integration committed; current workflow validation is pending. RMS path behavior is not yet proven under two actual ART child class loaders. Native thread/JNI callback identity is still not bound to a worker. RoleSlot remains the supported live runtime.


## Worker teardown and host callback router checkpoint — 2026-12-21

- Added child-loaded `SessionWorkerLifecycle` with one-time profile binding, exactly-once destruction callback and worker failure reporting.
- Added worker-mode entry guards to the `MidletThread.notifyDestroyed()` and `destroyApp()` source patch. Worker teardown skips Activity finish/relaunch and process-wide kill behavior; the existing RoleSlot path remains unchanged when the child helper is not bound.
- Added a worker-thread uncaught exception handler that clears its static thread references and reports failure + destruction through the Host SPI.
- Expanded manager host pause/resume so every live worker receives the real Android host-visibility event; render focus is still delivered only to the active tab.
- Added `SessionWorkerHostRouter` to map worker-local Activity/permission request codes onto unique Android request codes and route each result back to the originating worker through its scoped handle. Worker termination clears pending route entries.
- Added regression tests for lifecycle failure callback isolation, host pause/resume delivery across workers, Activity/permission request-code remapping and pending-result cleanup.
- The build patcher installs the host router and worker tests and statically checks the lifecycle and routing contract.

**Still BLOCKED:** `MicroActivity` is not yet refactored to use a host-only surface adapter, no production worker factory/entrypoint constructs isolated MIDlets, and no actual Android Activity implements the router platform callbacks. No two-profile ART/RMS/JNI/device validation has been performed. Do not enable worker-mode tabs.


## Exclusive host input routing checkpoint — 2026-12-21

- Extended the parent-safe router target with primitive key and pointer callback methods.
- Added a single focused profile selector. Only the selected worker receives input, and focus is cleared when that worker is detached or destroyed.
- Added regression coverage for no-focus behavior, switching focus between two profiles and removing the focused worker.
- Build patcher validates exclusive key/pointer routing and requires the new regression test.

**Pending:** actual `MicroActivity` input dispatch and tab-selection event must be routed into this API. No device or multi-live-MIDlet validation has been performed.


## Parent worker host controller checkpoint — 2026-12-21

- Added `SessionWorkerHostController` as the parent-side coordinator for worker registration/initialization, selection, exclusive input focus, host pause/resume, Activity/permission result routing, explicit stop, natural termination cleanup, title/failure callbacks and main-thread callback scheduling through a supplied Executor.
- The coordinator registers the worker with the manager and router before calling initialize. Initialization failure runs worker-local cleanup and removes only the partial registration.
- Newly registered workers immediately receive the current host visibility state. A paused host clears input focus; resume restores input focus to the manager's selected profile.
- Natural completion removes the router mapping and uses `SessionWorkerManager.forgetTerminatedWorker`, never calling stop a second time.
- Added `SessionWorkerHostControllerTest` for successful initialization, focus/input, host pause/resume, normal stop, and failed initialization cleanup. The patcher installs and validates this source and test.

**Still not wired into the manifest Activity.** The Activity must construct the controller with a real main-thread Executor and implement HostCallbacks, create child-loader workers from profile DEX paths, attach/detach returned Android Views, forward real platform results/input and set selected tabs. Device/ART and concurrent live MIDlets remain NOT TESTED; RoleSlot is the only supported live runtime.



## Worker profile path resolution checkpoint — 2026-12-21

The successful Run #278 recovery bundle was checksum-verified and its generated source snapshot was inspected read-only. The existing path contract is now encoded in `SessionWorkerProfilePaths`:

- The saved profile ID and `Profile.gamePath` must resolve to an existing direct child of the emulator's `converted/` directory; its `converted.dex` must exist.
- The per-game configuration path is `configs/roles/<profileId>/<gameDirectoryName>/`.
- The MIDlet/RMS data path follows the existing child `AppClassLoader` convention: `data/<gameDirectoryName>/roles/<profileId>/`. The `SessionRuntimeContext.dataDir` remains the common `data/` file-connection root because the MIDlet URI carries the game/profile suffix.
- Internal and external file-connection roots are `fs/c/roles/<profileId>/` and `fs/e/roles/<profileId>/`.
- The emulator, converted-game, configs, and profile-template roots retain their existing shared locations. No save/config folder is created, copied, moved, merged or deleted by the resolver.
- The resolver rejects unsafe IDs, paths outside `converted/`, missing game directories and missing `converted.dex`; it can construct the immutable `LaunchSpec` after the MIDlet entry class is selected.

The patch pipeline now installs the resolver and seven JUnit regression tests for profile separation, path validation, launch-spec inputs and non-mutating behavior.

**Scope limit:** this is a path-resolution foundation only. It does not implement the child-loaded MIDlet factory, construct `MicroLoader`, wire `MicroActivity`, or enable worker tabs. Those integration gates remain blocked; the existing RoleSlot process remains the only supported live-MIDlet path until the host/worker boundary and Android ART tests pass.



## Parent MicroActivity worker-host adapter checkpoint — 2026-12-21

The manifest-declared, parent-loaded `MicroActivity` now implements the parent-safe `SessionWorkerHostController.HostCallbacks` contract and exposes an explicit `installWorkerHostController(SessionWorkerManager)` entrypoint.

The adapter provides:
- A main-thread executor backed by `runOnUiThread`.
- Parent Android `Context` for child `ContextHolder` binding.
- Active-profile title updates and attach/detach of the worker's parent-visible Android `View` in the existing `displayableContainer`.
- Worker-specific Activity-result and permission-request callbacks, with unique host request-code routing through the existing controller/router.
- Focused key-event dispatch to the active worker.
- Host pause/resume notification and worker-local stop during controller-owned Activity teardown.
- Explicit separation from the original RoleSlot path: when no controller is installed, the original parent `MidletThread` lifecycle and teardown remain unchanged.

The controller is **not installed by the existing RoleSlot launch path** and no live tab automatically creates a child worker. This commit makes the Android host callback endpoint available, but does not make multiple MIDlets safe to run concurrently.

### Remaining worker-factory blockers found by source inspection

Before creating a production MIDlet worker factory, the pinned runtime needs two critical loader/property changes:

1. In the `FULL_EMULATOR` build, `MicroLoader.loadMIDlet()` creates an `AppClassLoader` whose parent is `context.getClassLoader()` (the parent Activity loader), not the profile's `SessionWorkerClassLoader`. That nested loader can therefore resolve J2ME classes from the parent and bypass child-worker class identity. The worker loader must become the parent of the game-specific AppClassLoader, while the RoleSlot fallback keeps its existing parent.
2. `MicroLoader.applyConfiguration()` and MIDlet code use `java.lang.System.setProperty/getProperty`. `java.lang.System` is a process-wide platform class, not child-loaded, so profile-specific system properties can leak between workers. The `MidletSystem` map is child-local but falls back to global `System.getProperty`. Property isolation needs a documented compatibility layer or DEX call-site rewrite; worker mode must not run arbitrary concurrent MIDlets until that boundary is covered.

Also required: initialize the worker's profile/config/RMS path from `SessionRuntimeContext` rather than relying on the parent Activity's `RoleSessionContext`; classify the M3G/JNI and native-thread state before claiming multi-worker compatibility.

**CI and device status:** host adapter source/build validation is pending the next CI run. Android ART tests, two-concurrent-MIDlet tests, and physical-device validation remain **NOT TESTED**. RoleSlot stays the supported live-session path.

## Armageddon tab persistence audit + nested loader fix — 2026-12-21

- Static inspection of the supplied Armageddon APK found its key tab pattern: each tab owns a `J2meContext`, `MidletThread`, `EventQueue` and `Display`; a normal tab switch changes current context and render surface without calling `pauseApp()` or destroying the outgoing MIDlet.
- Inactive tabs suppress Canvas rendering and use a low FPS cap. This keeps game logic running while reducing drawing cost; it does not mean unlimited memory or process immortality. The reference app also destroys all contexts from `onDestroy()` and retains process-global property/static-state risks.
- RoleDeck now selects the nested game `AppClassLoader` parent explicitly: worker mode inherits from the exact `SessionWorkerClassLoader` that defined `MicroLoader`; legacy RoleSlot mode still inherits from the Activity context loader. Added three regression tests and patch-pipeline assertions.
- This closes one known factory blocker only. Production worker creation, Java System-property isolation, RoleSessionContext/AppClassLoader data-root isolation, native/JNI concurrency audit and Android ART/device tests remain BLOCKED or NOT TESTED. Keep worker tabs disabled and preserve RoleSlot fallback.


## Worker-local System properties and profile RMS paths — 2026-12-21

- Added a child-loaded `SessionSystemProperties` overlay backed by an initial platform-property snapshot. In worker mode, `MidletSystem` implements worker-local get/set/clear/getProperties/setProperties; RoleSlot mode retains process System semantics.
- Extended the JAR-to-DEX ASM visitor to redirect the full Java System property API (both getProperty overloads, setProperty, clearProperty, getProperties and setProperties), including injected character-encoding lookups. Added property-store and bytecode rewrite JUnit tests, and CI now runs `:dexlib:test`.
- `MicroLoader` resolves the config profile, MIDlet file-connection roots and system defaults from `SessionRuntimeContext`; `AppClassLoader.setDataDir()` resolves RMS at `data/<game>/roles/<profileId>`. MIDlet protocol and Siemens file APIs use the worker facade.
- Old `converted.dex` may lack the new bytecode rewrites; worker launch must add a version/compatibility gate or reconvert before it is safe to load. Production worker factory, native/JNI/global-state audit and Android ART concurrent-session validation remain NOT IMPLEMENTED / NOT TESTED. RoleSlot remains the live runtime path.
