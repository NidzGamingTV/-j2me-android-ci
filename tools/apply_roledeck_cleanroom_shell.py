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

    render_start = source.index("    private void renderProfiles() {")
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


def remove_legacy_adapter_hook(adapter_text: str) -> str:
    launch_call = "Config.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);"
    pattern = (
        r"(?m)^(?P<indent>[ \t]*)if \(!ru\.playsoftware\.j2meloader\."
        r"RoleDeckCleanRoomShell\.trySelectGame\(v\.getContext\(\), item\.getId\(\), "
        r"item\.getTitle\(\), item\.getPathExt\(\)\)\) \{\s*\n"
        r"[ \t]*Config\.startApp\(v\.getContext\(\), item\.getTitle\(\), "
        r"item\.getPathExt\(\), false\);\s*\n[ \t]*\}"
    )
    adapter_text, count = re.subn(
        pattern, lambda match: match.group("indent") + launch_call, adapter_text, count=1
    )
    if count == 0 and "RoleDeckCleanRoomShell.trySelectGame(" in adapter_text:
        raise RuntimeError("Could not safely remove the obsolete Game Vault interception")
    if "RoleDeckCleanRoomShell.trySelectGame(" in adapter_text:
        raise RuntimeError("AppsListAdapter still routes through the obsolete clean-room shell")
    return adapter_text

def apply(engine: pathlib.Path) -> None:
    main = engine / MAIN_REL
    adapter = engine / ADAPTER_REL
    manager = engine / MANAGER_REL
    library = engine / LIBRARY_REL
    tabs = engine / TABS_REL
    micro_activity = engine / MICRO_ACTIVITY_REL
    role_slot = engine / ROLE_SLOT_REL
    cleanroom = engine / CLEANROOM_REL

    for path in (main, adapter, manager, library, tabs, micro_activity, role_slot):
        if not path.is_file():
            raise FileNotFoundError(path)

    # Normalize the base payload's nested Profile tabs into one Multi-Role Deck.
    manager_source = normalize_manager_deck_source(manager.read_text(encoding="utf-8"))
    manager.write_text(manager_source, encoding="utf-8")

    # The native AccountManagerFragment is the only Manager screen. It owns the
    # Multi-Role Deck cards and per-Profile Game/Setup/Launch/Stop controls.
    manager_source = manager.read_text(encoding="utf-8")
    for token in (
        'brand.addView(text("MULTI-ROLE CONTROL", 10, TEAL, true));',
        "private void renderProfiles()",
        "private View buildProfileCard(SessionAccountStore.Profile profile)",
        "SessionLaunchManager.openProfile(requireContext(), profile.id)",
        "SessionAccountStore.list(requireContext())",
    ):
        if token not in manager_source:
            raise RuntimeError(f"Native Manager Multi-Role Deck contract is missing: {token}")
    if "profileTabs" in manager_source:
        raise RuntimeError("Manager must not render a second Profile tab strip")

    # SessionTabsOverlay is the only horizontal Manager/Profile navigation strip.
    # It sits over a live RoleSlot game: Manager returns to AccountManagerFragment,
    # and each Profile chip raises that Profile's own RoleSlot/game.
    tabs_source = tabs.read_text(encoding="utf-8")
    for token in (
        'managerTab = chip("Manager"',
        "SessionLaunchManager.requestSessionHub(context, RoleSessionContext.getProfileId())",
        "SessionLaunchManager.openProfile(context, profileId)",
        "for (SessionAccountStore.Profile profile : profiles)",
    ):
        if token not in tabs_source:
            raise RuntimeError(f"In-game Manager/Profile sibling tabs are missing: {token}")

    micro_source = micro_activity.read_text(encoding="utf-8")
    if "new ru.playsoftware.j2meloader.sessions.SessionTabsOverlay(this)" not in micro_source:
        raise RuntimeError("MicroActivity does not attach the in-game Manager/Profile tab strip")
    if "sessionTabsOverlay.attach(binding.midletFrame)" not in micro_source:
        raise RuntimeError("In-game Manager/Profile tabs are not attached to the game frame")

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
        "PASS: native AccountManagerFragment is the sole Manager Multi-Role Deck; "
        "SessionTabsOverlay is the only Manager/Profile strip beside live games"
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply_roledeck_cleanroom_shell.py <j2me-loader-checkout>", file=sys.stderr)
        return 2
    apply(pathlib.Path(sys.argv[1]).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
