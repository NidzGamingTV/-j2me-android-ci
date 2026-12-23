# RoleDeck low-RAM and physical-device validation plan

Status: **CI tests exist; physical-device validation is NOT TESTED**

## Current automated coverage

The CI policy tests cover:

- PSS-aware projected session cost.
- Low-RAM reserve versus Balanced reserve.
- Android low-memory pressure as a soft reserve input.
- Severe thermal pressure blocking new sessions without killing existing sessions.
- Exhausted memory blocking new launches only.
- Unknown memory/process data failing closed.
- A finite 32-lane technical ceiling.

The projected PSS-cost calculation is also guarded against integer overflow for extreme PSS values. This protects the policy from malformed/extreme measurements; it is not a substitute for device measurements.

## Do not guess device thresholds

Do not change reserve sizes, per-session multipliers, thermal thresholds or process reclamation rules based only on emulator/CI results. Those values need measurements from representative devices and game workloads.

## Device matrix

| Device class | Required test profile |
|---|---|
| 2 GB RAM / Android 10+ | One heavy 2D game; one light game; low-RAM priority on/off |
| 4 GB RAM / Android 10+ | Two light games; one heavy + one light; background/foreground transitions |
| 6–8 GB RAM / Android 10+ | Mixed 2D/3D games; repeated profile switches; renderer changes |
| 8 GB+ RAM / Android 13+ | Sustained multi-session, thermal ramp, background process survival and recovery |

Record the exact model, Android version/build, RAM, battery state, ambient/device temperature where available, renderer, game title/build hash, available RAM, per-lane PSS, thermal status, FPS estimate, launch decision and observed process death/restart.

## Required scenarios

1. Fresh install and backup restore; verify existing profile IDs, converted games, RMS and private saves.
2. Launch sessions incrementally and record each process PSS before and after a stable warm-up period.
3. Compare Low RAM Priority and Balanced mode under the same game set.
4. Reach Android low-memory callbacks and confirm existing games are not force-stopped by Memory Guard.
5. Ramp device temperature; confirm new launches are paused at severe pressure and resume only after the device recovers.
6. Switch between profiles repeatedly; confirm background render suppression and correct renderer resume.
7. Press Home, receive a call/notification, return to the app and inspect pause/resume behavior.
8. Force-stop/reclaim a background process and verify Resume reopens the last game-saved state, with no false claim that unsaved live memory is restored.
9. Stop an individual game and verify only that profile's process closes while its saved profile and RMS remain.
10. Repeat tests after migrating from the previous J2ME Loader backup.

## Release gate

- Attach raw device logs and a summary of observations to the validation report.
- Keep original user saves backed up before destructive or force-stop tests.
- A PASS requires every required scenario to be executed and its result recorded. Missing hardware, unavailable thermal APIs or untested game types must be marked NOT TESTED, not assumed to pass.
- Emulator/CI success does not satisfy physical-device validation.


## Dedicated-task Profile 1 switching regression

Run this on a device after installing the hotfix candidate and restoring a test backup:

1. Create or select Profile 1 and Profile 2, assign a game to each, and launch Profile 1 first.
2. Open the Session Hub and launch Profile 2. Confirm both games remain in their own `:role1` and `:role2` processes.
3. From the visible Profile 2 screen, tap the Profile 1 chip in the in-game strip (including the left-most profile position after Manager). Profile 1 must become foreground without creating a new game instance.
4. Tap Profile 2 from Profile 1 and repeat the round-trip at least ten times. Both profile tasks must retain their own MIDlet, input, display and RMS state.
5. Repeat with Profile 3 and with the first profile while the tab strip is horizontally scrolled, then scroll back to the left edge and tap Profile 1.
6. Confirm the tabs remain touchable over Software, OpenGL ES, Hardware Window and Hardware Surface renderer modes, and after the five-second status refresh.
7. Confirm only MainActivity appears in Android Recents; RoleSlot lane tasks stay excluded. Open Manager and return to the last profile without closing the games.

Expected behavior: each profile has its own `singleTask` affinity (`<applicationId>.roleN`). The switcher brings the exact RoleSlot-rooted `AppTask` forward; if task enumeration is unavailable, the fallback launches into the selected affinity with `NEW_TASK | REORDER_TO_FRONT | SINGLE_TOP`. A PASS requires actual tap/round-trip testing on the target OEM build. Unit tests and APK assembly alone do not count as a device PASS.


## Compact NRO-style profile tabs

- Confirm the tab rail is a compact 34dp-high horizontal strip and does not cover the MIDlet title/header.
- Confirm only the selected profile is highlighted green; inactive profiles remain dark navy and Manager stays neutral gray.
- Tap Profile 1 → Profile 2 → Profile 1 repeatedly. Confirm each existing game returns immediately without relaunching or resetting its screen.
- Scroll the rail to profiles beyond the visible width and verify all tabs remain reachable without changing the game viewport.
- Confirm the add-profile and Manager actions remain reachable and do not change existing profile/save assignments.


## Manager navigation and unified MIDlet toolbar regression tests

- Start two profiles with different games. From Profile 1 tap **+ Add**, create a profile, then return to Profile 1. Confirm Profile 1 remains Running and the game returns to its exact screen without a fresh launch.
- Repeat through **Manager** and **Game Vault / Select Game**. Confirm neither route invokes the MIDlet pause lifecycle for an intentional in-app navigation.
- Switch Profile 1 → Profile 2 → Profile 1 after adding a profile. Verify that no profile becomes Interrupted unless Android actually reclaims its process.
- Confirm the game toolbar presents the MIDlet title, compact FPS/RAM/Thermal readout, keyboard action, screenshot action and overflow menu on one row.
- Confirm the FPS/RAM/Thermal chip updates while the game is visible, pauses while hidden, and no longer appears as a floating pill over the game canvas.
- Test both a long MIDlet title and a narrow portrait display to check title ellipsis and that the monitor does not overlap keyboard/screenshot controls.


## NRO-style worker Phase-1 prototype (not yet connected to live tabs)

CI must pass the new SessionWorkerManager and SessionWorkerClassLoaderPolicy test suites. The prototype's current runtime tests are policy/manager JVM tests only; do not treat them as physical-device multi-MIDlet tests. The live acceptance matrix remains blocked until the host bridge, worker MIDlet lifecycle, render-surface routing and per-worker RMS context are integrated.


## Parent host / worker SPI validation gate (not yet device-tested)

Before any live-tab integration, add Android ART and device tests for the bridge contract:

1. Load the same mutable MIDP/J2ME class through two `SessionWorkerClassLoader` instances and verify the resulting `Class` objects and static fields are distinct.
2. Load the worker factory/entrypoint from each exact child loader; assert the Host/Factory/Worker SPI types and Android `View`/platform types resolve from the parent loader.
3. Confirm a factory accidentally resolved by the parent loader is rejected and no host Activity, Displayable, Canvas, MIDlet or ContextHolder instance crosses the SPI.
4. With a test Worker, attach/detach two Android Views to one host container; verify only the selected worker receives key/pointer input and Activity/permission results return to the originating profile.
5. Stop worker B and verify worker A continues. Confirm B's stop path never calls Process.killProcess/System.exit and does not alter A's worker or RMS state.
6. Repeat host pause/resume, tab switching, failed initialization and worker-stop flows while checking runtime-context identity on every callback.

A PASS for the bridge's JVM contract or APK assembly does not count as ART identity, Activity integration or two-live-MIDlet validation. Physical-device and ART results must be recorded separately. Until those tests pass and all parent Activity J2ME-typed paths are removed, retain RoleSlot as the only supported live-session implementation.


## RMS and native callback isolation gate (not yet tested)

- Launch the same MIDP suite through two independent child class loaders. Verify `AppClassLoader`, `RecordStore` and `AndroidRecordStoreManager` have distinct class identity and static state.
- Write different RMS records with the same store name from both profiles. Verify .rsh/.rsr files resolve under each profile's configured data root, remain readable after switching, and are not visible or overwritten across workers.
- Verify `ContextHolder.openFileInput/openFileOutput/deleteFile` and file-connection roots resolve to the intended profile only.
- Exercise MMAPI listener callbacks from native-created threads, then test stop/restart and garbage collection of a worker. Confirm callbacks are routed only to their originating child loader and cannot retain or mutate another worker.
- Repeat with M3G/JNI render callbacks and optional native audio backends. Record every unsupported callback path as NOT TESTED.

A successful JVM policy test or source audit is not an ART class-identity, RMS-on-disk, or native callback isolation PASS.


## Host router and teardown validation (implementation exists; device validation pending)

- Create two workers with distinct child class loaders. Submit Activity and permission requests with identical original request codes from both profiles; verify each gets a distinct Android request code and each result returns to the correct profile and original request code.
- Destroy one worker while it has pending Activity/permission requests. Verify the router discards only that profile's pending mappings and the other worker continues receiving its own results.
- Verify host pause/resume callbacks are delivered to all non-failed workers, while tab switching only toggles render focus and does not pause/destroy either MIDlet.
- Crash one MIDlet worker thread deliberately; verify the failure callback is delivered once, only that worker's thread references and pending requests are cleared, and the Android process plus the second worker remain alive.
- Confirm worker `notifyDestroyed()` does not finish the parent Activity, relaunch a MIDlet, or kill the Android process. Confirm the unbound RoleSlot fallback still retains its original behavior.

Passing JVM unit tests and APK assembly is not an Android ART/device PASS. The actual Activity callback adapter, two-worker test and physical/emulator run are still required.
