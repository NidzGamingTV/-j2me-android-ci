# Build recovery checkpoint — run 40, attempt 1
- Build result: **success**
- Workflow run: https://github.com/NidzGamingTV/-j2me-android-ci/actions/runs/50598491044
- Repository source commit: `24bf52b07d990112418ac5c33623f10cd5461df5`
- Immutable source tag: `build-checkpoints/run-40-attempt-1`
- Workflow: `.github/workflows/build-apk.yml`
- Patch: `tools/apply_multirole_patch.py`
- Recovery bundle: knightonline-build-checkpoint-run-40-attempt-1 (artifact ID 17354563289, expires 2027-03-20T07:50:40Z)
- Upstream source: `nikita36078/J2ME-Loader@4c6da8438d9226973820b3de902f35efc225d952`
- Target: Android 10 / API 29 minimum; Java 21; Platform 37.2; Build Tools 36.0.0; NDK 29.0.14206865.
- Current milestone: unlimited saved profile records, shared converted Game Library with internal JAR-to-DEX import/conversion, always-visible in-game profile tabs, profile-scoped storage, and eight reusable isolated Android runtime lanes with RAM-aware active-session admission.
- Remaining: unbounded simultaneous sessions (per-profile J2ME classloader/runtime refactor); more concurrent runtime lanes; per-profile proxy/network routing; separate graphics/key profiles; advanced macros; low-RAM/background tuning; and target-device validation.
- Original game JAR, credentials, and personal saves are excluded.

This repository checkpoint is stored separately from the downloadable recovery artifact so the project can be resumed even if a chat is lost.