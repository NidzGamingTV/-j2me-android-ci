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
