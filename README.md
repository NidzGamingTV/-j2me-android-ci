# KnightOnline Multi-Role Emulator — Android Build Pipeline

This repository contains the GitHub Actions workflow for building the **stock Open J2ME Loader baseline APK** as the first compatibility milestone.

## Build workflow

- Workflow: [.github/workflows/build-apk.yml](.github/workflows/build-apk.yml)
- Trigger: push to `main` or manual `workflow_dispatch`.
- Runner: standard `ubuntu-24.04` GitHub-hosted runner.
- Java: 21 (Temurin).
- Android SDK: Platform 37, Build Tools 36.0.0.
- Android NDK: 29.0.14206865.
- Gradle: upstream Gradle wrapper (9.6.0).
- Build task: `:app:assembleOpenDebug`.

The workflow checks out the public upstream source at this pinned commit:

`nikita36078/J2ME-Loader@4c6da8438d9226973820b3de902f35efc225d952`

The TinySoundFont submodule is checked out recursively.

## Scope and privacy

This first APK is the **unmodified Open J2ME Loader baseline**. It is not yet the finished KnightOnline Multi-Role Emulator. The Role Manager, process-isolated character sessions, tabbed session UI, low-RAM scheduler, and macro engine remain future implementation work and must be developed and tested separately.

The KnightOnline game JAR, account credentials, and personal save data are intentionally excluded from this public repository and this build workflow.

## Artifacts

After a successful run, download `j2me-loader-open-debug-apk` from the workflow run's **Artifacts** section. Artifacts are retained for 7 days.
