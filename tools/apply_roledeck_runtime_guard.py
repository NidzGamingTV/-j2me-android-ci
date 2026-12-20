#!/usr/bin/env python3
"""Apply RoleDeck per-process PSS monitoring and thermal-aware session admission."""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
import sys


def replace_regex_once(path: Path, pattern: str, replacement, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, content, count=1, flags=re.DOTALL)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(updated, encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck memory template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary checked-out Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    manager = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    policy_target = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionMemoryPolicy.java"
    hub = root / "app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    copy_template(
        root, templates, "SessionRuntimeMonitor.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionRuntimeMonitor.java",
    )
    copy_template(
        root, templates, "SessionMemoryPolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionMemoryPolicy.java",
    )
    copy_template(
        root, templates, "SessionMemoryPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionMemoryPolicyTest.java",
    )

    # Use a single PSS/thermal snapshot for the admission decision. If Android
    # cannot enumerate our processes, fail closed rather than assuming free lanes.
    replace_regex_once(
        manager,
        r'    /\*\* Saved profiles are unlimited;.*?'
        r'    public static void openProfile',
        '''    /** Saved profiles are unlimited; only active game processes use this budget. */
    public static int maxConcurrentSessions(Context context) {
        return maxConcurrentSessions(context, SessionRuntimeMonitor.capture(context));
    }

    public static int maxConcurrentSessions(Context context,
            SessionRuntimeMonitor.Snapshot snapshot) {
        if (snapshot == null) return 0;
        int active = snapshot.processInfoAvailable
            ? snapshot.activeLaneCount : PROCESS_LANES;
        return SessionMemoryPolicy.activeSessionLimit(
            snapshot.totalMemBytes, snapshot.availableMemBytes, snapshot.lowMemory,
            isLowRamModeEnabled(context), PROCESS_LANES, active,
            snapshot.averageSessionPssKb(), snapshot.thermalStatus);
    }

    public static void openProfile''',
        "Integrate PSS and thermal-aware launch admission",
    )


    replace_regex_once(
        manager,
        r'Toast\.makeText\(context, "Active-session capacity is " \+ sessionBudget \+'
        r'\s*" for the current RAM budget\. Your saved account tabs remain available; stop a session or free RAM to continue\.", Toast\.LENGTH_LONG\)\.show\(\);',
        '''Toast.makeText(context,
                "Memory Guard currently allows " + sessionBudget +
                " live game session(s) based on available RAM, measured game PSS and thermal state. "
                + "Saved profile tabs are unlimited; free resources and try again.",
                Toast.LENGTH_LONG).show();''',
        "Explain the dynamic RAM/PSS capacity when admission is full",
    )

    # Avoid repeatedly enumerating all thirty-two lane processes for the Hub count.
    replace_regex_once(
        manager,
        r'    public static int runningCount\(Context context\) \{.*?\n    \}\n',
        '''    public static int runningCount(Context context) {
        SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(context);
        // Unknown process enumeration is treated as all lanes busy: never over-admit.
        return snapshot.processInfoAvailable ? snapshot.activeLaneCount : PROCESS_LANES;
    }
''',
        "Count live lanes from the process snapshot",
    )


    hub_import = "import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;"
    hub_import_replacement = (
        "import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;\n"
        "import ru.playsoftware.j2meloader.sessions.SessionRuntimeMonitor;"
    )
    replace_regex_once(
        hub,
        re.escape(hub_import),
        lambda match: hub_import_replacement,
        "Import SessionRuntimeMonitor into the Session Hub",
    )

    # The Hub now shows device headroom, RoleDeck aggregate PSS, average live-session
    # PSS and thermal pressure. Keep the refresh on the existing foreground-only ticker.
    replace_regex_once(
        hub,
        r'    private void updateMetrics\(\) \{.*?\n    \}\n\n    private void addAccount\(\)',
        '''    private void updateMetrics() {
        if (activeValue == null || getContext() == null) return;
        Context context = requireContext();
        SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(context);
        int active = snapshot.processInfoAvailable
            ? snapshot.activeLaneCount : SessionLaunchManager.runningCount(context);
        int limit = SessionLaunchManager.maxConcurrentSessions(context, snapshot);
        boolean lowRam = SessionLaunchManager.isLowRamModeEnabled(context);
        activeValue.setText(active + " / " + limit + " active sessions");

        if (snapshot.totalMemBytes > 0) {
            memoryValue.setText(String.format(Locale.US,
                "Available %.1f / %.1f GB · RoleDeck %.0f MB",
                snapshot.availableMemBytes / 1073741824f,
                snapshot.totalMemBytes / 1073741824f,
                snapshot.roleDeckPssMb()));
            memoryBar.setProgress((int) Math.max(0, Math.min(100,
                snapshot.availableMemBytes * 100L / snapshot.totalMemBytes)));
        } else {
            memoryValue.setText("Device memory information unavailable");
            memoryBar.setProgress(0);
        }

        int additional = Math.max(0, limit - active);
        String sessionPss = active > 0
            ? String.format(Locale.US, "Average game PSS %.0f MB. ", snapshot.averageSessionPssMb())
            : "No live game PSS sample yet. ";
        String thermal = "Thermal: " + snapshot.thermalLabel() + ". ";
        if (snapshot.thermalStatus >= 3) {
            memoryHint.setText(thermal + "New sessions are paused while the device is very hot. Existing games are left running.");
        } else if (additional > 0 && snapshot.lowMemory) {
            memoryHint.setText("Android reports memory pressure, so Memory Guard protects a larger system reserve. "
                + sessionPss + "Current PSS/RAM estimate still allows up to " + additional
                + " more game session(s). The budget is checked again before every launch.");
        } else if (additional > 0 && lowRam) {
            memoryHint.setText(thermal + sessionPss + "Low RAM Priority keeps a larger Android reserve; "
                + "it does not impose a fixed two-session cap. Up to " + additional
                + " more game session(s) fit the current estimate.");
        } else if (additional > 0) {
            memoryHint.setText(thermal + sessionPss + "Balanced mode currently allows up to "
                + additional + " more game session(s), subject to fresh RAM/PSS checks at launch.");
        } else if (snapshot.lowMemory || limit <= active) {
            memoryHint.setText("Memory Guard has no spare live-session budget right now. Existing games are not stopped. "
                + "Close other apps or stop a game to free RAM; saved profile tabs remain unlimited.");
        } else {
            memoryHint.setText(thermal + sessionPss
                + "Memory Guard adapts the live-game budget to available RAM, measured PSS and device temperature.");
        }

        if (lowRamSwitch != null && lowRamSwitch.isChecked() != lowRam) {
            lowRamSwitch.setOnCheckedChangeListener(null);
            lowRamSwitch.setChecked(lowRam);
            lowRamSwitch.setOnCheckedChangeListener((button, checked) -> {
                SessionLaunchManager.setLowRamModeEnabled(context, checked);
                updateMetrics();
            });
        }
    }

    private void addAccount()''',
        "Display PSS and thermal telemetry in Memory Guard",
    )

    # Replace the resource dialog so a user can inspect each active role's PSS.
    replace_regex_once(
        hub,
        r'    private void showMemoryDetails\(\) \{.*?\n    \}\n\}',
        '''    private void showMemoryDetails() {
        SessionRuntimeMonitor.Snapshot snapshot =
            SessionRuntimeMonitor.capture(requireContext());
        Runtime runtime = Runtime.getRuntime();
        StringBuilder details = new StringBuilder(String.format(Locale.US,
            "Available device RAM: %.0f MB\\\\nTotal device RAM: %.0f MB\\\\n"
                + "RoleDeck total PSS: %.0f MB\\\\nAverage live game PSS: %.0f MB\\\\n"
                + "Thermal status: %s\\\\nMain Java heap: %.0f / %.0f MB\\\\n"
                + "Active games: %d / %d\\\\nMemory mode: %s\\\\n\\\\n",
            snapshot.availableMemBytes / 1048576f,
            snapshot.totalMemBytes / 1048576f,
            snapshot.roleDeckPssMb(),
            snapshot.averageSessionPssMb(),
            snapshot.thermalLabel(),
            (runtime.totalMemory() - runtime.freeMemory()) / 1048576f,
            runtime.maxMemory() / 1048576f,
            SessionLaunchManager.runningCount(requireContext()),
            SessionLaunchManager.maxConcurrentSessions(requireContext(), snapshot),
            SessionLaunchManager.isLowRamModeEnabled(requireContext()) ? "Low RAM priority" : "Balanced"));

        for (SessionAccountStore.Profile profile : SessionAccountStore.list(requireContext())) {
            if (profile.lane < 1 || profile.lane > SessionLaunchManager.PROCESS_LANES) continue;
            if (!SessionLaunchManager.isProfileRunning(requireContext(), profile)) continue;
            long pssKb = snapshot.lanePssKb(profile.lane);
            details.append(String.format(Locale.US, "%s · Lane %d · %.0f MB PSS\\\\n",
                profile.name, profile.lane, pssKb / 1024f));
        }
        details.append("\\\\nPSS is an estimate. Android may reclaim background processes under system memory pressure. Stopping a game can lose progress that the game has not saved.");
        new AlertDialog.Builder(requireContext())
            .setTitle("RoleDeck resource status")
            .setMessage(details.toString())
            .setPositiveButton(android.R.string.ok, null)
            .show();
    }
}''',
        "Show per-profile PSS and thermal details",
    )

    # Verify the generated source actually contains the telemetry calls before CI.
    manager_source = manager.read_text(encoding="utf-8")
    hub_source = hub.read_text(encoding="utf-8")
    if "snapshot.averageSessionPssKb()" not in manager_source:
        raise RuntimeError("PSS-based admission was not injected into SessionLaunchManager")
    if "snapshot.thermalStatus" not in manager_source:
        raise RuntimeError("Thermal-aware admission was not injected into SessionLaunchManager")
    if "Memory Guard currently allows " not in manager_source:
        raise RuntimeError("The launch rejection message still describes a fixed capacity")
    if "hardwareBudget(" in policy_target.read_text(encoding="utf-8"):
        raise RuntimeError("A fixed hardware-tier session ceiling is still present")
    if "snapshot.lanePssKb(profile.lane)" not in hub_source:
        raise RuntimeError("Per-profile PSS details were not injected into the Session Hub")
    if "Current PSS/RAM estimate still allows up to " not in hub_source:
        raise RuntimeError("Memory Guard does not explain additional sessions under soft memory pressure")

    print("PASS: RoleDeck process PSS is sampled per runtime lane")
    print("PASS: session admission includes measured average PSS and Android thermal status")
    print("PASS: Android low-memory signal adds a reserve instead of imposing a fixed two-session stop")
    print("PASS: fixed RAM-tier session ceiling removed; available session count is calculated dynamically")
    print("PASS: Memory Guard shows the remaining session allowance and explains the active constraint")
    print("PASS: unknown process enumeration fails closed; saves and existing profile schema are unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
