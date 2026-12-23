# RoleDeck runtime isolation RFC

Status: **design gate plus read-only CI anchor audit — no runtime architecture change has been enabled**

Source baseline: `nikita36078/J2ME-Loader@4c6da8438d9226973820b3de902f35efc225d952`

## Why the current 32-lane limit remains

RoleDeck currently isolates each live MIDlet in its own Android process using 32 manifest-declared RoleSlot lanes. The lane pool is finite. Removing the cap by only increasing a constant or reusing an Activity would be unsafe because the pinned J2ME runtime has mutable process-wide state.

A read-only inspection of the pinned upstream source found these shared-state hotspots:

| Runtime source | Shared mutable state observed |
|---|---|
| `javax/microedition/shell/AppClassLoader.java` | Static loader instance, ZIP resource handle, data directory and legacy resource directory |
| `javax/microedition/shell/MidletThread.java` | Static current MIDlet thread and shared start-after-destroy state |
| `javax/microedition/lcdui/Display.java` | Static Display singleton, EventQueue, pointer metadata and multitouch state |
| `javax/microedition/lcdui/Canvas.java` | Static renderer, filter, touch, scale, FPS and related graphics settings |
| `javax/microedition/shell/MidletSystem.java` | Static mutable MIDlet system-property map |
| `javax/microedition/midlet/MIDlet.java` | Static mutable application-property map |
| `javax/microedition/rms/RecordStore.java` | Static RecordStore manager |
| `ru/playsoftware/j2meloader/config/Config.java` | Static mutable emulator, data, config, profile and app directories |

The current process-per-lane architecture masks much of this shared state by giving each live MIDlet a separate process. A child DexClassLoader alone does not isolate state owned by parent-loaded J2ME API classes.

## Target design

A future multi-session host must give every live MIDlet a stable, opaque runtime session ID, separate from its saved profile ID and Android Activity identity.

The session ID must own:

- Class/resource loader, opened ZIP/JAR handles and converted-game paths.
- MIDlet instance, lifecycle state, properties, worker threads and uncaught-error handling.
- Display instance, event queue, Canvas/render state, input mapping and surface lifecycle.
- RMS namespace, file-connection roots, private storage and configuration paths.
- Per-session networking policy and all asynchronous callbacks.

A thread-local scope may help propagate the active session to MIDlet-created threads, but it must not be the only source of truth. Android UI callbacks, renderer callbacks, timers, audio callbacks and executor tasks must explicitly bind the correct session before touching runtime state. Context must be restored in a `finally` block.

Do not use a process-global `ProxySelector`, Display singleton, resource handle or current-MIDlet field as the session selector after consolidation. Replace those with instance-owned state or session-keyed registries whose lifetime is explicitly closed.

## Migration phases

### Phase 0 — source audit and invariants

- Keep the current 32-lane limit.
- Inventory every mutable static field in the pinned J2ME API/runtime packages.
- Classify each field as immutable constant, process-wide Android service, or session-owned state.
- Record the exact upstream source pin and verify the patcher applies to that pin.
- Run `tools/audit_runtime_isolation.py` against the pinned checkout before any RoleDeck patcher. The audit checks known RFC source anchors and emits a JSON inventory in the build recovery bundle. Four Python self-tests cover successful anchors, missing-anchor failure, source read-only behavior and wrong-revision failure. The audit is not a complete Java AST scan.

### Phase 1 — introduce an explicit runtime session object

- Create and test a unique session object before loading a MIDlet.
- Pass it to the loader, lifecycle controller, Display, renderer, storage and networking adapters.
- Add context bind/restore helpers for MIDlet threads and Android callbacks.
- Reject missing or ambiguous session context rather than silently falling back to another profile.

### Phase 2 — loader and lifecycle isolation

- Replace AppClassLoader's singleton fields with session-owned loader/resource state.
- Replace MidletThread's global current instance with per-session lifecycle controllers.
- Isolate MIDlet properties and MidletSystem properties.
- Verify destroy/pause/resume for one MIDlet cannot affect another.

### Phase 3 — display, input and rendering isolation

- Give each MIDlet its own Display, EventQueue, Canvas settings and render lifecycle.
- Bind the correct session around every Android View callback and renderer callback.
- Ensure hidden sessions cannot repaint another session's surface or receive another profile's input.
- Close renderer/audio callbacks when a session is stopped.

### Phase 4 — data and network isolation

- Give RecordStore, FileConnection, Connector and resource access explicit session roots.
- Preserve existing profile RMS/private-save paths during migration.
- Move proxy policy from process-global state to the session's networking adapter.
- Do not claim native TCP/UDP/JNI traffic is isolated until all such paths are explicitly covered and tested.

### Phase 5 — replace the fixed manifest lane pool

Only after Phases 1–4 pass, evaluate using multiple RoleSlot Activity instances in a shared app process instead of one manifest process per lane. Use unique session IDs in Activity intents and back-stack handling. Keep the resource governor bounded by actual memory, PSS and thermal headroom; “unbounded profiles” must never mean unlimited live game sessions.

The migration must be reversible behind a feature flag until device tests pass.

## Required regression gates

1. Run two MIDlets concurrently in one process, both using the same class names and identical RMS store names; each must read/write only its own data.
2. Switch profiles repeatedly while both MIDlets are active; neither receives the other's key/touch input.
3. Change renderer, scale, font, virtual keyboard and sound settings in Profile A; Profile B remains unchanged.
4. Stop/destroy Profile A; Profile B remains started and its Display/Canvas/threads remain usable.
5. Open the same relative resource name from two different JARs; the correct profile-specific bytes are returned.
6. Exercise Connector HTTP, TCP sockets, UDP and file connections under separate policies.
7. Run migration from an existing 32-lane build with profiles, converted games, RMS and saves preserved.
8. Repeat with low-memory and thermal pressure while checking that no new launch is admitted beyond the current dynamic budget.

No fixed lane limit may be removed until these tests pass in CI and the device-validation matrix passes on representative Android hardware.
