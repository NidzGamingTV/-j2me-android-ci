# RoleDeck — Multi-Profile Java Game Emulator

RoleDeck is an Android environment for organizing and running multiple Java game profiles from one clean control room. It is designed around a simple idea: **keep every profile one tap away without keeping every game process in memory.**

## Product experience

- **RoleDeck Session Hub:** an original dark-ink and teal interface with a live Memory Guard panel, clear active-session capacity, and simple profile actions.
- **Saved profile tabs:** create as many named profiles as needed. Each profile keeps its own game assignment and private save/RMS namespace.
- **Game Vault:** import a local Java game archive once, convert it once, and assign the shared converted game to multiple profiles.
- **In-game profile strip:** switch back to the Session Hub or another saved profile without losing the profile tabs.
- **Memory Guard:** the default Low RAM Priority mode admits fewer simultaneous games on smaller devices. Balanced mode can allow more sessions when the device has enough free memory.
- **Simple controls:** Game, Setup, Launch/Return, Stop & free RAM, Rename, and Remove profile.

## Low-memory design

RoleDeck separates **saved profiles** from **running game sessions**.

A saved profile is a lightweight record and remains in the Session Hub even when its game is stopped. A running game uses an isolated Android process lane and consumes memory. The current build provides twelve reusable lanes, but the RAM governor decides how many can be active at once.

- Around 2 GB of device RAM: Low RAM Priority permits one active game at a time.
- Larger devices may be allowed more active games, depending on total and currently available RAM.
- When Android reports critical memory pressure, RoleDeck blocks new launches instead of blindly starting another process.
- Stop & free RAM closes a running game process but keeps the saved profile. Any progress the game has not written to its own save storage may be lost.

**Important:** many saved tabs do not mean every game is running at the same time. Truly unbounded simultaneous live sessions are not claimed. The longer-term runtime milestone is deeper per-profile classloader/runtime isolation and extensive real-device validation.

## Device target

- Minimum target: Android 10 / API 29.
- Low-RAM target: 2 GB devices, with one active game at a time.
- Recommended: more available RAM for multiple simultaneous game processes.
- Build: Java 21, Android Platform 37.2, Build Tools 36.0.0, NDK 29.0.14206865, Gradle wrapper 9.6.0.

## Build and recovery

- Workflow: [Build RoleDeck Android Emulator](.github/workflows/build-apk.yml)
- Unit tests include profile isolation and deterministic RAM-admission policy tests.
- Every workflow run uploads a recovery bundle with source snapshot, build report, generated APK when successful, and SHA-256 manifest.
- Push/manual runs also write an immutable source tag and persistent checkpoint. Pull-request runs upload artifacts without writing permanent checkpoint commits before merge.

## Privacy and safety

RoleDeck does not bundle game ROMs/JARs, account credentials, or personal save data. Imported local game archives are copied into the app's library; the source archive is not modified. Profile-specific RMS, private files, cache, and virtual filesystem data remain separated.

Macros, if added in a later milestone, must be visible and user-configured input tools. They must not implement packet manipulation, anti-cheat bypass, exploit automation, credential collection, or unattended gameplay designed to evade game/server rules.

## Licensing

RoleDeck's Session Hub, profile-management experience, visual system, Game Vault workflow, and RAM policy are maintained as RoleDeck project work. The underlying Java ME compatibility/conversion runtime includes third-party open-source code; its provenance and required license notices are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Do not remove upstream copyright or license notices from source files.
