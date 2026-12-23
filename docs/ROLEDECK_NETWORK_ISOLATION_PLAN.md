# RoleDeck network isolation plan

Status: **Java HTTP/SOCKS proxy selection implemented; full native/UDP per-profile routing not implemented**

## Current behavior

Each current RoleDeck `:roleN` process loads its saved profile's `DIRECT`, `HTTP` or `SOCKS` settings and installs a Java `ProxySelector` before MIDlet startup.

This covers Java networking APIs that consult the default `ProxySelector`. It is not a packet tunnel and does not promise to route:

- Native/JNI sockets.
- UDP/datagram traffic that bypasses the Java proxy selector.
- Libraries that open their own sockets or implement their own resolver/transport.
- Traffic emitted outside the Java proxy-aware APIs.

Loopback, localhost and `.local` destinations intentionally bypass the proxy.

Important consolidation constraint: `ProxySelector.setDefault()` is process-global. If multiple MIDlets are ever moved into one process, the current implementation would allow one profile's settings to replace another profile's selector. It must be replaced by per-session networking adapters before the shared-process runtime is enabled.

## Why a package VPN is not a per-profile solution

Android's documented per-app VPN allow/disallow lists operate on installed application package names, not RoleDeck saved-profile IDs. All RoleDeck sessions currently run under the same installed application package. A single VPN allow-list therefore cannot distinguish Profile A from Profile B.

Android's VPN guide also states that only one VPN service is active per Android user/profile at a time. Starting a second VPN service replaces the first. A separate VpnService for every saved RoleDeck profile is therefore not a valid design.

References:
- Android VPN guide: https://developer.android.com/develop/connectivity/vpn
- VpnService.Builder: https://developer.android.com/reference/android/net/VpnService.Builder

## Required design before claiming full isolation

A separate design is required for any stronger per-profile routing. It must define:

- TCP, UDP, DNS and native/JNI socket coverage.
- Per-session identity propagation down to the socket creation point.
- How sockets are associated with a profile after asynchronous handoff.
- Tunnel lifecycle, reconnect, cancellation and failure behavior.
- User consent, VPN ownership, notification and Android-version behavior.
- Leak protection: what happens when the selected proxy/tunnel is unavailable.
- Compatibility with games that require direct UDP or local network discovery.

A VpnService may be appropriate for an app-wide tunnel or a user-selected global route, but it does not by itself provide separate routes for several RoleDeck profiles sharing one package/process identity.

## Current user-facing contract

Until a per-session socket layer is implemented and tested:

- Label the existing setting as **Java HTTP/SOCKS proxy**.
- State clearly that native/JNI and UDP traffic may bypass it.
- Do not label this feature “VPN”, “all traffic”, “network isolation” or “anonymous mode”.
- Keep DIRECT as the default.
- Never silently inject credentials into proxy settings or copy proxy credentials into another profile.

## Acceptance tests for a future full-routing milestone

- A Java HTTP request from each profile reaches only its configured proxy.
- Java TCP and raw Socket paths are tested separately.
- UDP/datagram and native/JNI paths are captured separately.
- DNS resolution is checked for direct and proxied requests.
- A proxy outage does not silently fall back to DIRECT when a strict mode is selected.
- Changing Profile A's network settings does not change Profile B's route.
- Profile switching and process recovery preserve each profile's selected policy.
