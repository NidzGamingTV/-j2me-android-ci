# RoleDeck — Multi-Profile Java Game Emulator

> **Clean-room development snapshot 110:** The feature/roledeck-nro-cleanroom branch provides an English-only Session Hub, persistent session tabs, and a working association from a Session tab to an installed Game Library item. A game selected from a Session is saved as assigned. The debug build has an explicit Enable Live Session Preview control; it defaults off and never auto-launches on app startup. The default-process RoleDeckHostActivity inspects MIDlet descriptors, evaluates memory/thermal admission, creates a child worker ClassLoader and owns per-session worker registration. Android ART and two-worker instrumentation source covers worker classes, RMS, native MIDI callbacks, M3G interfaces, 100 switches and independent Stop. The connected emulator run has not completed: recent GitHub Actions push attempts report zero jobs and no artifacts, so the test APK is not yet built or validated. Physical-device acceptance is also still pending. The shared engine Config class remains parent-loaded with worker-scoped path routing. Normal Library browsing and legacy Profile/RoleSlot fallback remain available. Do not interpret this development snapshot as completed or unrestricted simultaneous multi-session support.

RoleDeck is an Android environment for organizing and running multiple Java game profiles from one clean control room. It is designed around a simple idea: **keep every profile one tap away without keeping every game process in memory.**

## Product experience

- **RoleDeck Session Hub:** an original dark-ink and teal interface with a live Memory Guard panel, clear active-session capacity, and simple profile actions.
- **Saved profile tabs:** create as many named profiles as needed—there is no fixed saved-profile/tab count cap. Every saved profile is rendered in a horizontally scrollable deck and keeps its own game assignment, color identity, deck position, and private save/RMS namespace. Long-press and drag tabs to reorder them.
- **Game Vault:** import a local Java game archive once, convert it once, and assign the shared converted game to multiple profiles.
- **In-game profile strip:** a pinned **Manager** tab appears before Profile 1 and returns directly to the main RoleDeck Session Hub. The current game process is preserved while the manager opens; saved profile tabs follow it.
- **Memory Guard:** there is no fixed two-session ceiling. It estimates live-game capacity from current available RAM, measured per-session PSS, a protected Android memory reserve, Low RAM Priority, and thermal status. Low RAM Priority is more conservative, but still recalculates the allowance before every launch.
- **Profile Deck:** six saved color identities, matching initials/avatar accents, native drag-and-drop tab reordering, and Move earlier/later controls for accessibility.
- **Simple controls:** Game, Setup, Launch/Return, Stop & free RAM, Rename, Personalize color, Reorder, and Remove profile.

## Profile Deck customization

Each saved profile has its own accent color and persistent position in the tab strip. Long-press a tab and drag it before another profile to change the order; Move earlier and Move later controls provide an accessible alternative. New profiles receive a palette color automatically, and users can choose Teal, Blue, Amber, Violet, Rose, or Mint. The v2-to-v3 SQLite migration adds only color and order columns to the existing profile table; it does not reset or recreate profile rows, change IDs, or move game/RMS/private save data.

## Single Recent Apps entry and Manager navigation

Every RoleSlot task is excluded from Android Recents in the manifest and re-applies exclusion when its game Activity resumes. New builds keep MainActivity and all thirty-two RoleSlot activities in one Android task/back stack. Each `:roleN` game still runs in its own Android process, but profile navigation uses `REORDER_TO_FRONT` instead of creating a new task or clearing the stack. The in-game **Manager** tab reorders MainActivity to the front with the current profile selected. The app also scans and excludes old RoleSlot-rooted tasks left behind by earlier APKs; those legacy tasks may need to be stopped and reopened once to join the shared deck. OEM Recent Apps behavior still requires physical-device validation.

## Live profile switching

Each of the thirty-two runtime lanes has its **own Android process** (`:role1` through `:role32`) but shares the single RoleDeck application task rooted at MainActivity. RoleSlot activities use `singleTop`; session switches use `FLAG_ACTIVITY_REORDER_TO_FRONT` instead of separate task affinities or `CLEAR_TOP`. This keeps each game's Java runtime, MIDlet thread and profile storage isolated while retaining one Android Recent Apps card and keeping other live profile Activities in the same back stack.

When a saved profile is already running, RoleDeck finds that profile's dedicated Android task by its `RoleSlotNActivity` root and brings that exact task to the foreground with `AppTask.moveToFront()`. If task enumeration is unavailable, the fallback always uses `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP` so Android resolves the selected profile's unique task affinity, rather than reordering it inside the currently visible profile's task. Profile 1 therefore has an explicit route back from Profile 2 and every other lane. During an intentional profile-tab or Session Hub switch, RoleDeck skips the outgoing MIDlet's `pauseApp()` callback; some older games treat the following `startApp()` as a fresh login/start screen even though the process still exists. The first chip in the in-game strip is **Manager**. It sends `ACTION_SHOW_HUB` to the existing MainActivity root without clearing any separate RoleSlot task. The pause-preservation marker is set before navigation, and the game process is not finished.

Ordinary Android backgrounding (for example, pressing Home or receiving a phone call) still follows the normal pause lifecycle. The tab-switch suppression is one-shot and expires quickly so it cannot accidentally disable normal pausing.

**Android memory limitation:** Android can still reclaim a background process under severe system-wide memory pressure. No application can guarantee that every heavy game process stays alive indefinitely on a low-RAM device. If Android kills a process, RoleDeck must start that profile again from the game's last saved data; unsaved live progress may be lost. Memory Guard limits how many live sessions may be started, and Stop & free RAM remains an explicit user action.

## Adaptive Memory Guard

The Session Hub samples Android process PSS for the main app and each active `:roleN` process. The governor no longer assigns a fixed session count based on RAM tiers (for example, two games on an 8 GB phone). Instead, it calculates remaining launch headroom from available memory, measured average game PSS, a protected Android reserve, Low RAM Priority, and thermal state. Low RAM Priority increases the reserve and projected per-game cost; it does not set a fixed two-session maximum. Android's `lowMemory` signal adds an extra reserve rather than automatically blocking every new launch. New launches are blocked when free memory falls below the hard safety floor, the calculated headroom is exhausted, process information is unavailable, or thermal pressure is severe. Existing games are never force-stopped by the governor.

The current runtime architecture has thirty-two isolated process lanes, so thirty-two is the present technical ceiling for simultaneously live games. The number of saved profiles/tabs is separate and remains uncapped. Every launch recalculates the budget using a fresh process/RAM snapshot. PSS is an estimate and can change while a game runs; Android may still reclaim background processes.

## RAM Recovery

RoleDeck has a pressure-aware RAM Recovery control inspired by the idea of an explicit Java runtime recovery command:

- **Recover RAM** sends a package-scoped request to every currently-live RoleDeck process, including the isolated `:roleN` game processes. Each process makes a rate-limited request to its own Java VM.
- **Automatic recovery** is enabled by default but runs only when Android reports critical foreground memory pressure or more severe background pressure. A normal `TRIM_MEMORY_UI_HIDDEN` event (for example, switching away from a game) does not trigger GC.
- **Recovery cooldown** can be set from 1 to 30 minutes; the default is 5 minutes. Manual requests also have a 15-second per-process minimum gap to prevent rapid repeated collections.
- The recovery request uses the Java runtime's garbage collector. It can reclaim only objects that are no longer reachable. A running MIDlet's live images, Canvas, session state and other referenced game objects are intentionally not cleared. RMS, private save folders, imported game archives and profile records are never deleted.
- Garbage collection can briefly pause threads. For that reason RoleDeck does not run periodic GC during normal gameplay, and it does not run just because a user changes tabs. The heap-used delta written to Logcat is an estimate, not a guarantee of device RAM returned to Android.

This is a best-effort heap-recovery tool, not a RAM booster. If a game retains large objects, only the game or its MIDlet lifecycle can safely release those references.

## Interrupted-session recovery

Each profile stores its session lifecycle state separately from its game data: Starting, Running, Stopped, or Interrupted. A RoleSlot process records a successful start in the existing profile database. While the Session Hub is visible, it checks whether a previously running lane is still present in Android's process list. A startup grace period and two time-separated missing observations are required before a profile is marked Interrupted, reducing false positives during launch and transient process-list gaps.

When Android has reclaimed a process, the profile tab remains saved and displays **Resume**. The game is reopened using the existing profile and its last saved game/RMS data. RoleDeck does not claim to restore unsaved live RAM state; unsaved progress may be lost. The v1-to-v2 profile database migration adds only session metadata columns and leaves profile IDs, game assignments, paths and RMS/private save directories unchanged.

## Unlimited saved profiles vs. live game sessions

The number of saved profile records and visible Profile Deck tabs has no fixed application cap. The deck is horizontally scrollable and renders the complete profile list; adding another profile never requires closing or replacing an older tab.

Running a game is a separate resource decision. This build currently has thirty-two predeclared isolated Android runtime lanes; the Memory Guard dynamically admits anywhere from zero to thirty-two live games depending on fresh RAM, per-game PSS, pressure reserve, and heat. There is no fixed two-session ceiling. The 32-lane ceiling is an implementation limit of the current runtime architecture, not a saved-tab limit; additional lanes require corresponding Android activities/process mappings and device validation.

## Low-memory design

RoleDeck separates **saved profiles** from **running game sessions**.

A saved profile is a lightweight record and remains in the Session Hub even when its game is stopped. A running game uses an isolated Android process lane and consumes memory. The current build provides thirty-two reusable lanes, but the RAM governor decides how many can be active at once.

- Low RAM Priority protects a larger Android reserve and uses a higher per-game memory estimate; it does not impose a fixed number of active sessions.
- Larger available headroom and lighter measured games allow more sessions; heavy games, low free memory, or thermal pressure reduce the number automatically.
- An Android low-memory signal adds extra reserve. New launches stop only when the hard free-memory floor or calculated headroom is exhausted, or thermal pressure is severe.
- Stop & free RAM closes a running game process but keeps the saved profile. Any progress the game has not written to its own save storage may be lost.

**Important:** many saved tabs do not mean every game is running at the same time. Truly unbounded simultaneous live sessions are not claimed. The longer-term runtime milestone is deeper per-profile classloader/runtime isolation and extensive real-device validation.

## Device target

- Minimum target: Android 10 / API 29.
- Low-RAM target: 2 GB devices; active-game count is dynamically estimated and may remain one when free memory is tight.
- Recommended: more available RAM for multiple simultaneous game processes.
- Build: Java 21, Android Platform 37.2, Build Tools 36.0.0, NDK 29.0.14206865, Gradle wrapper 9.6.0.

## Build and recovery

- Workflow: [Build RoleDeck Android Emulator](.github/workflows/build-apk.yml)
- Unit tests include profile isolation, deterministic RAM-admission policy, PSS-aware capacity calculations, thermal throttling, one-shot tab-switch lifecycle tests, profile color validation, profile tab reordering, RAM Recovery pressure/cooldown policy tests, and source-patch verification for task routing and per-process recovery callbacks.
- Every workflow run uploads a recovery bundle with source snapshot, build report, generated APK when successful, and SHA-256 manifest.
- Push/manual runs also write an immutable source tag and persistent checkpoint. Pull-request runs upload artifacts without writing permanent checkpoint commits before merge.

## Pending milestone test candidate

The current RoleDeck Studio branch includes per-profile graphics/key configuration, process-local DIRECT/HTTP/SOCKS proxy selection for Java networking, and bounded input macros that require an explicit in-game action. The live-session pool has a 32-process technical maximum with RAM/PSS/thermal-aware admission; unbounded same-process J2ME runtime isolation is not claimed.

See [the pending milestone status and device test checklist](docs/ROLEDECK_PENDING_MILESTONES.md) for scope, limitations, and validation steps. CI build success does not substitute for testing on a physical Android device.

## Original RoleDeck Studio interface

The per-game settings screen uses a RoleDeck-owned **Studio** interface rather than the upstream emulator's default presentation. It includes an original graphite/orchid/citrus visual system, a game identity header with live display/renderer/control summaries, horizontal category navigation, one-tap resolution/font/key-map shortcuts, a fixed Save & Play dock, and a collapsed advanced compatibility-properties panel. The existing rendering, audio, font, shader, touch, key mapping and virtual-keyboard controls remain backed by the same configuration model.

The Studio screen is an original presentation layer; the Java ME compatibility runtime and its third-party notices remain separately attributed. CI build success does not replace physical-device testing.

## RoleDeck Studio smart controls

The Studio enhancement adds six user-facing renderer choices that map to the pinned runtime's real backends: Software, OpenGL ES, Hardware Window, Hardware Surface (API 23+, falls back to Window), Auto (API-aware), and Compatibility (Software). One-tap Balanced, Performance, Visual Quality and Compatibility presets update existing engine settings rather than inventing new rendering backends.

Five additional virtual-control layouts are included: Compact D-pad, Arcade 4-button, Minimal controls, Numeric + action, and Split landscape. The original seven layouts and Custom editor remain available.

External controller settings add a per-profile enable toggle and a 10–90% analog-stick deadzone; physical gamepad/dpad keys and joystick axes respect the toggle. An optional per-role monitor shows estimated render-request FPS, that role process's PSS RAM estimate, and Android thermal status; it pauses polling while the Activity is hidden.

### Session lifecycle preservation

Each `RoleSlotNActivity` now keeps a dedicated `singleTask` affinity (`${applicationId}.roleN`) while remaining hidden from Recents; MainActivity is the only visible Recents root. Profile switching targets the exact lane task with `AppTask.moveToFront()`, or falls back to `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP`. No route uses `FLAG_ACTIVITY_CLEAR_TOP` to reach a game or the Manager. This prevents a tap on Profile 1 from being routed into the currently visible Profile 2 task. Switching preserves each profile's existing MIDlet process; normal Home/background still follows the J2ME `pauseApp()/resumeApp()` lifecycle, and Android may reclaim a background process under severe memory pressure.

## Privacy and safety

RoleDeck does not bundle game ROMs/JARs, account credentials, or personal save data. Imported local game archives are copied into the app's library; the source archive is not modified. Profile-specific RMS, private files, cache, and virtual filesystem data remain separated.

Macros, if added in a later milestone, must be visible and user-configured input tools. They must not implement packet manipulation, anti-cheat bypass, exploit automation, credential collection, or unattended gameplay designed to evade game/server rules.

## Licensing

RoleDeck's Session Hub, profile-management experience, visual system, Game Vault workflow, and RAM policy are maintained as RoleDeck project work. The underlying Java ME compatibility/conversion runtime includes third-party open-source code; its provenance and required license notices are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Do not remove upstream copyright or license notices from source files.


## Runtime pool expansion and Studio cleanup

The current candidate expands the isolated Android game-process pool from 12 to 32 lanes. This is a technical ceiling, not an unlimited-concurrency claim: Memory Guard still admits new live games from available RAM, measured process PSS and thermal pressure. Saved profile records remain uncapped. Under memory pressure, new launches can be blocked while already-running games are left alone.

RoleDeck Studio owns the configuration overflow menu and key-mapping subpage presentation. The upstream Canvas FPS overlay is forced off so only the RoleDeck per-profile monitor is shown. The upstream FPS counter implementation remains in the compatibility source tree but is not activated; it is retained to avoid unnecessary surgery in the third-party runtime.

The runtime monitor now uses compact PID/lane arrays instead of boxed collections during PSS sampling. Cleanup is limited to RoleDeck's integration and UI paths; upstream J2ME compatibility code is not mass-deleted because it supports imported MIDlets and graphics/input compatibility. CI compilation and unit tests are required before this candidate is offered for device testing.


## Game Vault and in-game Settings lifecycle fixes

JAR-to-DEX conversion is owned by the MainActivity-scoped AppListModel, not by the Game Vault Fragment view. Back navigation removes only the UI observer; an import continues in the background and its status/results are restored when the Vault is reopened. Only one conversion is allowed at a time because the installer uses a shared temporary workspace.

The in-game Exit confirmation's **Settings** action preserves the active profile ID and RoleSlot lane when opening RoleDeck Studio. **Save & Play** restores that lane assignment and returns to the corresponding RoleSlot process instead of falling back to the legacy unscoped MicroActivity. The same role-aware route is used when initial game setup is required.


## RoleDeck universal pre-release (1.9.2)

The pre-release changes the Android application ID to com.nidzgamingtv.roledeck (the Open Debug preview has the .debug suffix), keeps the upstream Java namespace internally, and changes the app-specific user-file folder to Android/data/com.nidzgamingtv.roledeck[.debug]/files/RoleDeck. The launcher uses a RoleDeck adaptive icon, with a monochrome icon for supported launchers.

**Migration is required from the older J2ME Loader package.** Android keeps each package's private/app-specific data in a separate sandbox. Before installing this new package, open the older app and use **Settings → Import/export data → Export**. Keep the old app installed; after first launch, choose **Import backup** in the RoleDeck migration prompt and select the ZIP. The existing backup wire-format identifier is deliberately unchanged so the old archive remains importable. Verify your profiles, Game Vault and game saves in the new app before uninstalling the old one. The new package installs side-by-side; it is not an in-place package update.

The universal Open Debug APK is checked in CI for four native ABIs: arm64-v8a, armeabi-v7a, x86, and x86_64. The existing minimum Android baseline is **Android 10 / API 29**; the build keeps that baseline unchanged.

While at least one RoleDeck game process is active, a user-visible Android foreground service keeps the main app process important to the system and shows an ongoing notification with a direct return to the Session Hub. Removing the task from Recents does not stop that service; the notification remains a route back into RoleDeck. This improves resilience, but Android and OEM battery/memory managers can still kill or force-stop apps. It is not an immunity guarantee. On Android 14 and later, the app declares the specialUse foreground-service type and its use case; Play distribution needs the corresponding foreground-service declaration/review.

This is a signed **debug preview APK**, suitable for controlled pre-release testing, not the final production release artifact. A stable production release requires a release APK/AAB signed with a persistent RoleDeck-owned keystore.


### Latest profile-tab hotfix and GitHub pre-release

The in-game profile deck now follows the compact NRO-style tab rail: a slim navy horizontal strip, compact tabs, and a single green highlight for the selected profile. It avoids the oversized cards and running-state dots that previously obscured the MIDlet title. The rail remains horizontally scrollable for long profile lists and rebuilds only when profile IDs/order change. Selecting a profile brings its existing dedicated `RoleSlotNActivity` task to the foreground; cross-profile fallback uses `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP`, and intentional tab changes preserve the live MIDlet instead of launching it again. The NRO LibGDX worker implementation is not copied because RoleDeck runs independent J2ME MIDlets in isolated Android processes.

The build increments the Android version code to **105** while retaining version name **1.9.2**. The workflow validates all four ABIs, package ID, version code and API 29 minimum.

To create a real GitHub Pre-release (not only an Actions artifact), first merge the PR that adds the publishing workflow into the default branch. Then open **Actions → Build RoleDeck Android Emulator → Run workflow**, select the desired source branch, enable **Publish GitHub pre-release**, and use a unique tag such as `v1.9.2-preview.2`. A successful build creates that tag and a GitHub Pre-release with the verified APK and its SHA-256 checksum attached. Alternatively, pushing a tag matching `v1.9.2-preview.*` triggers the same build-and-release flow. Pull-request builds remain draft-only and do not publish releases.


## NRO Emulator V5 comparison and adopted renderer improvement

A static, read-only inspection of the supplied NRO APK found a single LibGDX host/render loop with per-tab GameInstanceWorker objects. The worker manager swaps the active worker, calls its context setup before work, disables the old worker's renderer, and places eligible inactive workers on a background-update dispatcher. It persists tab IDs/names in preferences. This pattern is appropriate to NRO's LibGDX runtime, not a direct source replacement for J2ME Loader's MIDP Canvas/MIDlet model.

RoleDeck keeps stronger process isolation for unrelated MIDlets: each game profile gets a dedicated Android :role1..:role32 process, a dedicated `RoleSlotNActivity` task affinity, and a private RMS/data namespace. It also stores profile order in SQLite. The NRO-inspired render-focus gate remains adopted, while task-level tab switching uses the exact target profile lane rather than a shared Activity task; this avoids the Profile 1-from-Profile 2 routing failure.

**Adopted improvement:** an explicit per-Canvas render-focus gate. When a RoleSlot Activity goes behind another profile, the MIDlet thread and RMS remain alive during intentional tab switching, but its Canvas PaintEvent, SurfaceView flushes and OpenGL frame requests are gated off. Returning to the profile re-enables the renderer and requests a fresh frame without launching the MIDlet again. Normal Home/background behavior still pauses/resumes the MIDlet as before. A pure four-case policy test verifies the visibility gate.

Not copied from NRO: its custom classloader/ThreadLocal worker architecture, LibGDX UI hit-testing, game-specific setup/RMS copying, and aggressive WakeLock/WifiLock service behavior. Those are tied to NRO's engine/game assumptions and would weaken or complicate RoleDeck's existing Android process isolation. Any future setup-only sync must use an explicit allowlist and never copy RMS, credentials, account/session tokens or private game saves by default.

Version code is incremented to **106** for this pre-release candidate. The universal build still checks all four ABIs and Android 10/API 29.


## In-game session preservation and unified toolbar

In-game **Add Profile**, **Manager**, and **Game Vault** navigation all set the one-shot profile pause-preservation marker before opening MainActivity. This prevents navigation actions from sending a live MIDlet through its normal `pauseApp()` callback when the user is only moving to another RoleDeck screen. Explicit Stop and normal Android Home/background behavior retain their existing lifecycle semantics.

The in-game title row is now a single RoleDeck toolbar: the MIDlet name, compact FPS/process-PSS/thermal chip and the existing keyboard/screenshot/menu actions share one line. Telemetry no longer floats over the game's drawable area and sleeps while the profile is hidden.


## NRO-style session worker architecture (implementation target)

RoleDeck's long-term session model is moving from one Android :roleN process per live game to one host Activity with a per-profile runtime worker manager, following the worker/context/render-focus behavior observed in NRO. The design and current static-state blockers are documented in [ROLEDECK_NRO_WORKER_ARCHITECTURE.md](docs/ROLEDECK_NRO_WORKER_ARCHITECTURE.md).

This is a planned runtime refactor, not a claim that NRO worker sessions are already implemented. The existing RoleSlot process model remains the rollback path until class-loader isolation, per-worker J2ME lifecycle, RMS separation, native API compatibility and multi-worker device tests pass.


## NRO-style worker runtime prototype — Phase 1

The first executable foundation is now part of the test build: a process-local `SessionWorkerManager` contract, a per-worker `SessionWorkerClassLoader` with a narrow child-first J2ME/vendor namespace policy, and JVM tests proving worker registration, non-destructive tab selection, render-focus changes, inactive update ticks, host pause/resume behavior and worker-scoped Stop.

**This is a Phase-1 prototype, not yet an active MIDlet worker runtime.** The current RoleSlot Activity/process implementation remains the launch path. The new manager/class-loader primitives are compiled and tested but are not wired to game tabs until the parent-loaded host bridge and worker-owned MIDlet lifecycle are implemented. Do not interpret this build as proof that live tabs no longer interrupt.
