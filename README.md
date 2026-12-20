# KnightOnline Session Hub — Android Multi-Profile Emulator

This repository contains the reproducible Android build pipeline and the maintained patch for a J2ME-based KnightOnline multi-profile emulator.

## Project direction

The app has its own **Session Hub** and Game Library. It does not use the stock J2ME Loader app list as the account manager UI. Imported JARs are converted locally once, stored in a shared converted-game catalog, and can then be assigned to multiple saved profiles.

## Current implementation milestone

- A custom, dynamic Session Hub with persistent profile records. Saved profiles are not hard-coded to two accounts.
- An always-visible in-game profile tab strip, with actions to switch profiles or add a new profile while a MIDlet is open.
- An internal Game Library with JAR import and conversion progress/status. The app reuses the established J2ME Loader `AppInstaller` conversion core (metadata parsing, DEX generation, resource packaging and library registration) behind the new import UI.
- Converted games are shared library items: once imported and converted, the same converted path can be assigned to more than one saved profile without converting again.
- Opening a profile with no game assigned takes the user to the internal Game Library. It does not open the stock J2ME Loader library/conversion workflow.
- Per-profile Game, Setup, Open and Stop operations; role identity is preserved through first-time MIDlet configuration.
- Separate profile-scoped RMS/private files, JSR-75 system data, cache and virtual C:/E: filesystem namespaces.
- Twelve reusable isolated Android process lanes (`:role1` to `:role12`) allocated to saved profiles as needed.
- RAM-aware session admission uses total/available memory and the current lane/process state. On low-memory devices it conservatively limits active sessions; saved tabs remain available even when not active.
- Minimum supported Android version: Android 10 / API 29.

### Important capacity distinction

The number of saved profiles is not capped at two. The current runtime build has twelve reusable process lanes. The RAM-aware governor admits at most ten active sessions, and can allow fewer based on total and currently available memory. A device with around 2 GB RAM is limited to one admitted session; larger devices still need sufficient free RAM. Android may still kill background processes under pressure.

Truly unbounded simultaneous live sessions are **not** claimed: that requires a deeper per-profile J2ME runtime/classloader isolation refactor and device testing. The current milestone provides unbounded saved profiles, twelve reusable runtime lanes, and conservative resource admission—not unlimited hardware capacity.

## Build pipeline

- Workflow: [.github/workflows/build-apk.yml](.github/workflows/build-apk.yml)
- Trigger: pushes to `main`, pull requests targeting `main`, or manual `workflow_dispatch`. Pull-request runs build and upload recovery artifacts but do not create permanent checkpoint tags or write checkpoint commits before merge.
- Runner: standard GitHub-hosted `ubuntu-24.04`.
- Java: 21 (Temurin).
- Android SDK: Platform 37.2; Build Tools 36.0.0.
- Android NDK: 29.0.14206865.
- Gradle: pinned upstream wrapper (9.6.0).
- Unit tests: `:app:testOpenDebugUnitTest`.
- APK task: `:app:assembleOpenDebug`.

The build checks out public J2ME Loader source at the pinned revision `nikita36078/J2ME-Loader@4c6da8438d9226973820b3de902f35efc225d952`. The baseline patch is stored as compressed, chunked Base64 payloads under `tools/patch_payload/`. The workflow verifies and reconstructs the run-40 patcher, then applies `tools/extend_session_lanes.py`; the extension checks both the baseline and resulting SHA-256 values before the final patcher is executed against the temporary upstream checkout. The stock upstream source is not edited in place in this repository.

## Automatic checkpoint and backup policy

**Every workflow run creates a downloadable recovery bundle. Runs on `main` or manual dispatch also create a persistent repository checkpoint, even if compilation fails; pull-request runs upload artifacts without writing permanent tags or checkpoint commits before merge.**

1. `knightonline-multirole-role-isolation-apk` — APK artifact on successful build, retained for 90 days.
2. `knightonline-build-checkpoint-run-N-attempt-M` — recovery ZIP retained for 90 days. It contains the workflow, reconstructed patcher, patched upstream source snapshot when checkout succeeded, generated APK if available, checkpoint report and `SHA256SUMS`.
3. `checkpoints/run-NNNNN-attempt-M.md` — permanent checkpoint report with build status, source commit and artifact reference.
4. `build-checkpoints/run-N-attempt-M` — immutable source tag for the exact repository commit used by the run.

Every run has its own concurrency group; newer pushes do not cancel an active build before its recovery step. GitHub Actions artifacts expire after 90 days, while Git history, checkpoint commits and tags remain available.

## Planned work still outstanding

- Truly unbounded simultaneous runtime sessions through per-profile J2ME classloader/runtime isolation.
- Additional runtime lanes beyond twelve only if measured device resources justify them.
- Per-profile proxy/network routing and separate emulator graphics/key-layout profiles.
- Advanced, visible, user-configured input macros.
- Measured RAM/CPU/thermal tuning and robust background-session restoration.
- Real-device testing, especially on the target Android 10 handset.

## Device target

- Minimum Android: 10 / API 29.
- Requested minimum RAM: 2 GB; more RAM is recommended.
- Display: in-game tabs.
- Priority: lowest practical RAM consumption.

## Privacy and safety

The original KnightOnline game JAR, account credentials and personal saves are excluded from this public repository and build artifacts. The original JAR must remain unchanged; imports are copied into the app's private Game Library.

Any macro tooling is intended for visible, user-configured input orchestration only. Do not implement packet manipulation, anti-cheat bypass, exploit automation, credential collection or unattended gameplay intended to evade game/server rules.
