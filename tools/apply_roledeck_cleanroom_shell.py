#!/usr/bin/env python3
"""Keep the native RoleDeck Manager deck and avoid injecting a duplicate Profile UI."""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

ART_TEST_SOURCE = ROOT / "branding" / "SessionWorkerClassLoaderArtTest.java"
ADMISSION_SOURCE = ROOT / "branding" / "SessionWorkerAdmissionPolicy.java"
ADMISSION_TEST_SOURCE = ROOT / "branding" / "SessionWorkerAdmissionPolicyTest.java"
WORKER_FACTORY_SOURCE = ROOT / "branding" / "RoleDeckMidletWorkerFactory.java"

MAIN_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/MainActivity.java")
ADAPTER_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/applist/AppsListAdapter.java")
CLEANROOM_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/RoleDeckCleanRoomShell.java")
MANAGER_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java")
LIBRARY_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/GameLibraryFragment.java")
LAUNCH_MANAGER_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java")
TABS_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java")
MICRO_ACTIVITY_REL = pathlib.Path("app/src/main/java/javax/microedition/shell/MicroActivity.java")
ROLE_SLOT_REL = pathlib.Path("app/src/main/java/javax/microedition/shell/RoleSlotActivity.java")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one anchor, found {count}")
    return text.replace(old, new, 1)




def normalize_manager_deck_source(source: str) -> str:
    """Convert the base payload's nested Profile tab/detail UI into peer deck cards."""
    if "profileTabs" not in source:
        if "MULTI-ROLE DECK" not in source or "accountPanel.addView(buildProfileCard(profile))" not in source:
            raise RuntimeError("Manager is missing the native Multi-Role Deck card layout")
        return source

    source, count = re.subn(
        r"(?m)^[ \t]*private LinearLayout profileTabs;\s*\n", "", source, count=1
    )
    if count != 1:
        raise RuntimeError("Could not remove the nested Manager Profile tab field")

    layout_pattern = (
        r"(?ms)^[ \t]*// Quick profile tabs and selected profile details\s*\n"
        r".*?^[ \t]*accountPanel = column\(\);\s*\n"
        r"[ \t]*page\.addView\(accountPanel\);"
    )
    layout_replacement = """        // Multi-Role Deck: every saved Profile is a peer game slot.
        LinearLayout profilesHeader = row();
        profilesHeader.addView(text("MULTI-ROLE DECK", 13, WHITE, true),
            new LinearLayout.LayoutParams(0, dp(28), 1f));
        profileCount = text("0 SAVED", 10, MUTED, true);
        profilesHeader.addView(profileCount);
        page.addView(profilesHeader);

        accountPanel = column();
        page.addView(accountPanel);"""
    source, count = re.subn(layout_pattern, layout_replacement, source, count=1)
    if count != 1:
        raise RuntimeError("Could not replace the Manager's nested Profile strip with the Multi-Role Deck")

    source = re.sub(r"(?m)^[ \t]*profileTabs = null;\s*\n", "", source, count=1)
    source, count = re.subn(
        r"if \(profileTabs == null \|\| accountPanel == null \|\| getContext\(\) == null\) return;",
        "if (accountPanel == null || getContext() == null) return;",
        source, count=1
    )
    if count != 1:
        raise RuntimeError("Could not update the Manager deck lifecycle guard")
    source = re.sub(r"(?m)^[ \t]*profileTabs\.removeAllViews\(\);\s*\n", "", source, count=1)

    render_match = re.search(r"\bprivate\s+void\s+renderProfiles\s*\(\s*\)\s*\{", source)
    if render_match is None:
        raise RuntimeError("Manager renderProfiles() method was not found")
    render_start = render_match.start()
    empty_start = source.index("        if (profiles.isEmpty()) {", render_start)
    loop_start = source.find("        for (SessionAccountStore.Profile profile : profiles) {", render_start, empty_start)
    if loop_start < 0 or "profileTabs.addView(" not in source[loop_start:empty_start]:
        raise RuntimeError("Could not locate the old Profile-tab renderer in Manager")
    source = source[:loop_start] + source[empty_start:]

    selected_card_pattern = (
        r"(?ms)^[ \t]*\} else \{\s*\n"
        r"[ \t]*SessionAccountStore\.Profile selected =\s*\n"
        r"[ \t]*SessionAccountStore\.get\(requireContext\(\), selectedProfileId\);\s*\n"
        r"[ \t]*if \(selected != null\) accountPanel\.addView\(buildProfileCard\(selected\)\);\s*\n"
        r"[ \t]*\}"
    )
    all_cards = """        } else {
            for (SessionAccountStore.Profile profile : profiles) {
                accountPanel.addView(buildProfileCard(profile));
            }
        }"""
    source, count = re.subn(selected_card_pattern, all_cards, source, count=1)
    if count != 1:
        raise RuntimeError("Could not change Manager from one selected Profile detail to all peer game cards")

    source = re.sub(r"(?m)^import android\.content\.ClipData;\s*\n", "", source, count=1)
    source = re.sub(r"(?m)^import android\.view\.DragEvent;\s*\n", "", source, count=1)
    source = source.replace("YOUR PROFILES · NO TAB LIMIT", "MULTI-ROLE DECK")
    source = source.replace("SAVED · NO TAB CAP", "SAVED")
    source = source.replace("Your saved tabs remain here", "Your saved Profiles remain here")

    if "profileTabs" in source or "tabScroll" in source:
        raise RuntimeError("Nested Profile tab UI remains in the Manager after normalization")
    if "accountPanel.addView(buildProfileCard(profile))" not in source:
        raise RuntimeError("The Manager does not render every saved Profile as a peer card")
    return source




def ensure_profile_launch_defaults(manager_source: str) -> str:
    """Create private game settings before first START so the game opens directly."""
    manager_source = replace_once(
        manager_source,
        "import java.io.File;\n",
        "import java.io.File;\nimport java.io.IOException;\n",
        "Import I/O for first-launch Profile settings",
    )
    manager_source = replace_once(
        manager_source,
        "import ru.playsoftware.j2meloader.config.Config;\n",
        "import ru.playsoftware.j2meloader.config.Config;\n"
        "import ru.playsoftware.j2meloader.config.ProfileModel;\n"
        "import ru.playsoftware.j2meloader.config.ProfilesManager;\n"
        "import ru.playsoftware.j2meloader.util.FileUtils;\n",
        "Import Profile default config and copy support",
    )
    helper_method = """    private static boolean ensureProfileConfig(Context context,
            SessionAccountStore.Profile profile) {
        if (context == null || profile == null || profile.gamePath == null) return false;
        File appDir = new File(profile.gamePath);
        File convertedDir = appDir.getParentFile();
        if (convertedDir == null || convertedDir.getParent() == null) return false;
        String workDirectory = convertedDir.getParent();
        File configDir = Config.getAppConfigDir(workDirectory, appDir.getName(), profile.id);
        File configFile = new File(configDir, Config.MIDLET_CONFIG_FILE);
        if (configFile.isFile()) return true;
        if (!configDir.isDirectory() && !configDir.mkdirs()) return false;

        // Reuse an existing shared game config when present. Copy only the config
        // and key-layout files; never overwrite any existing Profile data.
        File sharedDir = new File(workDirectory + Config.MIDLET_CONFIGS_DIR + appDir.getName());
        File sharedConfig = new File(sharedDir, Config.MIDLET_CONFIG_FILE);
        File profileKeyLayout = new File(configDir, Config.MIDLET_KEY_LAYOUT_FILE);
        File sharedKeyLayout = new File(sharedDir, Config.MIDLET_KEY_LAYOUT_FILE);
        try {
            if (sharedConfig.isFile()) {
                FileUtils.copyFileUsingChannel(sharedConfig, configFile);
                if (sharedKeyLayout.isFile() && !profileKeyLayout.isFile()) {
                    FileUtils.copyFileUsingChannel(sharedKeyLayout, profileKeyLayout);
                }
            } else {
                ProfileModel defaults = new ProfileModel(configDir);
                if (!ProfilesManager.saveConfig(defaults)) return false;
                if (sharedKeyLayout.isFile() && !profileKeyLayout.isFile()) {
                    FileUtils.copyFileUsingChannel(sharedKeyLayout, profileKeyLayout);
                }
            }
        } catch (IOException failure) {
            return false;
        }
        return configFile.isFile();
    }

"""
    manager_source = replace_once(
        manager_source,
        "    public static void openProfile(Context context, String profileId) {",
        helper_method + "    public static void openProfile(Context context, String profileId) {",
        "Add isolated default config creation for first Profile launch",
    )
    launch_guard = """        if (!profile.hasGame() || !new File(profile.gamePath).exists()) {
            requestGameLibrary(context, profile.id);
            return;
        }
"""
    open_start = manager_source.index("public static void openProfile(Context context, String profileId)")
    guard_index = manager_source.find(launch_guard, open_start)
    if open_start < 0 or guard_index < 0:
        raise RuntimeError("The native openProfile launch guard was not found")
    launch_guard_replacement = launch_guard + """        if (!ensureProfileConfig(context, profile)) {
            Toast.makeText(context,
                "Unable to prepare this Profile's private game settings. Existing data was not changed.",
                Toast.LENGTH_LONG).show();
            return;
        }
"""
    manager_source = (
        manager_source[:guard_index]
        + launch_guard_replacement
        + manager_source[guard_index + len(launch_guard):]
    )
    return manager_source


def remove_legacy_adapter_hook(adapter_text: str) -> str:
    launch_call = "Config.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);"
    lines = adapter_text.splitlines(keepends=True)
    output = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if "RoleDeckCleanRoomShell.trySelectGame(" not in line:
            output.append(line)
            i += 1
            continue
        indent = line[:len(line) - len(line.lstrip(" \t"))]
        if "if (" not in line or not line.rstrip().endswith("{"):
            raise RuntimeError("Unrecognized legacy Game Vault interception; refusing an unsafe edit")
        call_index = -1
        close_index = -1
        for j in range(i + 1, min(len(lines), i + 8)):
            if "Config.startApp(" in lines[j] and ";" in lines[j]:
                call_index = j
            if call_index >= 0 and lines[j].strip() == "}":
                close_index = j
                break
        if call_index < 0 or close_index < 0:
            raise RuntimeError("Could not safely identify the legacy Game Vault wrapper body")
        actual_call = lines[call_index].strip()
        if actual_call != launch_call:
            raise RuntimeError("Unexpected Game Vault call inside legacy wrapper; refusing to change launch behavior")
        output.append(indent + launch_call + "\n")
        i = close_index + 1
    adapter_text = "".join(output)
    if "RoleDeckCleanRoomShell.trySelectGame(" in adapter_text:
        raise RuntimeError("AppsListAdapter still routes through the obsolete clean-room shell")
    return adapter_text

def apply(engine: pathlib.Path) -> None:
    main = engine / MAIN_REL
    adapter = engine / ADAPTER_REL
    manager = engine / MANAGER_REL
    library = engine / LIBRARY_REL
    launch_manager = engine / LAUNCH_MANAGER_REL
    tabs = engine / TABS_REL
    micro_activity = engine / MICRO_ACTIVITY_REL
    role_slot = engine / ROLE_SLOT_REL
    cleanroom = engine / CLEANROOM_REL

    for path in (main, adapter, manager, library, launch_manager, tabs, micro_activity, role_slot):
        if not path.is_file():
            raise FileNotFoundError(path)

    # Normalize the base payload's nested Profile tabs into one Multi-Role Deck.
    manager_source = normalize_manager_deck_source(manager.read_text(encoding="utf-8"))
    manager.write_text(manager_source, encoding="utf-8")

    launch_source = ensure_profile_launch_defaults(launch_manager.read_text(encoding="utf-8"))
    launch_manager.write_text(launch_source, encoding="utf-8")
    for token in (
        "private static boolean ensureProfileConfig(Context context,",
        "new ProfileModel(configDir)",
        "ProfilesManager.saveConfig(defaults)",
        "Unable to prepare this Profile's private game settings.",
    ):
        if token not in launch_source:
            raise RuntimeError(f"First-launch Profile game configuration is missing: {token}")

    # The native AccountManagerFragment is the only Manager screen. It owns the
    # Multi-Role Deck cards and per-Profile Game/Setup/Launch/Stop controls.
    manager_source = manager.read_text(encoding="utf-8")

    # The branded Manager template may already be wired to the shared host.
    # Accept that production template as-is, but retain a safe rewrite path for
    # any clean upstream Manager source that still uses the legacy RoleSlot APIs.
    legacy_running = "SessionLaunchManager.isProfileRunning(requireContext(), profile)"
    host_running = "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.isProfileRunning"
    legacy_running_count = manager_source.count(legacy_running)
    if legacy_running_count == 3:
        manager_source = manager_source.replace(legacy_running, host_running + "(requireContext(), profile)")
    elif legacy_running_count <= 1 and (
        "RoleDeckHostActivity" in manager_source and ".isProfileRunning" in manager_source
    ):
        # One legacy process lookup is retained by the resource-details screen
        # to show PSS for existing :roleN fallback lanes only. Launch/Remove/Stop
        # controls must all use the shared worker-host helpers above.
        pass
    else:
        raise RuntimeError(
            "Manager must contain either three legacy running checks or the complete worker-host route")

    legacy_open = "SessionLaunchManager.openProfile(requireContext(), profile.id)"
    host_open = "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.openProfile(requireContext(), profile.id)"
    if legacy_open in manager_source:
        manager_source = replace_once(
            manager_source, legacy_open, host_open,
            "Route Manager Launch/Return to the shared per-profile worker host")
    elif not (
        "RoleDeckHostActivity.openProfile(" in manager_source
        and "requireContext(), profile.id)" in manager_source
    ):
        raise RuntimeError("Manager Launch/Return is not connected to the shared worker host")

    legacy_stop = "SessionLaunchManager.stopProfile(requireContext(), profile.id);"
    host_stop = "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.stopProfile(requireContext(), profile.id);"
    if legacy_stop in manager_source:
        manager_source = replace_once(
            manager_source, legacy_stop, host_stop,
            "Route per-Profile Stop to its actual worker host or legacy RoleSlot")
    elif not (
        "RoleDeckHostActivity.stopProfile(" in manager_source
        and "requireContext(), profile.id);" in manager_source
    ):
        raise RuntimeError("Manager Stop is not connected to the shared worker host")

    stop_all_token = "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.stopAllProfiles("
    if stop_all_token not in manager_source:
        stop_all_pattern = r"(?ms)    private void confirmStopAll\(\) \{.*?^    \}"
        stop_all_replacement = """    private void confirmStopAll() {
        int active = ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity
            .runningCount(requireContext());
        if (active == 0) {
            Toast.makeText(requireContext(), "No game sessions are running.", Toast.LENGTH_SHORT).show();
            return;
        }
        new AlertDialog.Builder(requireContext())
            .setTitle("Stop all running games?")
            .setMessage("This closes every active game process to release memory. Saved profile tabs and files remain. Unsaved live progress may be lost.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Stop all", (dialog, which) -> {
                ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.stopAllProfiles(
                    requireContext(), SessionAccountStore.list(requireContext()));
                handler.postDelayed(() -> {
                    renderProfiles();
                    updateMetrics();
                }, 900L);
            }).show();
    }"""
        manager_source, stop_all_count = re.subn(
            stop_all_pattern, stop_all_replacement, manager_source, count=1)
        if stop_all_count != 1:
            raise RuntimeError("Could not route Manager Stop all to shared workers and legacy RoleSlots")

    # Keep the host tab rail synchronized with the authoritative Manager DB.
    render_start = manager_source.index("private void renderProfiles()")
    render_end = manager_source.find("\n    private ", render_start + 1)
    if render_end < 0:
        render_end = len(manager_source)
    render_method = manager_source[render_start:render_end]
    profile_query = (
        "List<SessionAccountStore.Profile> profiles =\n"
        "            SessionAccountStore.list(requireContext());"
    )
    sync_token = "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.syncSavedProfiles(requireContext());"
    if sync_token not in render_method:
        if render_method.count(profile_query) != 1:
            raise RuntimeError("Manager renderProfiles() no longer has one authoritative Profile query")
        render_method = render_method.replace(
            profile_query, profile_query + "\n        " + sync_token, 1)
        manager_source = manager_source[:render_start] + render_method + manager_source[render_end:]
    elif render_method.count(sync_token) != 1:
        raise RuntimeError("Manager must synchronize the authoritative Profile DB exactly once per render")

    manager.write_text(manager_source, encoding="utf-8")

    for token in (
        'brand.addView(text("MULTI-ROLE CONTROL", 10, TEAL, true));',
        "private void renderProfiles()",
        "private View buildProfileCard(SessionAccountStore.Profile profile)",
        "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.openProfile(",
        "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.isProfileRunning(requireContext(), profile)",
        "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.stopProfile(",
        "requireContext(), profile.id);",
        "ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity.stopAllProfiles(",
        "SessionAccountStore.list(requireContext())",
    ):
        if token not in manager_source:
            raise RuntimeError(f"Native Manager Multi-Role Deck/worker-host contract is missing: {token}")
    if "profileTabs" in manager_source:
        raise RuntimeError("Manager must not render a second Profile tab strip")

    # A live game keeps an NRO-style name rail for fast profile switching.
    # The pinned Manager button opens the only full Multi-Role management screen.
    tabs_source = tabs.read_text(encoding="utf-8")
    for token in (
        'managerButton.setText("MANAGER");',
        "managerButton.setContentDescription(",
        "managerButton.setOnClickListener(",
        "SessionLaunchManager.requestSessionHub(",
        "RoleSessionContext.getProfileId()",
        "Gravity.TOP | Gravity.START",
        "private HorizontalScrollView strip;",
        "private LinearLayout tabs;",
        "SessionAccountStore.list(context)",
        "SessionAccountProvider.contentUri(context)",
        "SessionLaunchManager.openProfile(context, profile.id)",
        "private void rebuildTabs(",
        "private void updateTabStates(",
        "strip.bringToFront();",
        "strip.setElevation(dp(18));",
        "view.setClickable(true);",
        "view.setMinHeight(dp(28));",
        "view.setMinWidth(dp(60));",
        "view.setTextSize(11);",
        "tab.setText(profile.name);",
        "Color.rgb(12, 145, 89)",
        "Color.rgb(23, 37, 59)",
        "keepSelectedTabVisible(tab);",
    ):
        if token not in tabs_source:
            raise RuntimeError(f"NRO-style in-game profile rail is incomplete: {token}")
    refresh_start = tabs_source.index("    public void refresh() {")
    refresh_end = tabs_source.index("    private void rebuildTabs(", refresh_start)
    refresh_method = tabs_source[refresh_start:refresh_end]
    if "tabs.removeAllViews()" in refresh_method:
        raise RuntimeError("Profile status refresh must not detach live tab buttons")
    if "updateTabStates(profiles)" not in refresh_method or "ids.equals(displayedProfileIds)" not in refresh_method:
        raise RuntimeError("Stable profile-tab refresh is missing its in-place update path")
    for token in (
        "SessionLaunchManager.requestNewProfile(",
        'chip("+ Add"',
        "profileTabs",
    ):
        if token in tabs_source:
            raise RuntimeError("The live-game profile rail must not add nested management controls: " + token)

    micro_source = micro_activity.read_text(encoding="utf-8")
    if "new ru.playsoftware.j2meloader.sessions.SessionTabsOverlay(this)" not in micro_source:
        raise RuntimeError("MicroActivity does not attach the in-game Manager return control")
    if "sessionTabsOverlay.attach(binding.midletFrame)" not in micro_source:
        raise RuntimeError("The Manager return control is not attached to the live game frame")

    library_source = library.read_text(encoding="utf-8")
    for token in (
        "SessionAccountStore.assignGame(requireContext(), profileId",
        "SessionLaunchManager.openProfile(requireContext(), profileId)",
    ):
        if token not in library_source:
            raise RuntimeError(f"Native Game Vault profile assignment is missing: {token}")

    # Remove the old preview overlay if this patch is ever applied to a previously
    # patched checkout. The normal CI checkout is clean, so these are safe no-ops.
    main_text = main.read_text(encoding="utf-8")
    main_text = re.sub(
        r"^[ \t]*RoleDeckCleanRoomShell\.attach\(this\);\s*\n",
        "",
        main_text,
        flags=re.MULTILINE,
    )
    if "RoleDeckCleanRoomShell.attach(this)" in main_text:
        raise RuntimeError("MainActivity still installs the duplicate Manager/Profile shell")

    adapter_text = remove_legacy_adapter_hook(adapter.read_text(encoding="utf-8"))
    if cleanroom.exists():
        cleanroom.unlink()

    main.write_text(main_text, encoding="utf-8")
    adapter.write_text(adapter_text, encoding="utf-8")

    # Preserve the ART worker/class-loader and memory/thermal admission fixtures.
    art_test = engine / "app/src/androidTest/java/ru/playsoftware/j2meloader/sessions/SessionWorkerClassLoaderArtTest.java"
    admission = engine / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionWorkerAdmissionPolicy.java"
    admission_test = engine / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerAdmissionPolicyTest.java"
    worker_factory = engine / "app/src/main/java/javax/microedition/shell/RoleDeckMidletWorkerFactory.java"
    for target, source in (
        (art_test, ART_TEST_SOURCE),
        (admission, ADMISSION_SOURCE),
        (admission_test, ADMISSION_TEST_SOURCE),
        (worker_factory, WORKER_FACTORY_SOURCE),
    ):
        if not source.is_file():
            raise FileNotFoundError(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

    print(
        "PASS: AccountManagerFragment owns the only Multi-Role Deck; "
        "live game screens expose a single Manager return control"
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply_roledeck_cleanroom_shell.py <j2me-loader-checkout>", file=sys.stderr)
        return 2
    apply(pathlib.Path(sys.argv[1]).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
