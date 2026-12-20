# NRO Emulator V5 reference analysis

## Purpose and method

The user supplied `NRO EMULATOR V5.apk` as a working example of multi-account UI and session management. It is a different game and a different emulator architecture from the KnightOnline target. The APK was inspected statically only; it was not installed or executed. Its code, assets, or game-specific behavior are not copied into this project.

## Useful design patterns observed

The reference uses a manager that owns a list of saved game instances, an explicit selected/active instance, start/stop lifecycle operations, and status data for each instance. Each instance has an individual worker/session wrapper and a storage prefix. When the reference switches the visible instance, it also changes which instance's game context is active for input and rendering.

The valuable ideas to adapt are:

- Separate persistent account/instance metadata from the game runtime.
- Make the selected account explicit and visible as a tab.
- Bind each account to a specific imported game.
- Expose real start/stop/switch operations with truthful per-account status.
- Keep mutable game data separated by instance.
- Keep the dashboard usable without pretending unsupported network or automation controls exist.

## Why the runtime architecture is different here

The reference is built around a custom libGDX runtime and same-process game-instance/context management. KnightOnline v4.0.3 is a J2ME MIDlet hosted by J2ME Loader. Its game code has global/static state (including session-related state) and a separate canvas update loop. Directly transplanting the reference's same-process context swapping would risk state collisions between KnightOnline characters.

The current KnightOnline proof of concept therefore uses two Android process slots (`:role1` and `:role2`) with role-specific storage namespaces. This is deliberately different from the reference internals. It is the safer architecture for isolating J2ME static state.

## Current adapted implementation

- Custom `KNIGHTONLINE • SESSION HUB` with two selectable role tabs.
- Persistent account display names and account-to-game path/name assignments.
- Game selection from the J2ME Loader app library, with role identity carried through first-time setup.
- Per-account Game, Setup, Open, and Stop actions.
- In-game Session Hub action returns to the main manager without intentionally finishing the role activity; selecting an existing slot can bring its task back to the foreground while Android retains it.
- Role-specific RMS/private storage, JSR-75 system data, cache, and virtual filesystem namespaces.
- Live main-process CPU, aggregate app-process PSS, main Java heap, and running-slot counts.

## Known limits

- Only two role process slots are implemented.
- Per-account proxy routing is not implemented; no fake proxy control is exposed.
- Separate per-account graphics/key-map configurations are not yet implemented; the emulator's normal per-game configuration remains shared.
- Advanced user-configured macros, low-memory/thermal governance, and device validation remain future work.
- Android may kill a background role under memory pressure. The manager can reopen a retained task, but no app can guarantee background process survival.
- Build success proves compilation/unit tests/APK packaging, not successful login, live network compatibility, two-character gameplay, or stable performance on the Infinix Note 10 Pro.

The original KnightOnline JAR, account credentials, and personal saves remain excluded from this public repository and its recovery bundles.
