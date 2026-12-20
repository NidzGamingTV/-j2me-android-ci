# RoleDeck — Multi-Profile Java Game Emulator

RoleDeck is an Android environment for organizing and running multiple Java game profiles from one clean control room. It is designed around a simple idea: **keep every profile one tap away without keeping every game process in memory.**

## Product experience

- **RoleDeck Session Hub:** an original dark-ink and teal interface with a live Memory Guard panel, clear active-session capacity, and simple profile actions.
- **Saved profile tabs:** create as many named profiles as needed—there is no fixed saved-profile/tab count cap. Every saved profile is rendered in a horizontally scrollable deck and keeps its own game assignment, color identity, deck position, and private save/RMS namespace. Long-press and drag tabs to reorder them.
- **Game Vault:** import a local Java game archive once, convert it once, and assign the shared converted game to multiple profiles.
- **In-game profile strip:** switch back to the Session Hub or another saved profile without losing the profile tabs.
- **Memory Guard:** the default Low RAM Priority mode admits fewer simultaneous games on smaller devices. Balanced mode can allow more sessions when the device has enough free memory.
- **Profile Deck:** six saved color identities, matching initials/avatar accents, native drag-and-drop tab reordering, and Move earlier/later controls for accessibility.
- **Simple controls:** Game, Setup, Launch/Return, Stop & free RAM, Rename, Personalize color, Reorder, and Remove profile.

## Profile Deck customization

Each saved profile has its own accent color and persistent position in the tab strip. Long-press a tab and drag it before another profile to change the order; Move earlier and Move later controls provide an accessible alternative. New profiles receive a palette color automatically, and users can choose Teal, Blue, Amber, Violet, Rose, or Mint. The v2-to-v3 SQLite migration adds only color and order columns to the existing profile table; it does not reset or recreate profile rows, change IDs, or move game/RMS/private save data.

## Live profile switching

Each of the twelve runtime lanes has its **own Android task affinity** as well as its isolated process. This prevents Android from reusing one profile's single-task activity stack and clearing another profile when a tab is opened.

When a saved profile is already running, RoleDeck now brings that exact Android task to the foreground. It does not send another MIDlet launch intent. During an intentional profile-tab or Session Hub switch, RoleDeck also skips the outgoing MIDlet's `pauseApp()` callback; some older games treat the following `startApp()` as a fresh login/start screen even though the process still exists. The session therefore stays loaded while the user moves between RoleDeck profiles.

Ordinary Android backgrounding (for example, pressing Home or receiving a phone call) still follows the normal pause lifecycle. The tab-switch suppression is one-shot and expires quickly so it cannot accidentally disable normal pausing.

**Android memory limitation:** Android can still reclaim a background process under severe system-wide memory pressure. No application can guarantee that every heavy game process stays alive indefinitely on a low-RAM device. If Android kills a process, RoleDeck must start that profile again from the game's last saved data; unsaved live progress may be lost. Memory Guard limits how many live sessions may be started, and Stop & free RAM remains an explicit user action.

## Adaptive Memory Guard

The Session Hub samples Android process PSS for the main app and each active `:roleN` process. The admission policy combines total/available device RAM, measured average live-session PSS, a protected system-memory reserve, Low RAM Priority, and Android thermal status. Moderate thermal pressure lowers the session ceiling; severe thermal pressure blocks new launches but does not kill already-running games. If Android does not provide a reliable process list, the governor fails closed rather than assuming that memory or lanes are free.

PSS is an estimate and can change while a game runs. It improves admission decisions but is not a guarantee against Android reclaiming a background process.

## Interrupted-session recovery

Each profile stores its session lifecycle state separately from its game data: Starting, Running, Stopped, or Interrupted. A RoleSlot process records a successful start in the existing profile database. While the Session Hub is visible, it checks whether a previously running lane is still present in Android's process list. A startup grace period and two time-separated missing observations are required before a profile is marked Interrupted, reducing false positives during launch and transient process-list gaps.

When Android has reclaimed a process, the profile tab remains saved and displays **Resume**. The game is reopened using the existing profile and its last saved game/RMS data. RoleDeck does not claim to restore unsaved live RAM state; unsaved progress may be lost. The v1-to-v2 profile database migration adds only session metadata columns and leaves profile IDs, game assignments, paths and RMS/private save directories unchanged.

## Unlimited saved profiles vs. live game sessions

The number of saved profile records and visible Profile Deck tabs has no fixed application cap. The deck is horizontally scrollable and renders the complete profile list; adding another profile never requires closing or replacing an older tab.

Running a game is a separate resource decision. This build currently has twelve predeclared isolated Android runtime lanes, and the PSS/thermal-aware Memory Guard may admit fewer live games based on available RAM, measured game memory and device heat. This is not a two-tab restriction: saved profiles remain unlimited even when only one or two games can safely run at the same time. Truly unlimited simultaneous live game processes are not technically safe or possible on finite-RAM Android devices.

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
- Unit tests include profile isolation, deterministic RAM-admission policy, PSS-aware capacity calculations, thermal throttling, one-shot tab-switch lifecycle tests, profile color validation, and profile tab reordering.
- Every workflow run uploads a recovery bundle with source snapshot, build report, generated APK when successful, and SHA-256 manifest.
- Push/manual runs also write an immutable source tag and persistent checkpoint. Pull-request runs upload artifacts without writing permanent checkpoint commits before merge.

## Privacy and safety

RoleDeck does not bundle game ROMs/JARs, account credentials, or personal save data. Imported local game archives are copied into the app's library; the source archive is not modified. Profile-specific RMS, private files, cache, and virtual filesystem data remain separated.

Macros, if added in a later milestone, must be visible and user-configured input tools. They must not implement packet manipulation, anti-cheat bypass, exploit automation, credential collection, or unattended gameplay designed to evade game/server rules.

## Licensing

RoleDeck's Session Hub, profile-management experience, visual system, Game Vault workflow, and RAM policy are maintained as RoleDeck project work. The underlying Java ME compatibility/conversion runtime includes third-party open-source code; its provenance and required license notices are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Do not remove upstream copyright or license notices from source files.
