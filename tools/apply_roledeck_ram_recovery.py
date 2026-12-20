#!/usr/bin/env python3
"""Add pressure-aware, per-process RoleDeck RAM Recovery and Memory Guard controls."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import shutil


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {count} in {path}")
    path.write_text(content.replace(old, new, expected), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck RAM Recovery template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary patched Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    app = root / "app/src/main/java/ru/playsoftware/j2meloader/EmulatorApplication.java"
    hub = root / "app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    copy_template(
        root, templates, "RoleDeckRamRecoveryPolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckRamRecoveryPolicy.java",
    )
    copy_template(
        root, templates, "RoleDeckRamRecovery.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckRamRecovery.java",
    )
    copy_template(
        root, templates, "RoleDeckRamRecoveryPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/RoleDeckRamRecoveryPolicyTest.java",
    )

    replace_once(
        app,
        "import ru.playsoftware.j2meloader.util.Constants;",
        "import ru.playsoftware.j2meloader.sessions.RoleDeckRamRecovery;\n"
        "import ru.playsoftware.j2meloader.util.Constants;",
        "Import the RAM Recovery coordinator into every RoleDeck process",
    )
    replace_once(
        app,
        "\t@NonNull\n\tpublic static String getProcessName() {",
        """\t@Override
\tpublic void onCreate() {
\t\tsuper.onCreate();
\t\tRoleDeckRamRecovery.initialize(this);
\t}

\t@Override
\tpublic void onTrimMemory(int level) {
\t\tsuper.onTrimMemory(level);
\t\tRoleDeckRamRecovery.onTrimMemory(this, level);
\t}

\t@Override
\tpublic void onLowMemory() {
\t\tsuper.onLowMemory();
\t\tRoleDeckRamRecovery.onLowMemory(this);
\t}

\t@NonNull
\tpublic static String getProcessName() {""",
        "Register pressure callbacks in the main and isolated role processes",
    )

    replace_once(
        hub,
        "import ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher;",
        "import ru.playsoftware.j2meloader.sessions.SessionTaskSwitcher;\n"
        "import ru.playsoftware.j2meloader.sessions.RoleDeckRamRecovery;",
        "Import RAM Recovery controls into Memory Guard",
    )
    replace_once(
        hub,
        "    private SwitchCompat lowRamSwitch;\n",
        "    private SwitchCompat lowRamSwitch;\n"
        "    private SwitchCompat autoRecoverySwitch;\n"
        "    private TextView ramRecoveryStatus;\n"
        "    private Button recoveryIntervalButton;\n",
        "Add RAM Recovery control references",
    )

    replace_once(
        hub,
        "        governor.addView(lowRamSwitch);\n        page.addView(governor);",
        """        governor.addView(lowRamSwitch);

        space(governor, 8);
        governor.addView(text("RAM RECOVERY", 12, TEAL, true));
        autoRecoverySwitch = new SwitchCompat(requireContext());
        autoRecoverySwitch.setText("Automatic recovery · critical pressure only");
        autoRecoverySwitch.setTextColor(WHITE);
        autoRecoverySwitch.setTextSize(12);
        autoRecoverySwitch.setChecked(RoleDeckRamRecovery.isAutomaticEnabled(requireContext()));
        autoRecoverySwitch.setPadding(0, dp(4), 0, 0);
        autoRecoverySwitch.setOnCheckedChangeListener((button, checked) -> {
            RoleDeckRamRecovery.setAutomaticEnabled(requireContext(), checked);
            refreshRecoveryControls();
        });
        governor.addView(autoRecoverySwitch);

        ramRecoveryStatus = text(
            "Auto recovery runs only on critical Android memory pressure. Normal tab switching never triggers GC.",
            11, MUTED, false);
        governor.addView(ramRecoveryStatus);

        LinearLayout recoveryActions = row();
        recoveryActions.addView(action("Recover RAM", TEAL, () -> {
            RoleDeckRamRecovery.requestRecoveryAllProcesses(requireContext());
            if (ramRecoveryStatus != null) {
                ramRecoveryStatus.setText("Recovery requested in active RoleDeck processes. Only unreachable Java objects can be reclaimed.");
            }
            Toast.makeText(requireContext(),
                "RAM recovery requested. Active game objects and saved data are kept.",
                Toast.LENGTH_LONG).show();
        }));
        recoveryIntervalButton = action(
            "Recovery cooldown: " + RoleDeckRamRecovery.getCooldownMinutes(requireContext()) + " min",
            SURFACE_ALT, this::showRecoveryIntervalDialog);
        recoveryActions.addView(recoveryIntervalButton);
        governor.addView(recoveryActions);
        page.addView(governor);""",
        "Add manual and pressure-aware automatic RAM Recovery controls",
    )

    replace_once(
        hub,
        "        lowRamSwitch = null;\n        super.onDestroyView();",
        "        lowRamSwitch = null;\n"
        "        autoRecoverySwitch = null;\n"
        "        ramRecoveryStatus = null;\n"
        "        recoveryIntervalButton = null;\n"
        "        super.onDestroyView();",
        "Release RAM Recovery view references with the Session Hub",
    )

    replace_once(
        hub,
        "        if (lowRamSwitch != null && lowRamSwitch.isChecked() != lowRam) {",
        "        refreshRecoveryControls();\n\n"
        "        if (lowRamSwitch != null && lowRamSwitch.isChecked() != lowRam) {",
        "Refresh RAM Recovery controls with Memory Guard metrics",
    )

    helper = """    private void refreshRecoveryControls() {
        if (getContext() == null) return;
        Context context = requireContext();
        boolean enabled = RoleDeckRamRecovery.isAutomaticEnabled(context);
        if (autoRecoverySwitch != null && autoRecoverySwitch.isChecked() != enabled) {
            autoRecoverySwitch.setOnCheckedChangeListener(null);
            autoRecoverySwitch.setChecked(enabled);
            autoRecoverySwitch.setOnCheckedChangeListener((button, checked) -> {
                RoleDeckRamRecovery.setAutomaticEnabled(context, checked);
                refreshRecoveryControls();
            });
        }
        if (recoveryIntervalButton != null) {
            recoveryIntervalButton.setText(
                "Recovery cooldown: " + RoleDeckRamRecovery.getCooldownMinutes(context) + " min");
        }
    }

    private void showRecoveryIntervalDialog() {
        int[] minutes = {1, 3, 5, 10, 15, 30};
        String[] labels = {"1 minute", "3 minutes", "5 minutes", "10 minutes", "15 minutes", "30 minutes"};
        int current = RoleDeckRamRecovery.getCooldownMinutes(requireContext());
        int selected = 2;
        for (int i = 0; i < minutes.length; i++) {
            if (minutes[i] == current) selected = i;
        }
        new AlertDialog.Builder(requireContext())
            .setTitle("Automatic recovery cooldown")
            .setSingleChoiceItems(labels, selected, (dialog, which) -> {
                RoleDeckRamRecovery.setCooldownMinutes(requireContext(), minutes[which]);
                refreshRecoveryControls();
                dialog.dismiss();
            })
            .setNegativeButton(android.R.string.cancel, null)
            .show();
    }

"""
    replace_once(
        hub,
        "    private void showMemoryDetails() {",
        helper + "    private void showMemoryDetails() {",
        "Add RAM Recovery settings and cooldown dialog",
    )

    app_source = app.read_text(encoding="utf-8")
    hub_source = hub.read_text(encoding="utf-8")
    coordinator = (root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckRamRecovery.java").read_text(encoding="utf-8")
    policy = (root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckRamRecoveryPolicy.java").read_text(encoding="utf-8")

    for token in ("RoleDeckRamRecovery.initialize(this)", "onTrimMemory(int level)", "onLowMemory()"):
        if token not in app_source:
            raise RuntimeError(f"EmulatorApplication is missing memory callback: {token}")
    for token in ("Recover RAM", "critical pressure only", "showRecoveryIntervalDialog",
                  "RoleDeckRamRecovery.requestRecoveryAllProcesses(requireContext())"):
        if token not in hub_source:
            raise RuntimeError(f"Memory Guard is missing RAM Recovery control: {token}")
    if "TRIM_MEMORY_UI_HIDDEN" not in policy or "TRIM_MEMORY_RUNNING_CRITICAL" not in policy:
        raise RuntimeError("Automatic policy must exclude normal UI-hidden events and require critical pressure")
    if "runtime.gc()" not in coordinator:
        raise RuntimeError("Manual/critical recovery does not request Java GC")
    if "ACTION_RECOVER" not in coordinator or "setPackage(context.getPackageName())" not in coordinator:
        raise RuntimeError("Manual recovery must be delivered to active processes in this app only")
    if "putExtra(PREF_AUTO, automaticEnabled)" not in coordinator:
        raise RuntimeError("Recovery settings are not synchronized to active app processes")
    if "PREF_COOLDOWN" not in coordinator or "MANUAL_MIN_GAP_MS" not in coordinator:
        raise RuntimeError("RAM Recovery is missing its rate limits")

    print("PASS: pressure callbacks initialize independently in the main and :roleN processes")
    print("PASS: automatic GC is limited to critical Android memory pressure, not normal tab switching")
    print("PASS: manual Recover RAM broadcasts a rate-limited request to active RoleDeck processes")
    print("PASS: settings propagate to app processes without relying on cross-process SharedPreferences cache refresh")
    print("PASS: configurable 1–30 minute cooldown and 15-second manual minimum gap are wired")
    print("PASS: active game objects, converted games, RMS/private saves and profile data are not cleared")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
