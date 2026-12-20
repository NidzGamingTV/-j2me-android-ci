# RoleDeck pending-milestone test candidate

This branch is a test candidate built on top of successful checkpoint Run #74. It preserves the twelve isolated Android process lanes while adding per-profile configuration and bounded, visible user controls.

## Implemented in this branch

### Per-profile graphics and key settings

Each RoleDeck profile now uses its own J2ME config directory:

\`configs/roles/<profile-id>/<converted-game-directory>/\`

The first profile-scoped setup copies the existing shared game configuration into the new profile directory as a starting point. Subsequent graphics, virtual-keyboard layout and key-mapping changes are saved to that profile directory and do not overwrite the shared game defaults or another profile's settings. Existing profile save/RMS namespaces are unchanged.

### Per-profile proxy selection

Each profile can select \`DIRECT\`, \`HTTP\` or \`SOCKS\`, with a host and port for HTTP/SOCKS. The selected Java \`ProxySelector\` is installed inside the profile's isolated \`:roleN\` process before the MIDlet is loaded, so profiles do not overwrite each other's selector.

Scope limitation: this controls Java networking APIs that consult \`ProxySelector\` (including ordinary URL/HTTP connections). It is not a VPN or device-wide tunnel. Native/JNI sockets, UDP and other traffic that bypasses Java's selector may use the normal network route. Loopback and \`.local\` destinations bypass the proxy.

### Explicit profile input macros

The Session Hub stores a comma-separated sequence of supported key presses for each profile. The in-game menu exposes **Play profile macro**. Playback requires an explicit user action, is limited to 16 key presses and an 80–500 ms inter-press delay, and stops issuing input when the activity is finishing. It does not run in the background, loop unattended or automate network actions. Supported tokens are \`UP\`, \`DOWN\`, \`LEFT\`, \`RIGHT\`, \`FIRE\`, \`A\`, \`B\`, \`SOFT_LEFT\`, \`SOFT_RIGHT\` and \`0\`–\`9\`.

## Original RoleDeck Studio interface

The settings experience has been redesigned as a RoleDeck-owned workspace:
- Distinct graphite/orchid/citrus theme and game identity header.
- Live resolution, renderer and control summary.
- Horizontal jumps for Display, Type, Controls, Sound, Performance and System.
- One-tap access to resolution presets, font presets and key mappings.
- Fixed Save & Play / Save Profile Preset action dock.
- Advanced system-property editor collapsed by default and opened only on demand.

The settings model and existing engine controls are preserved; this is a presentation and navigation redesign, not a replacement emulator implementation.

## Not claimed as completed

### Unbounded simultaneous sessions

The runtime remains capped at twelve live lanes. The current architecture has one MIDlet per Android process; the app loader, resource access and runtime context contain process-wide/static state. Merely changing the lane constant or placing multiple MIDlets behind another Activity would risk cross-profile corruption of display state, MIDlet threads, RMS, resource lookup and file paths.

A safe unbounded-session project requires a per-session runtime context across the class loader, resource loader, display/canvas, MIDlet thread/lifecycle, virtual keyboard, file connection and RMS services, followed by concurrency and memory-pressure tests. This branch intentionally does not remove the twelve-lane guard.

### Full network isolation

Java proxy selection is implemented, but a true per-profile route for native sockets and UDP requires a separately designed Android network/VPN layer and explicit user-granted permissions. That is not claimed in this test build.

### Low-RAM/background tuning

The existing PSS/available-memory/thermal-aware Memory Guard and critical-pressure-only recovery behavior remain in place. This branch does not change admission thresholds without measurements from target devices. Android can reclaim cached/background game processes under severe system pressure; unsaved live state is not guaranteed.

## Validation status

CI validates compilation, JVM/unit tests and Open Debug APK assembly. These checks do not replace device testing.

Physical-device validation is **NOT TESTED** by this workflow. On the target phone, check:
1. Existing profiles launch and resume; pre-existing RMS/private save data is intact.
2. Change graphics scale/filter and key mappings in Profile A; verify Profile B retains its own settings for the same game.
3. Test DIRECT, a reachable HTTP proxy, and a reachable SOCKS proxy with a Java networking test. Confirm that local destinations bypass the proxy. Do not assume UDP/native traffic is routed through it.
4. Save a short macro and invoke it manually from the in-game menu. Confirm cancellation by leaving the activity, key ordering, and expected game response.
5. Test low-RAM behavior with one heavy game, several lighter games, background/foreground transitions, thermal pressure and Android process reclamation. Verify Resume uses the game's saved data.
6. Check Android Recents/back-stack behavior and profile switching on the actual OEM build.

Never use important save data as the only copy during early testing. Back up profile saves before installing a test build.
