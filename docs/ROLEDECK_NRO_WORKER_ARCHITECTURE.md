# RoleDeck NRO-style worker/session architecture RFC

**Status:** Proposed architecture; implementation not yet complete  
**Target branch:** `feature/roledeck-studio-clean-runtime`  
**Source baseline:** pinned J2ME-Loader revision `4c6da8438d9226973820b3de902f35efc225d952`  
**Decision:** Replace the 32-Android-process-per-profile model as the long-term session architecture with one host Activity and NRO-style per-profile runtime workers.

## 1. Goal

Adopt the behavior demonstrated by NRO V5's session deck:

- Every saved game tab maps to a persistent session worker.
- A central session manager owns worker registration, selection and lifecycle.
- Selecting a tab activates that worker and gives it the render/input focus; it does not launch a second copy of the game.
- Inactive workers remain registered and can receive bounded background-update ticks when their game/runtime supports it.
- The selected worker's surface is attached to the single visible game host. Inactive workers do not draw into the visible surface.
- Manager, Add Profile, Game Vault and tab selection are navigation operations, not game-stop operations.

This is a clean-room adaptation of the NRO behavior, not a copy of NRO's LibGDX worker code. The runtime and API boundaries are different.

## 2. Why the current design is not sufficient

The existing RoleDeck architecture assigns a dedicated `:roleN` Android process and `RoleSlotNActivity` task to each live profile. A task switch therefore does not equal an in-process worker switch.

The current code has several structural limitations:

1. `SessionLaunchManager.isLaneRunning()` discovers lanes through `ActivityManager.getRunningAppProcesses()`. `SessionRecoveryTracker` then marks a profile Interrupted after a missing observation plus the confirmation window. Android documents that process-list API as intended for debugging or user-facing process-management UIs, not as a reliable application control plane.
2. `RoleDeckKeepAliveService` is declared in the default application process. It does not turn each separate `:roleN` process into a foreground-service process.
3. `MicroActivity.onDestroy()` calls `MidletThread.destroyApp()`; the current thread implementation has a delayed `Process.killProcess(Process.myPid())` path. `RoleSlotActivity` also kills its process after an explicit finish. A runtime worker cannot use process termination as its per-session cleanup.
4. J2ME Loader has process-global runtime state. Multiple MIDlets cannot safely share the current parent-loaded runtime classes without isolation.

The latest phone screenshot shows multiple saved profiles becoming Interrupted even though the device reports normal thermal status and substantial available RAM. The screenshot alone cannot prove whether each missing process was reclaimed or incorrectly detected; the new design removes per-tab Android-process liveness as the session model.

## 3. Static runtime isolation inventory

The pinned source snapshot was inspected read-only. Important mutable/singleton state includes:

| Area | Current process-global state | Worker requirement |
|---|---|---|
| `AppClassLoader` | Singleton loader, ZIP resource handle, data directory and old resource directory | One loader/resource scope per worker |
| `MidletThread` | One static thread instance and one global start-after-destroy slot | One worker-owned MIDlet thread and lifecycle |
| `Display` / `EventQueue` | Singleton Display, one shared event queue and pointer state | Per-worker display/event queue |
| `ContextHolder` | Current Activity, virtual keyboard, display, result listeners and vibration state | Per-worker context plus a shared host bridge |
| `MIDlet` / `MidletSystem` | Static MIDlet app properties and system property map | Per-worker property state |
| `Canvas` | Static graphics/render configuration, FPS counters and frame accounting | Per-worker renderer configuration and frame state |
| `RecordStore` | Static Android RecordStore manager | Per-worker manager rooted in that profile's existing RMS directory |
| `ImplFactory` and media APIs | Singleton implementation registry and static media plugin registry | Per-worker registry or explicitly shared immutable services |
| `MicroLoader` / `Config` | Static sound bank and process-level path/property assumptions | Explicit worker-scoped paths and settings |
| `MicroActivity` | Android Activity, currently coupled to parent-loaded `Displayable` and `Canvas` types | One parent-loaded host Activity using a narrow bridge to worker-loaded MIDP objects |

Native/JNI-backed APIs (notably M3G and audio paths) require a separate audit for process-global handles and thread-safety before declaring all game titles concurrently supported.

## 4. Target components

### 4.1 Parent-loaded Android host

A single manifest-declared Activity remains the Android UI/task host. It owns the screen, toolbar, keyboard/screenshot/menu actions and the active display container. It does not own a single global MIDlet.

### 4.2 SessionWorkerManager

A process-local registry keyed by immutable profile ID:

- `register(profile, worker)`
- `select(profileId)`
- `activeWorker()`
- `pauseWorker(profileId, reason)`
- `resumeWorker(profileId)`
- `removeWorker(profileId, explicitUserStop)`
- `scheduleBackgroundUpdate(worker, budget)`

Tab switching changes the active worker and visible surface. It must not call `destroyApp()`, release the worker's class loader, delete its files, or create a replacement worker.

### 4.3 SessionWorker

Each worker owns:

- immutable profile ID, game identity and per-profile configuration;
- an isolated runtime ClassLoader;
- a worker-scoped `MicroLoader`, `MidletThread`, MIDlet, `Display`, event queue and Canvas/render context;
- a per-profile app-data and RMS root;
- a worker lifecycle state (STARTING, ACTIVE, INACTIVE, PAUSED, STOPPED, FAILED);
- its render surface and background-update budget.

A worker is STOPPED only after an explicit stop/close or an actual MIDlet destroy notification. It is not marked Interrupted because another tab became active.

### 4.4 Runtime ClassLoader boundary

Use one child-first runtime loader per worker. It loads the J2ME/MIDP/vendor API and engine classes (including their mutable static state) separately for each worker. It delegates Android framework classes, AndroidX and a small parent-loaded host SPI to the application class loader.

The manifest-declared Activity must remain parent-loaded; Android activities cannot be instantiated as arbitrary dynamically loaded worker classes. The worker communicates with the host through a stable parent-loaded bridge that exposes Android-safe values such as `View`, lifecycle messages and input events. J2ME classes such as `Displayable` and `Canvas` never cross the boundary as parent-loaded Java types; the host treats them as opaque worker objects.

The runtime loader must be able to read both the installed engine bytecode and the selected game's converted DEX/JAR. Its delegation rules must be tested against game/vendor namespaces before enabling the worker runtime by default.

### 4.5 Per-worker storage

Retain the existing profile IDs and storage mapping. Each worker's RMS/private data remains rooted under the existing profile-specific path. The migration must not copy, merge or rename any profile save directory. The old `:roleN` process path remains available as a rollback path until worker-mode verification passes.

## 5. NRO-style switching contract

For `select(A) -> select(B)`:

1. The manager marks A inactive and disables A's rendering to the visible host surface.
2. A remains registered with its MIDlet, class loader, RMS manager and game objects intact.
3. If A's API/title needs background updates, it receives only the worker's bounded scheduler tick; it does not render to the active screen.
4. The manager applies B's context and input mapping, attaches B's surface and makes B the only visible renderer.
5. No Android Activity is created for B if B already has a worker.
6. Switching back to A reattaches the existing A surface/context; it does not run a new MIDlet constructor or `startApp()` unless A itself was explicitly paused.

Manager, Add Profile and Game Vault follow the same non-destructive host-navigation contract.

## 6. Memory and background policy

- Saved tabs remain uncapped as metadata.
- Live workers are limited by actual memory, renderer/native resource and thermal budgets, not by a hard-coded 32 process-lane count.
- Background render is disabled for inactive workers. Background update frequency is bounded and worker opt-in/capability-aware.
- Low-memory pressure may require refusing a *new* worker. It must not silently label existing workers Interrupted.
- If the operating system terminates the entire RoleDeck process, all in-memory workers are lost. The app can restore profiles and game-owned RMS saves, but cannot promise recovery of unsaved in-memory game state unless a particular game implements a supported checkpoint mechanism.

## 7. Implementation phases and gates

### Phase 0 — Stop false session-state transitions
- Change process discovery from a boolean to RUNNING / NOT_RUNNING / UNKNOWN.
- Do not infer process death from a debugging-only process list result.
- Add a worker/process heartbeat with a conservative stale timeout.
- Keep `Interrupted` reserved for verified process/worker loss; `UNKNOWN` must not rewrite profile state.

### Phase 1 — Host/worker SPI and loader proof
- Introduce the parent-loaded `SessionWorkerBridge` and host-side Activity adapter.
- Prove two child runtime loaders can load the same mutable J2ME class as distinct `Class` objects.
- Test isolated MIDlet properties, Display, Canvas settings, event queues and RMS roots.
- Verify game classes can see Android APIs through parent delegation and cannot resolve a different worker's J2ME classes.

### Phase 2 — Worker-owned lifecycle
- Move MIDlet creation, start/pause/resume/destroy and error reporting into a worker object.
- Remove process-kill calls from per-worker destroy/notify paths.
- Keep explicit Stop scoped to one worker.
- Route Canvas/View/input and Activity result callbacks through the host bridge.

### Phase 3 — NRO-style session manager and render focus
- Register multiple workers in one host process.
- Switch the active worker without Activity/task creation or MIDlet restart.
- Suppress inactive render and schedule bounded background updates.
- Keep toolbar/title/monitor state bound to the selected worker.

### Phase 4 — Compatibility and migration
- Test 2, 4, 8 and higher concurrent workers with different games, the same game in different profiles, and varied renderer modes.
- Audit M3G/JNI, audio, media, Bluetooth/network and global Java System properties.
- Run memory/thermal tests and background/foreground/whole-process-restart tests.
- Preserve a rollback path to existing RoleSlot mode until acceptance gates pass.

## 8. Required acceptance tests

1. Create 15 saved profiles; saved metadata does not consume runtime workers.
2. Start at least 2 different MIDlets; alternate tabs 100 times; neither MIDlet is recreated or marked Interrupted.
3. Add a profile while two games are live; both workers remain registered and unchanged.
4. Open Manager and Game Vault while workers are live; return to each exact game screen without a new MIDlet launch.
5. Confirm the active worker alone renders to the visible surface; inactive workers are not drawing over it.
6. Confirm each worker has isolated app properties, display state, keyboard mapping, renderer config, files and RMS.
7. Explicitly stop worker B; worker A continues unaffected.
8. Verify a full Android process kill is reported as whole-app recovery, not as a claim that unsaved game RAM state was preserved.

## 9. Current status

- NRO behavior reference: visually audited from the supplied session-deck recording and the earlier static NRO V5 audit.
- J2ME runtime static-state inventory: source-audited.
- NRO worker runtime in RoleDeck: **NOT IMPLEMENTED**.
- Current 32-process RoleSlot architecture: retained only as the existing fallback while the worker runtime is built and validated.
- Production safety: no PR merge, release publishing, save migration or original JAR changes are authorized by this RFC.


## Phase-1 implementation checkpoint — worker primitives

The following executable foundation is added to the RoleDeck source tree:

- `SessionWorker`: parent-loaded contract for a profile worker and its host-visible render surface.
- `SessionWorkerManager`: persistent worker registry; tab selection changes render focus only; adding a worker does not disturb the active worker; inactive workers can receive explicit bounded update ticks; explicit Stop is scoped to the requested worker.
- `SessionWorkerClassLoader`: Android DexClassLoader wrapper that searches the selected game's DEX before the installed engine APK. Android/AndroidX/host application classes remain parent-loaded; mutable MIDP/J2ME and known vendor APIs are child-first.
- Seven manager unit tests and **seven** class-loading policy tests.
- The existing RoleSlot launch path is deliberately unchanged. The new worker primitives are not yet connected to MIDlet creation, the Android host Activity, display/input routing or RMS.

This checkpoint proves the manager contract and class-loading namespace policy compile and pass local JVM tests. It does **not** yet prove two live MIDlets can run concurrently in one process. A real loader proof must next load the same runtime class through two worker loaders and confirm distinct Class identities and isolated static state on Android ART.

## Class-loading boundary correction — Phase-1 follow-up

The first policy draft treated unknown application classes as parent-first. That would prevent games whose converted DEX uses ordinary packages such as `com.example.game`, `net.vendor.game`, `org.example.game` or the default package from being discovered by the worker loader. The policy now tries the worker path first for every non-platform, non-host class; the path order remains game DEX first, then the installed engine APK, with parent fallback when the class is absent.

Manifest-declared host components remain parent-loaded, including `MicroActivity` and `NotificationBroadcastReceiver`. Android/AndroidX, Java/Kotlin platform APIs, Google/Android libraries and the RoleDeck host application remain parent-loaded.

**Known isolation blocker:** `ru.playsoftware.j2meloader.*` is still parent-loaded to preserve host Activities, services, resources and the `SessionWorker` bridge identity. This also leaves mutable engine state such as `config.Config` shared in the parent loader. Do not enable worker-mode MIDlet creation until host components are separated from session-owned engine configuration and that configuration is passed explicitly per worker.

The seven class-loading policy tests cover arbitrary game package names, worker-loaded MIDP and optional J2ME APIs (`javax.bluetooth`, `javax.obex`, `javax.wireless.messaging`), parent-loaded Java SE APIs and host components, and the explicit Config blocker. They validate the policy contract only; they are not an Android ART two-loader identity test and do not demonstrate concurrent live MIDlets.


## Per-profile runtime context scope — Phase-1 follow-up

The worker foundation now includes an immutable `SessionRuntimeContext` and a nestable `SessionRuntimeScope`:

- The context carries the profile ID plus explicit absolute paths for emulator, data, config, profile, converted-game, internal/external file-system and per-game config roots. It validates the profile identifier and refuses relative paths. It does not create or migrate directories.
- The scope binds a context to one thread, restores any previous context on close, and provides `Runnable` and `Callable` wrappers for executor, timer and event-queue callbacks. It intentionally uses a plain `ThreadLocal`; child threads do not silently inherit a profile's state.
- `SessionWorker` now exposes its immutable context. `SessionWorkerManager` binds that context around render, host visibility, background-update, stop and render-surface callbacks, and rejects a context whose profile ID does not match the worker ID.
- The build patcher routes `Config` filesystem getters through the active context while retaining the existing process-global defaults for host/UI operations and the RoleSlot fallback. The profile-specific game config helper uses the scoped app-config path only when its profile/game identity matches.

The new regression tests cover safe profile IDs and absolute paths, nested scope restoration, exception cleanup, cross-thread isolation, callback wrappers, and manager callback binding. The expected suites are nine manager tests, seven class-loader policy tests, three runtime-context tests and nine runtime-scope tests.

**This does not yet prove concurrent MIDlets.** No production worker implementation currently creates a `SessionRuntimeContext` from a saved profile or proves that every MIDlet callback enters the correct scope. The build patcher now wraps several known thread/executor/timer boundaries, but these are only the audited paths listed below; they do not establish full runtime propagation.

The `Config` path values are only one part of the state inventory. `AppClassLoader`, `MidletThread`, `Display`/`EventQueue`, `ContextHolder`, MIDlet properties, `Canvas`, `RecordStore`, media/native APIs and process-global Java properties still need worker ownership or explicit isolation. The RoleSlot process path remains the only supported live-session implementation until those gates pass and Android ART/device tests confirm two-worker separation.


### Asynchronous callback propagation checkpoint

The build patcher now captures and restores the worker context at these audited dispatch boundaries:

- `MidletThread` captures the context before its `HandlerThread` starts and binds it for the looper's full lifetime.
- `EventQueue.startProcessing()` wraps the per-worker queue loop when a worker context is present.
- `ViewHandler.postEvent()` and `postDelayed()` wrap Android main-looper callbacks with the context that scheduled them.
- `BasePlayer` and `SynthPlayer` capture the context when created and bind it on their media-listener executor threads.
- `CameraController` binds its CameraX analysis/capture executor; `OpglGraphics` binds its optional GL command executor.
- `FpsCounter` wraps its periodic TimerTask with the context that created it.
- The optional Bluetooth discovery timeout thread and location-provider polling thread capture the caller's context.
- `VirtualKeyboard` binds its dedicated `HandlerThread` for the complete message loop.

The new `SessionRuntimeScope.wrapIfBound(...)` helpers preserve the original RoleSlot behavior when no worker context exists. Runnable executor callbacks and TimerTask callbacks are tested for both scoped and unscoped cases.

**Known remaining gaps:** this is not a complete async call graph. Native detached JNI threads (including the MMAPI player listener callback), Android framework-owned BroadcastReceiver/NMEA callbacks, RxJava scheduler callbacks, M3G/JNI render callbacks, third-party/native audio callbacks and other runtime-created threads still need explicit context entry points or a declaration that they are process-shared/unsupported. The current MIDlet destroy path still has process-kill behavior and must be replaced before a worker can be safely stopped independently.

The next source-audit gate is to enumerate all runtime-created asynchronous work and classify each callback as worker-scoped, immutable/shared, or unsupported. Worker mode must remain disabled until the complete callback map, callback cleanup and per-worker lifecycle are verified.


## Optional Java ME API loader boundary correction

The first worker loader policy treated every non-MIDP `javax.*` package as Java SE parent-first. The pinned upstream runtime contains Java ME optional API implementations outside `javax.microedition.*`, notably `javax.bluetooth` (JSR-82) and `javax.obex`; the repository also contains `javax.wireless.messaging` API types. These are now child-first worker namespaces. Java SE packages that must preserve platform identity—such as `javax.crypto`, `javax.net`, `javax.security` and `javax.sql`—remain explicitly parent-first.

Regression tests cover both sides of the boundary. This is a class identity policy correction only; Bluetooth radio state, OBEX sockets, WMA permissions, native callbacks and per-worker resource cleanup still need separate audits before live worker compatibility can be claimed.


## Parent-host / child-runtime ABI gate — not yet integrated

The pinned `MicroActivity` source confirms a hard class-identity boundary that the current worker primitives do not solve:

- The manifest-declared `javax.microedition.shell.MicroActivity` must remain in the Android application ClassLoader.
- That parent-loaded Activity directly imports and stores `Canvas` and `Displayable`, calls `ContextHolder.setCurrentActivity(this)`, calls static `MidletThread.create/resumeApp/pauseApp/destroyApp`, and exposes `setCurrent(Displayable)` / `getCurrent(): Displayable`.
- The worker policy correctly child-loads `javax.microedition.lcdui.Displayable`, `Canvas`, `ContextHolder` and `MidletThread` so their mutable static state can be separated. Those child definitions are distinct from the parent definitions referenced by `MicroActivity`.
- Therefore a worker-loaded `Displayable` cannot be passed to the parent's typed `MicroActivity.setCurrent(Displayable)`; parent Activity lifecycle methods would also call the parent `MidletThread` singleton rather than the selected worker's thread. The parent and child `ContextHolder` copies likewise do not share the current Activity/keyboard/display reference.

**Required bridge before integration:** introduce a parent-loaded host SPI whose signatures contain only parent-owned Android types (for example `View`), stable IDs, primitives and opaque `Object` handles. The child worker owns the MIDP `Displayable`, MIDlet and lifecycle and exposes its current Android render `View` through that SPI. `MicroActivity` must delegate title, surface attach/detach, lifecycle, input, Activity-result and permission callbacks through the active worker bridge; it must not cast child objects to parent J2ME types or call the parent runtime singleton. The bridge identity must be parent-loaded and shared by every worker.

Per-worker stop also remains blocked: the pinned `MidletThread` source contains delayed `Process.killProcess(Process.myPid())` paths in its destroy/relaunch flow. Those calls must be removed from worker-scoped destruction and replaced with worker-owned cleanup, while preserving the RoleSlot fallback behind its existing path.

Until the host bridge, Activity lifecycle routing, worker-local context callbacks, Display/Canvas input ownership, RecordStore path validation and worker-scoped destroy are implemented and tested together, the only supported live MIDlet route remains the existing RoleSlot process fallback. The current CI APK only validates compilation, unit tests and package structure; it does not instantiate two worker ClassLoaders or run two MIDlets concurrently on Android ART.


## Parent-loaded host bridge SPI checkpoint — 2026-12-21

The next implementation step adds a concrete parent-loaded API boundary without moving the manifest Activity or enabling worker-mode launch:

- `SessionWorkerBridge.Host` exposes only profile IDs, strings, Android `Intent`, permission arrays and request codes. It does not expose the Activity instance.
- `SessionWorkerBridge.Worker` returns an Android `View` for rendering and accepts primitive key/pointer input plus platform-safe Activity/permission result values. MIDlet, Displayable, Canvas, Display and ContextHolder types are prohibited from this boundary.
- `SessionWorkerBridge.Factory` is the parent-loaded interface implemented by a factory class that must be defined by the exact worker ClassLoader.
- `LaunchSpec` carries the immutable `SessionRuntimeContext`, a main class name and validated absolute paths for converted game DEX, optimized DEX output and optional native libraries.
- `createWorker(...)` rejects a factory or worker implementation that resolves from the parent loader, rejects a missing/wrong SPI implementation and rejects profile-ID mismatches.
- `SessionWorkerHandle` adapts the bridge worker to the existing manager contract. Initialization, render-surface access, host visibility, key/pointer input, Activity/permission results, background ticks and explicit stop all enter the worker's `SessionRuntimeScope`.
- The build patcher now copies the bridge/handle templates and their regression suite into the generated Android application. Class-loader tests assert that the parent SPI remains parent-loaded while the planned `javax.microedition.shell.RoleDeckWorkerEntrypoint` is child-first.

The executable contract is now present, but the production bridge is **not yet wired**: no production `RoleDeckWorkerEntrypoint` factory constructs a child-owned `MicroLoader`/MIDlet, the host Activity does not yet attach/detach the returned Android View or route real input/results, and no parent Activity adapter is installed. The pinned `MicroActivity` source still has parent-typed Displayable/Canvas and ContextHolder/MidletThread references; the host must be refactored to call only this SPI before child MIDP objects are safe.

The worker `stop()` method contract forbids killing the host process, but upstream `MidletThread.destroyApp()` still contains process-kill behavior. No production worker stop path has been implemented. Do not connect `SessionWorkerManager` to live tabs yet; RoleSlot remains the only supported live-session path.


## Expanded Java/RMS/native boundary audit — 2026-12-21

The read-only CI inventory now covers all pinned Java source files plus native C/C++ sources, including:

- Parent Activity typed references, `ContextHolder.getActivity()`, typed `Displayable` APIs, and static `MidletThread` lifecycle call sites.
- Process-kill calls, process-global `System.setProperty()` writes, `ContextHolder` static Activity/display/keyboard state, and `MidletSystem` / `MIDlet` property maps.
- `AppClassLoader` static singleton/resource/data-directory fields and all `AppClassLoader.getDataDir()` call sites. `AndroidRecordStoreManager` uses this path for its .rsh/.rsr files, so worker-owned RMS requires each profile to resolve the correct AppClassLoader/data root; manager static state must also be child-loader-owned.
- Native `std::thread` / `pthread_create`, JNI `AttachCurrentThread`, and Java callback invocation sites, including the MMAPI PlayerListener path.

The inventory also records SHA-256 hashes for inspected source files. It is a line-oriented regex inventory, not AST parsing, JNI registration analysis or a complete call graph. A clean inventory means only that the scan completed against the pinned revision. It does not prove safe worker isolation or successful device execution.


## Worker-local teardown, crash reporting and host request routing — 2026-12-21

The parent/child boundary now includes the following additional executable primitives:

- `SessionWorkerLifecycle` is copied into the child-loaded `javax.microedition.shell` namespace. A worker binds one profile ID and one parent `Host` callback after its factory/worker class-loader identity checks pass.
- `MidletThread.notifyDestroyed()` and `destroyApp()` receive worker-mode entry guards. In worker mode, destruction avoids `Activity.finish()`, MIDlet relaunch and the process-wide ForceDestroyTimer/`Process.killProcess()` path; the legacy path remains unchanged when no child worker is bound.
- The worker-mode `destroyApp()` path reads the child-loaded `Display` current displayable and sends the Canvas end-key events before posting the child MIDlet DESTROY message.
- A worker thread uncaught-exception handler clears its child `MidletThread.instance` and `startAfterDestroy` references, reports the error to the parent Host, and reports one worker-destroyed callback. Host callback exceptions are contained so a failed host callback does not become an app-process failure.
- `SessionWorkerManager.onHostPaused/onHostResumed` now notifies each non-failed worker through `onHostVisibilityChanged`, while render focus remains restricted to the selected worker. Tab switching still changes render focus only and does not invoke host pause/resume.
- `SessionWorkerHostRouter` allocates unique Android request codes for worker Activity and runtime-permission requests, retains the originating profile and original worker request code, and routes results back through the selected handle's scoped callback. Worker destruction removes its pending request mappings.

These are still **host/worker boundary primitives, not end-to-end Activity integration**. No production child-loaded factory/worker entrypoint is supplied; the manifest `MicroActivity` still owns typed J2ME UI paths and has not been converted to a host-only Activity adapter. The Android Activity must still implement `SessionWorkerHostRouter.PlatformCallbacks`, attach/detach the returned Android `View`, route actual Activity/permission results and input, and coordinate completion with the manager. Keep RoleSlot as the supported live-session path.


## Host request router and natural worker cleanup — 2026-12-21

- `SessionWorkerHostRouter` now stores only a parent-safe `WorkerResultTarget` interface, implemented by `SessionWorkerHandle`. This keeps the router free from child MIDP/J2ME types and permits the JVM routing tests to use inert parent-owned targets.
- The Activity's `PlatformCallbacks` implementation remains outstanding. It must marshal title/failure/destruction notifications onto the UI thread, invoke Android's Activity-result/permission APIs with the router-issued host request codes, attach/detach each returned Android `View`, and route the corresponding callbacks back to this router.
- On a natural worker-destroy callback, the router removes that worker's pending Android request mappings. The Activity adapter must then call `SessionWorkerManager.forgetTerminatedWorker(profileId)` (not `stop(profileId)`), because the MIDlet has already ended itself. A user-requested stop still uses `stop(profileId)`.
- The router allocates distinct host request IDs per outstanding request and translates each result back to the worker's original request ID. Destroying one worker clears only that worker's outstanding mappings; remaining profiles retain their routes.

The router and cleanup methods are JVM/build-tested only after the current CI run completes. They do not constitute an Activity implementation or two-profile Android runtime validation.


## Exclusive input-focus routing — 2026-12-21

The parent-loaded `SessionWorkerHostRouter` now tracks one focused profile. The host Activity (through its future manager adapter) must update `setInputFocus(manager.activeProfileId())` whenever a tab changes. Key and pointer callbacks are delivered only to that target; with no focus they return unhandled. Detaching or destroying the focused worker clears input focus so no stale worker receives later input. The bridge tests cover two profiles, focus switching and focused-worker destruction.

This remains a router primitive. The manifest Activity still needs to forward real Android key/touch events and update router focus when `SessionWorkerManager.select(...)` changes active profile; that wiring has not been performed.



## Verified profile-path resolver checkpoint — 2026-12-21

The Run #278 recovery bundle's source snapshot was checksum-verified before inspection. The RoleDeck profile path resolver now follows the source-backed layout rather than inventing a second storage convention:

- `converted/` remains the shared converted-game root; the selected profile's game directory must be its direct child and contain `converted.dex`.
- `configs/roles/<profileId>/<gameDirectoryName>/` is the profile-specific graphics/key configuration directory.
- The shared `data/` URI root resolves to the existing per-game/profile RMS directory `data/<gameDirectoryName>/roles/<profileId>/`, matching child `AppClassLoader.setDataDir()` and the MIDlet `file:///sys/...` convention.
- `fs/c/roles/<profileId>/` and `fs/e/roles/<profileId>/` remain independent roots for the profile's internal and external file-connection drives.
- Existing emulator root and templates remain shared. Resolution validates canonical paths and does not create or migrate any user directories.

`SessionWorkerProfilePaths` can prepare a validated `LaunchSpec` once a MIDlet class is selected. It is installed by the patch pipeline with seven JVM regression tests. This remains a launch-input foundation only: no production worker factory exists yet, and the manifest `MicroActivity` still uses the legacy typed J2ME path. Keep worker launch disabled and RoleSlot as the fallback until the Activity bridge, worker lifecycle, RMS/JNI isolation and Android ART concurrency gates are complete.



## Parent Activity host adapter — integration checkpoint

The manifest `MicroActivity` now implements the parent-loaded `SessionWorkerHostController.HostCallbacks` interface. It can explicitly install the controller with a main-thread Executor and exposes callbacks for:
- Android Context binding;
- parent-visible View attach/detach in the existing display container;
- active worker title and failure notifications;
- Activity-result and permission APIs;
- focused key input;
- host pause/resume and worker-local teardown.

The adapter is dormant by default. The current RoleSlot intent path does not install the controller, and its legacy MIDlet loading/teardown path remains unchanged when no controller is present. No child worker factory or automatic profile-tab launch is enabled by this integration step.

## Newly confirmed production factory blockers

Source inspection of the exact pinned runtime found:
- `MicroLoader.loadMIDlet()` originally created the nested game `AppClassLoader` with `context.getClassLoader()` as parent, which bypassed the profile worker loader. The current candidate changes this to `SessionWorkerClassLoaderPolicy.nestedAppClassLoaderParent(...)`: worker mode uses `MicroLoader.class.getClassLoader()` (the exact profile `SessionWorkerClassLoader`), while legacy RoleSlot mode retains `context.getClassLoader()`. Three JUnit tests cover worker identity, legacy preservation and fail-closed null handling. Android ART identity remains NOT TESTED.
- The candidate `MidletSystem` now uses a child-loaded `SessionSystemProperties` snapshot in worker mode. Converted MIDlet bytecode routes `System.getProperty` (both overloads), `setProperty`, `clearProperty`, `getProperties` and `setProperties` through the facade; converter-injected charset lookup uses it too. `MicroLoader` seeds worker defaults without writing process-global properties. Legacy RoleSlot mode still delegates to ordinary System properties. ASM/store regression tests are added; pre-existing `converted.dex` may need re-conversion before worker launch because old DEX may lack these rewrites.
- `AppClassLoader.setDataDir()` and `MicroLoader.init()` now use the worker's immutable `SessionRuntimeContext` for the per-profile RMS root, config profile ID and `file:///sys/.../roles/<profileId>` URI. Legacy RoleSlot mode still falls back to `RoleSessionContext`. Actual worker launch under ART remains NOT TESTED.
- M3G/JNI/native-created threads and callbacks need a separate process-level concurrency audit.

The nested AppClassLoader parent, profile-scoped RMS/config paths and worker-local Java System-property overlay now have JVM/ASM regression coverage, but remain prerequisites rather than a production worker factory. Existing converted DEX compatibility, native/JNI/global renderer state, worker construction and Android ART concurrency tests remain open. Do not infer full runtime isolation merely from the outer DexClassLoader policy.


## Armageddon reference-app tab lifecycle audit — 2026-12-21

The supplied `J2ME-ARMAGEDDON-3.2.32-TAB-MANAGEMENT-ALIGNED-UNSIGNED_sign.apk` was inspected statically (archive integrity check, manifest and partial JADX source output); its code was never executed. JADX reported decompilation errors, so findings below are limited to readable source and manifest entries, not a claim of complete decompilation.

- `J2meContext` stores a separate context object per tab, including its `Display`, `EventQueue`, `MidletThread`, app class-loader reference, virtual keyboard, UI handler and active connections. A context registry and `InheritableThreadLocal` bind work to the selected runtime context.
- `SplitScreenActivity` starts a `MidletThread` with its tab context. Normal tab selection detaches the previous view, registers the chosen `J2meContext`, and attaches that tab's current view. The selection path does not call `pauseApp()` or `quitAndDestroy()` on the outgoing tab.
- The inactive-tab policy marks background contexts and `Canvas.shouldSkipRender()` suppresses drawing for background tabs. The implementation also reduces the tab FPS policy to a low cap (normally 8 FPS or less). This preserves MIDlet execution while reducing render cost; it is not the same as suspending or checkpointing a MIDlet.
- `onPause()` does not destroy each MIDlet, but `onDestroy()` iterates through contexts and explicitly calls `quitAndDestroy()` and `release()`. A foreground service exists in the same dedicated `:midlet` process, but this does not prove immunity from Android/OEM process reclamation or guarantee unlimited concurrent sessions.
- The reference still writes some game settings to process-global `java.lang.System` properties and has other static runtime state. Therefore its overall implementation is not a safe copy-and-paste template for isolated workers.

**RoleDeck adoption:** keep the existing `SessionWorkerManager` contract that changes render focus without pausing/destroying inactive workers, and add the nested `AppClassLoader` parent fix above. Do not enable worker tabs until the remaining property/config/RMS/native boundaries and real ART multi-worker tests pass. The existing production RoleSlot runtime remains the supported path in this build.


## Worker-scoped properties and profile data paths — candidate checkpoint

`MidletSystem` is now backed by a `SessionSystemProperties` snapshot in worker mode. The store has independent property read/write/clear and map replacement semantics. Converted MIDlet bytecode redirects the Java System property APIs, including automatic charset lookup, to the child-loaded facade; `MicroLoader`, MIDlet protocol lookup and the Siemens file API also use that worker-local property view. Legacy RoleSlot mode retains process System behavior.

`MicroLoader.init()` selects profile configuration from `SessionRuntimeContext`; file-connection URIs use `/roles/<profileId>`; `AppClassLoader.setDataDir()` maps RMS to `data/<gameDirectoryName>/roles/<profileId>`, matching `SessionWorkerProfilePaths`.

Existing `converted.dex` generated before this bytecode instrumentation may not contain the new rewrites. A future worker factory must reject, safely migrate or reconvert stale DEX before loading it. This candidate does not enable worker tabs and does not claim Android ART class identity, native/JNI safety or multi-MIDlet device validation.
