# Build recovery checkpoint — run 15, attempt 1

- Build result: **SUCCESS**
- Workflow run: https://github.com/NidzGamingTV/-j2me-android-ci/actions/runs/50561945766
- Repository source commit: `e67d84f0730f2d1dd179aa9e11da0fd30bbb46ed`
- Upstream source: `nikita36078/J2ME-Loader@4c6da8438d9226973820b3de902f35efc225d952`
- Build artifact: `knightonline-multirole-role-isolation-apk`, ID `17339781171`, SHA-256 `e2eb1cee330ffb0a18b3f746074a6d3c0baa8779c5f6aec2152a1354a13505c9`
- Recovery bundle: `knightonline-build-checkpoint-run-15-attempt-1`, ID `17339581759`, expires 2027-03-20
- Recovery bundle SHA-256: `f580d09221ccf1f7ee58cacdcb734d80b4c609b0ea82bdd4dff95fd6ad34ee94`
- Recovery bundle verified: ZIP CRC PASS; all six entries listed in `SHA256SUMS` passed.
- Bundle includes the exact workflow, patcher source, README, post-patch upstream source snapshot, APK, checkpoint report, and checksums.
- Target: Android 10 / API 29 minimum; Java 21; Platform 37.2; Build Tools 36.0.0; NDK 29.0.14206865; Gradle 9.6.0.
- Current milestone: two isolated Android process slots with role-specific mutable storage paths.
- Remaining: full tabbed Role Manager, persistent named profiles, Advanced Macro Engine, low-RAM governor, and physical-device testing.
- Excluded: original KnightOnline game JAR, credentials, and personal save data.

## Earlier verified builds

- Run #5 (stock baseline): https://github.com/NidzGamingTV/-j2me-android-ci/actions/runs/50551411429 — SUCCESS.
- Run #12 (initial two-role POC): https://github.com/NidzGamingTV/-j2me-android-ci/actions/runs/50552879873 — SUCCESS.
- Run #14 (API 29 and singleTask refinement): https://github.com/NidzGamingTV/-j2me-android-ci/actions/runs/50553180889 — SUCCESS.

This is the canonical corrected path for run 15. The first auto-generated path used an undefined attempt suffix; the next workflow revisions read the attempt number from the runner-provided `GITHUB_RUN_ATTEMPT` environment variable.
