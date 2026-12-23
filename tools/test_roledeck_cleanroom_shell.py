#!/usr/bin/env python3
"""Contracts for the single Manager Multi-Role Deck and in-game sibling Profile tabs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MANAGER = (ROOT / "branding" / "AccountManagerFragment.java").read_text(encoding="utf-8")
TABS = (ROOT / "branding" / "SessionTabsOverlay.java").read_text(encoding="utf-8")
PROFILE_PATCHER = (ROOT / "tools" / "apply_roledeck_profile_ui.py").read_text(encoding="utf-8")
CLEANROOM_PATCHER = (ROOT / "tools" / "apply_roledeck_cleanroom_shell.py").read_text(encoding="utf-8")
RUNTIME_PATCHER = (ROOT / "tools" / "apply_roledeck_prerelease.py").read_text(encoding="utf-8")


class RoleDeckNavigationContractTest(unittest.TestCase):
    def test_manager_is_the_only_multi_role_deck(self):
        self.assertIn('brand.addView(text("MULTI-ROLE CONTROL", 10, TEAL, true));', MANAGER)
        self.assertIn('text("MULTI-ROLE DECK", 13, WHITE, true)', MANAGER)
        self.assertIn("private void renderProfiles()", MANAGER)
        self.assertIn("private View buildProfileCard(SessionAccountStore.Profile profile)", MANAGER)
        self.assertIn("SessionAccountStore.list(requireContext())", MANAGER)
        self.assertIn("accountPanel.addView(buildProfileCard(profile))", MANAGER)
        self.assertNotIn("profileTabs", MANAGER)
        self.assertNotIn("tabScroll.addView(", MANAGER)
        self.assertIn('action("Game"', MANAGER)
        self.assertIn('action("Setup"', MANAGER)
        self.assertIn('action(running ? "Return" : "Launch"', MANAGER)
        self.assertIn('action("Stop & free RAM"', MANAGER)
        self.assertIn('action("Rename"', MANAGER)
        self.assertIn('action("Remove profile"', MANAGER)

    def test_profile_card_customization_stays_inside_manager_card(self):
        self.assertIn("SessionAccountStore.setProfileColor", MANAGER + PROFILE_PATCHER)
        self.assertIn("SessionAccountStore.moveBy", PROFILE_PATCHER)
        self.assertIn('action("Color"', PROFILE_PATCHER)
        self.assertIn('action("Move earlier"', PROFILE_PATCHER)
        self.assertIn('action("Move later"', PROFILE_PATCHER)
        self.assertIn("secondaryScroll.addView(secondary)", PROFILE_PATCHER)
        self.assertNotIn("profileTabs.addView(tab)", PROFILE_PATCHER)
        self.assertNotIn("DragEvent", PROFILE_PATCHER)
        self.assertIn('\"profileTabs\" in hub_source', PROFILE_PATCHER)

    def test_manager_profile_collection_has_no_fixed_limit_or_nested_tab_strip(self):
        self.assertIn("SessionAccountStore.list(requireContext())", MANAGER)
        self.assertIn("for (SessionAccountStore.Profile profile : profiles)", MANAGER)
        self.assertIn("profileCount.setText(profiles.size() + \" SAVED\")", MANAGER)
        self.assertIn("Manager must not contain a nested Profile tab strip", PROFILE_PATCHER)
        self.assertIn("complete saved Profile list", PROFILE_PATCHER)

    def test_only_live_game_window_has_sibling_manager_and_profile_tabs(self):
        self.assertIn('managerTab = chip("Manager"', TABS)
        self.assertIn("SessionLaunchManager.requestSessionHub(context, RoleSessionContext.getProfileId())", TABS)
        self.assertIn("SessionLaunchManager.openProfile(context, profileId)", TABS)
        self.assertIn("for (SessionAccountStore.Profile profile : profiles)", TABS)
        self.assertIn('addTab = chip("+ Add"', TABS)
        self.assertIn("SessionLaunchManager.requestNewProfile(context)", TABS)
        self.assertIn("RoleSessionContext.getProfileId()", TABS)
        self.assertNotIn("MULTI-ROLE DECK", TABS)
        self.assertNotIn("addManagerProfileCard", TABS)

    def test_game_vault_assigns_a_game_to_selected_profile(self):
        self.assertIn("SessionAccountStore.assignGame", CLEANROOM_PATCHER)
        self.assertIn("SessionLaunchManager.openProfile", CLEANROOM_PATCHER)
        self.assertIn("Native Game Vault profile assignment is missing", CLEANROOM_PATCHER)

    def test_old_clean_room_shell_is_removed_not_reinstalled(self):
        self.assertIn("RoleDeckCleanRoomShell.attach(this)", CLEANROOM_PATCHER)
        self.assertIn("RoleDeckCleanRoomShell.trySelectGame(", CLEANROOM_PATCHER)
        self.assertIn("cleanroom.unlink()", CLEANROOM_PATCHER)
        self.assertIn("MainActivity still installs the duplicate Manager/Profile shell", CLEANROOM_PATCHER)
        self.assertNotIn("RoleDeckCleanRoomShell.attach(this)", RUNTIME_PATCHER)
        self.assertNotIn("INJECTION =", CLEANROOM_PATCHER)

    def test_profile_worker_runtime_fixtures_are_retained(self):
        self.assertIn("SessionWorkerClassLoaderArtTest.java", CLEANROOM_PATCHER)
        self.assertIn("SessionWorkerAdmissionPolicyTest.java", CLEANROOM_PATCHER)
        self.assertIn("RoleDeckMidletWorkerFactory.java", CLEANROOM_PATCHER)
        self.assertIn("SessionTabsOverlay.java", CLEANROOM_PATCHER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
