# KnightOnline Multi-Role Emulator — Android Build Pipeline

This public repository contains the GitHub Actions build pipeline and the maintained source patch for the first KnightOnline multi-role isolation milestone.

## Build workflow

- Workflow: [.github/workflows/build-apk.yml](.github/workflows/build-apk.yml)
- Trigger: push to `main` or manual `workflow_dispatch`.
- Runner: standard `ubuntu-24.04` GitHub-hosted runner.
- Java: 21 (Temurin).
- Android SDK: Platform 37.2, Build Tools 36.0.0.
- Android NDK: 29.0.14206865.
- Gradle: pinned upstream Gradle wrapper (9.6.0).
- Build tasks: `:app:testOpenDebugUnitTest :app:assembleOpenDebug`.

The workflow checks out the public upstream J2ME Loader source at this pinned revision:

`nikita36078/J2ME-Loader@4c6da8438d9226973820b3de902f35efc225d952`

It then decodes and runs `tools/apply_multirole_patch.py.gz.b64` against that temporary checkout. The original upstream source revision remains pinned; no game JAR or account data is added to this repository.

## Current implementation milestone

The maintained patch introduces an initial two-role proof of concept:

- Two distinct Android process slots: `:role1` and `:role2`.
- Context-menu actions to launch an imported, configured MIDlet in isolated Role 1 or Role 2.
- Role-ID validation and per-role data-root namespacing.
- Per-role RMS/private files, JSR-75 system data, cache, and virtual C:/E: filesystem roots.
- A conservative process-slot occupancy check to avoid starting another session in an already occupied slot.
- Unit tests for role-ID safety and data namespace generation.

**Not yet implemented:** the full tabbed Role Manager, persistent named role profiles, foreground/background tab switching, memory/thermal resource governor, and Advanced Macro Engine. The initial proof of concept has two finite process slots; it does not promise that two sessions will be stable on every 2 GB device. Real phone testing and measured concurrency are still required.

## Build artifacts

A successful workflow uploads `knightonline-multirole-role-isolation-apk` for 7 days. Use the artifact from the latest successful run. Previous stock baseline artifacts may be named `j2me-loader-open-debug-apk` and are not the same as the patched role-isolation milestone.

## Privacy and safety

The KnightOnline game JAR, account credentials, and personal save data are intentionally excluded from this public repository and workflow artifacts. Import the original JAR locally into the installed app. The original game JAR must remain unchanged.

Macros, once implemented, are intended for visible, user-configured input orchestration only. Do not implement packet manipulation, anti-cheat bypass, exploit automation, credential collection, or unattended gameplay intended to evade game/server rules.
