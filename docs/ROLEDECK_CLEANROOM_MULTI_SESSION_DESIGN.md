# RoleDeck Clean-Room Multi-Session Design

**Status:** Architecture baseline; implementation gates not yet passed  
**Reference baseline:** GitHub Actions Run #298, source commit `3d75a23bcf8a786d52b3221928ba9c8e03ae6089`  
**Implementation branch:** `feature/roledeck-nro-cleanroom`  
**Reference application:** User-supplied NRO Emulator V5 APK and screen recording  
**UI language:** English only

## 1. Product decision

Build a new RoleDeck application experience around one Android application process and one visible host Activity that owns multiple independent game-session workers.

Use NRO Emulator V5 only as a behavioral reference. Do not transplant its APK code, obfuscated classes, game resources, artwork, logos, Vietnamese strings, or proprietary implementation. RoleDeck keeps its own name, visual identity, English UI, data model, and implementation.

"From scratch" applies to the RoleDeck shell, session manager, tab interaction, lifecycle routing, and worker orchestration. We should not write a new Java ME virtual machine from zero. Use the pinned J2ME-Loader engine as the emulator foundation under its Apache-2.0 license, retaining required copyright/license notices for any upstream code we modify or redistribute. The upstream revision used by Run #298 is `4c6da8438d9226973820b3de902f35efc225d952`.

## 2. NRO reference audit

The supplied NRO V5 APK was inspected statically. It was not installed, launched, or executed during this audit.

Observed in the supplied APK:
- Package: `com.dragonboy.game`
- Version: `5.1`
- One declared launcher Activity: `com.dragonboy.game.DragonBoyLauncherActivity`
- One declared keep-alive service: `com.dragonboy.game.KeepAliveService`
- Neither component declares a separate `android:process`; both therefore use the application's default process unless runtime code explicitly creates another process.
- The DEX contains `com.dragonboy.manager.GameInstanceWorker`. Its method surface includes `init`, `start`, `stop`, `update`, `render`, `dispose`, `applyContext`, input handlers, and renderer enable/disable methods. It owns a static `ConcurrentHashMap` registry.
- The DEX references AndroidX ViewPager. The supplied recording shows a horizontal strip with Manager and Tab 1 through Tab 8, an FPS control, a close action, and an add-tab action. The selected tab changes while other tab labels remain in the same host UI.
- The recording shows independent tab content/loading states rather than separate Android recent-app tasks.

Important scope distinction:
- NRO V5 is a game-specific Android package containing DragonBoy/NRO classes and assets. Its `GameInstanceWorker` is not a generic J2ME emulator worker that can simply be copied into RoleDeck.
- The reusable design ideas are the single-process host, per-tab worker registry, explicit worker lifecycle, selected-tab render/input routing, and a single application-level keep-alive mechanism.
- Public descriptions for earlier NRO Emulator versions also mention direct game installation, multi-tab management, Java memory cleanup, per-tab proxy configuration, screen-off/background operation, and shared settings. These are candidate RoleDeck features, not claims that every feature has been verified in the supplied V5 recording.

## 3. RoleDeck target architecture

### 3.1 Single Android process

All RoleDeck-owned Activities, Services, receivers, and session infrastructure remain in the default application process. Do not assign a process suffix to individual tabs. A single parent-loaded `GameHostActivity` owns the visible workspace.

One application-level foreground service may keep the overall host alive when the user explicitly enables background operation. It is not one service/process per tab. Android power management and process reclamation still apply.

### 3.2 Application shell

The new shell has four primary areas:

1. **Library** — import and organize user-supplied JAR/JAD packages; search and manage profiles.
2. **Session Manager** — show saved profiles, live/failed/stopped state, memory admission, and per-profile actions.
3. **Game Workspace** — one visible game surface with a horizontal tab rail: Manager, dynamic game tabs, and Add Tab.
4. **Settings** — global defaults and per-profile overrides.

The tab rail should be horizontally scrollable and dynamically sized. Saved profiles are not capped at eight. Eight tabs are only the visible reference layout from the supplied recording. Concurrent live workers are limited by measured resources and admission policy, not a fixed Android-process lane count.

### 3.3 Session data model

Keep saved profile metadata separate from live runtime workers:

- `GameProfile`: stable profile ID, game/JAR identity, selected MIDlet, per-profile settings, proxy reference, and storage roots.
- `GameSession`: runtime state for one currently loaded profile, including worker ID, class loader, emulator context, renderer, input target, memory telemetry, and error state.
- `SessionRegistry`: process-local map keyed by immutable profile ID; owns creation, selection, explicit stop, and teardown.
- `TabModel`: persistent ordering and display metadata; a tab is not an Android Activity or process.

### 3.4 Per-profile runtime worker

Each live tab must own an isolated runtime scope. The worker should own or isolate:

- A profile-specific runtime ClassLoader and nested game AppClassLoader.
- A profile-specific MicroLoader and MIDlet instance/thread.
- MIDP Display, Canvas/Displayable state, EventQueue, and callback routing.
- ContextHolder state and virtual-keyboard/input configuration.
- Java system-property facade and game-facing static state that can be safely isolated.
- Profile-specific configuration, RMS, internal/external file roots, and proxy settings.
- A renderer/surface handle, FPS/telemetry, and a bounded background-update budget.

Only parent-safe Android objects and primitive/string messages cross the host/worker boundary. Child-loaded MIDP/J2ME objects must never be passed to the parent Activity.

### 3.5 NRO-style tab switching contract

Tab selection is a render-focus and input-focus change, not a game launch:

1. Resolve the selected profile's already-registered worker.
2. Disable rendering/input for the previously selected worker.
3. Attach or reveal the selected worker's host-visible Android View/surface.
4. Enable rendering/input for the selected worker.
5. Update title, FPS, memory, and tab state.
6. Do not call MIDlet destroy, release its ClassLoader, create a replacement worker, launch a new Activity, or start another Android process.

Inactive workers remain registered. Their game logic/network/timers may continue only through audited worker-owned callbacks and a bounded background scheduler. Inactive rendering is disabled or throttled to avoid wasting GPU/CPU. Do not call normal MIDlet pause solely because the user selected another tab unless a specific game/runtime requires that policy.

Opening Manager, Library, or Settings is navigation within the same host. Returning to a game reattaches its existing surface; it does not relaunch the MIDlet.

### 3.6 Worker lifecycle

Use explicit worker states:
- `NEW`
- `STARTING`
- `ACTIVE`
- `BACKGROUND`
- `STOPPING`
- `STOPPED`
- `FAILED`

A worker becomes `STOPPED` only after an explicit user stop/close or a confirmed MIDlet destroy. A tab switch never marks another worker interrupted. A verified whole-application process death is handled as app-level recovery; unsaved in-memory game state is not guaranteed to survive Android killing the process.

### 3.7 Rendering and input

Only the selected worker draws into the visible host surface and receives normal user input. Other workers retain their own render/context state but do not draw over the active tab. Key, pointer, virtual-keyboard, screenshot, orientation, and Activity-result events are routed by the host to the worker ID that owns them.

The implementation must choose and test the correct surface strategy for 2D Canvas and 3D/M3G titles. A shared Activity does not automatically make GL/JNI state safe across multiple workers.

## 4. English-only requirement

All RoleDeck-owned user-facing text must be English:
- App name, tab labels, menus, buttons, dialogs, permission explanations, notifications, errors, tooltips, settings, empty states, and help.
- Default Android resource strings and generated runtime UI strings.
- Build/diagnostic labels presented to users.

Do not copy NRO's Vietnamese strings. Keep the app's language independent of the language used by a supplied game; game content itself remains unchanged.

Add a CI source/resource audit for non-English RoleDeck-owned UI strings and a UI-string inventory test. The audit must allow user-provided game data and upstream game content that is not part of RoleDeck's UI.

## 5. RoleDeck feature set inspired by NRO

Core:
- Direct JAR/JAD import and per-profile game setup.
- Manager + dynamic game tabs in one workspace.
- Add/close/select tab controls.
- Independent per-profile settings and saves.
- Selected-tab title, FPS and memory telemetry.
- One-tap return to Manager without terminating games.
- Stop one worker without affecting others.
- Global settings sync with optional per-profile overrides.

Performance/background:
- Per-worker renderer enable/disable and FPS target.
- Memory and thermal admission before starting another worker.
- Explicit Recover RAM/manual cleanup and safe critical-pressure response.
- Optional keep-screen-awake and user-enabled background operation with one app-level foreground service.
- Per-profile proxy configuration and connection status.
- Bounded inactive-worker update scheduling.

Do not promise unlimited simultaneous live workers. Saved profiles may be unlimited, but the number of active workers is constrained by actual memory, thermal, native-library, and game compatibility limits.

## 6. Critical technical risks and gates

The pinned J2ME-Loader engine contains mutable process-global state. A ClassLoader per game is necessary but not sufficient. The following must be audited and tested before the old RoleSlot runtime is removed:

- AppClassLoader and MicroLoader singleton/static paths.
- MidletThread and process-kill teardown paths.
- Display/EventQueue/Canvas state and all Android Handler/Executor/timer callbacks.
- ContextHolder, virtual keyboard, vibration, permissions, activity results, and camera callbacks.
- MIDlet/System properties and converted DEX compatibility.
- AndroidRecordStoreManager and all RMS/file-connection roots.
- LibGDX/M3G/OpenGL, audio, JNI callbacks, and native-created threads.
- Networking/proxy globals and shared HTTP clients.
- Whole-process background/foreground and low-memory behavior.

If a game or native subsystem cannot be safely isolated, mark that compatibility limitation explicitly and keep the fallback path available until fixed.

## 7. Implementation phases

### Phase 0 — Baseline and clean-room boundary
- Use Run #298 as the reproducible source/build baseline.
- Keep this design on a separate feature branch.
- Preserve the previous Run #298 branch and the stable Run #155 backup.
- Keep the previous RoleSlot implementation available for rollback.
- Do not copy NRO APK code, assets, or resources.

### Phase 1 — New RoleDeck shell
- Build the English-only Library, Session Manager, Game Workspace, tab rail, and Settings UI.
- Implement the profile/tab data model and persistent ordering.
- Add the single host Activity and one app-level service model.
- No live worker migration in this phase.

### Phase 2 — Worker proof
- Prove two child ClassLoaders can load the same mutable J2ME runtime class as distinct class identities on Android ART.
- Prove isolated ContextHolder, Display, EventQueue, properties, and RMS roots.
- Add worker registry and lifecycle tests.
- Prove render focus can switch without Activity launch or MIDlet recreation.

### Phase 3 — Two real MIDlets
- Launch two different user-supplied MIDlets in the same Android process.
- Switch tabs repeatedly and confirm neither worker is recreated, destroyed, or marked interrupted.
- Confirm only the selected worker renders and receives input.
- Stop one worker while the other remains functional.
- Verify each game's save/RMS/config paths remain independent.

### Phase 4 — Resource/background features
- Add memory/thermal admission, FPS controls, per-tab proxy settings, cleanup, and optional background operation.
- Add low-memory, process-restart, network, and battery tests.

### Phase 5 — Gradual migration
- Make the worker host opt-in/internal first.
- Keep RoleSlot as fallback until device acceptance gates pass.
- Migrate existing saved profiles without moving or overwriting game JARs, converted files, configs, RMS, or saves.
- Remove legacy process lanes only after the new architecture is accepted on target devices.

## 8. Required acceptance tests

1. Manifest/process audit proves all RoleDeck components use the same application process.
2. Two workers load the same mutable runtime class as distinct Class objects.
3. Launch two real J2ME games simultaneously; both remain registered.
4. Alternate tabs 100 times; no MIDlet restart, no Activity/task launch, no false Interrupted state.
5. Only the selected worker renders and receives user input.
6. Open Manager, Library, and Settings; return to each exact game instance without relaunching it.
7. Stop worker B; worker A continues rendering and running.
8. Each worker has isolated configuration, Java properties, files, and RMS.
9. Verify memory/thermal admission blocks unsafe additional starts without deleting saved profiles.
10. Test background/foreground transitions, screen-off operation, notification behavior, process death, and recovery.
11. Verify every RoleDeck-owned UI string is English.
12. Verify original RoleDeck profiles and saves are preserved across migration/rollback.

## 9. Release rule

A successful CI build proves compilation and automated tests only. Do not claim NRO-style multi-session support until two real MIDlets have passed the Android ART and physical-device acceptance tests above. Do not merge to `main` or publish a release without explicit user approval.
