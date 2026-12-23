#!/usr/bin/env python3
"""Contracts for the single Manager deck and NRO-style in-game profile rail."""
from pathlib import Path
import re
import unittest

from apply_roledeck_cleanroom_shell import (
    ensure_profile_launch_defaults,
    normalize_manager_deck_source,
    remove_legacy_adapter_hook,
)

ROOT = Path(__file__).resolve().parents[1]
MANAGER = (ROOT / "branding" / "AccountManagerFragment.java").read_text(encoding="utf-8")
TABS = (ROOT / "branding" / "SessionTabsOverlay.java").read_text(encoding="utf-8")
PROFILE_PATCHER = (ROOT / "tools" / "apply_roledeck_profile_ui.py").read_text(encoding="utf-8")
CLEANROOM_PATCHER = (ROOT / "tools" / "apply_roledeck_cleanroom_shell.py").read_text(encoding="utf-8")
RUNTIME_PATCHER = (ROOT / "tools" / "apply_roledeck_prerelease.py").read_text(encoding="utf-8")
RECOVERY_PATCHER = (ROOT / "tools" / "apply_roledeck_session_recovery.py").read_text(encoding="utf-8")
HOST = (ROOT / "branding" / "RoleDeckHostActivity.java").read_text(encoding="utf-8")
TWO_WORKER = (ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java").read_text(encoding="utf-8")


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
        self.assertIn("MULTI-ROLE DECK", PROFILE_PATCHER)
        self.assertNotIn("profileTabs.addView", PROFILE_PATCHER)



    def test_manager_profile_collection_has_no_fixed_limit_or_nested_tab_strip(self):
        self.assertIn("SessionAccountStore.list(requireContext())", MANAGER)
        self.assertIn("for (SessionAccountStore.Profile profile : profiles)", MANAGER)
        self.assertIn("profileCount.setText(profiles.size() + \" SAVED\")", MANAGER)
        self.assertIn("MULTI-ROLE DECK", PROFILE_PATCHER)
        self.assertIn("The Manager does not render every saved Profile as a peer card", CLEANROOM_PATCHER)

    def test_live_game_window_has_manager_and_nro_style_profile_rail(self):
        self.assertIn('managerButton.setText("MANAGER");', TABS)
        self.assertIn("managerButton.setContentDescription(", TABS)
        self.assertRegex(TABS, r"SessionLaunchManager\.requestSessionHub\s*\(\s*context\s*,\s*RoleSessionContext\.getProfileId\(\)\s*\)")
        self.assertIn("private HorizontalScrollView strip;", TABS)
        self.assertIn("private LinearLayout tabs;", TABS)
        self.assertIn("SessionAccountStore.list(context)", TABS)
        self.assertIn("SessionAccountProvider.contentUri(context)", TABS)
        self.assertIn("SessionLaunchManager.openProfile(context, profile.id)", TABS)
        self.assertIn("public void refresh()", TABS)
        self.assertIn("private void rebuildTabs(", TABS)
        self.assertIn("private void updateTabStates(", TABS)
        self.assertIn("Color.rgb(12, 145, 89)", TABS)
        self.assertIn("Color.rgb(23, 37, 59)", TABS)
        self.assertIn("keepSelectedTabVisible(tab)", TABS)
        self.assertNotIn("SessionLaunchManager.requestNewProfile(", TABS)
        self.assertNotIn('chip("+ Add"', TABS)
        self.assertNotIn("profileTabs", TABS)
        refresh_start = TABS.index("public void refresh()")
        refresh_end = TABS.index("private void rebuildTabs(", refresh_start)
        refresh_method = TABS[refresh_start:refresh_end]
        self.assertNotIn("tabs.removeAllViews()", refresh_method)
        self.assertIn("ids.equals(displayedProfileIds)", refresh_method)
        self.assertIn("updateTabStates(profiles)", refresh_method)
        self.assertIn("live game keeps an NRO-style name rail", CLEANROOM_PATCHER)

    def test_game_vault_assigns_a_game_to_selected_profile(self):
        self.assertIn("SessionAccountStore.assignGame", CLEANROOM_PATCHER)
        self.assertIn("SessionLaunchManager.openProfile", CLEANROOM_PATCHER)
        self.assertIn("Native Game Vault profile assignment is missing", CLEANROOM_PATCHER)


    def test_manager_profile_actions_use_the_shared_worker_host(self):
        for token in (
            "RoleDeckHostActivity.syncSavedProfiles(requireContext())",
            "RoleDeckHostActivity",
            ".isProfileRunning(requireContext(), profile)",
            "RoleDeckHostActivity.openProfile(",
            "RoleDeckHostActivity.stopProfile(",
            "RoleDeckHostActivity.stopAllProfiles(",
            "RoleDeckHostActivity.runningCount(requireContext())",
        ):
            self.assertIn(token, MANAGER)
        self.assertIn("SessionLaunchManager.openProfile(context, profile.id)", HOST)
        self.assertIn("SessionLaunchManager.stopProfile(context, profileId)", HOST)
        self.assertIn("createSessionIntent(", HOST)
        self.assertIn("profile.gameName, profile.gamePath", HOST)
        self.assertIn("syncSavedProfiles(context)", HOST)
        self.assertIn("SessionAccountStore.list(context)", HOST)
        self.assertIn("Profile settings are incomplete", HOST)
        self.assertIn("RoleDeckHostActivity.openProfile(requireContext(), profile.id)", CLEANROOM_PATCHER)


    def test_session_recovery_preserves_worker_and_legacy_profile_states(self):
        for token in (
            "RoleDeckHostActivity",
            ".isProfileRunning(requireContext(), profile)",
            "RoleDeckHostActivity.isProfileLive(profile.id)",
            'status = "RUNNING  •  WORKER";',
            'status = "RUNNING  •  LEGACY LANE " + profile.lane;',
            "SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState)",
            "SessionAccountStore.STATE_STARTING.equals(profile.sessionState)",
            "INTERRUPTED  •  LAST SAVE PRESERVED",
            "STARTING SESSION…",
            'launchCaption = SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState) ? "Resume" : "Launch"',
        ):
            self.assertIn(token, RECOVERY_PATCHER)
        self.assertIn("Display Interrupted and Starting profile states", RECOVERY_PATCHER)


    def test_two_real_midlets_are_exercised_on_android_art(self):
        for token in (
            "twoRealMidletsShareOneHostProcessAndStopIndependently",
            "controller.createAndRegisterWorker(loaderA, specA)",
            "controller.createAndRegisterWorker(loaderB, specB)",
            "workers must use different ClassLoader instances",
            "worker internal file-system roots must differ",
            "worker property overlays must be classloader-local",
            "inactive Session B must not render over Session A",
            "for (int i = 0; i < 100; i++)",
            'controller.stop("session-a")',
            "second MIDlet should remain active after stopping the first",
        ):
            self.assertIn(token, TWO_WORKER)


    def test_generated_base_manager_is_normalized_to_peer_profile_cards(self):
        base = '''\
private LinearLayout profileTabs;
private LinearLayout accountPanel;
private void buildPage() {
        // Quick profile tabs and selected profile details
        LinearLayout profilesHeader = row();
        profilesHeader.addView(text("YOUR PROFILES · NO TAB LIMIT", 11, WHITE, true),
            new LinearLayout.LayoutParams(0, dp(28), 1f));
        profileCount = text("0 SAVED", 10, MUTED, true);
        profilesHeader.addView(profileCount);
        page.addView(profilesHeader);

        HorizontalScrollView tabScroll = new HorizontalScrollView(requireContext());
        tabScroll.setHorizontalScrollBarEnabled(false);
        profileTabs = row();
        profileTabs.setPadding(0, dp(3), 0, dp(8));
        tabScroll.addView(profileTabs);
        page.addView(tabScroll);

        accountPanel = column();
        page.addView(accountPanel);
}
private void onDestroyView() {
        profileTabs = null;
        accountPanel = null;
}
private void renderProfiles() {
        if (profileTabs == null || accountPanel == null || getContext() == null) return;
        List<SessionAccountStore.Profile> profiles = SessionAccountStore.list(requireContext());
        profileTabs.removeAllViews();
        accountPanel.removeAllViews();
        for (SessionAccountStore.Profile profile : profiles) {
            TextView tab = text(profile.name, 12, WHITE, true);
            profileTabs.addView(tab);
        }
        if (profiles.isEmpty()) {
            accountPanel.addView(emptyState());
        } else {
            SessionAccountStore.Profile selected =
                SessionAccountStore.get(requireContext(), selectedProfileId);
            if (selected != null) accountPanel.addView(buildProfileCard(selected));
        }
}
private View buildProfileCard(SessionAccountStore.Profile profile) { return card(); }
'''
        normalized = normalize_manager_deck_source(base)
        self.assertNotIn("profileTabs", normalized)
        self.assertNotIn("tabScroll", normalized)
        self.assertIn('text("MULTI-ROLE DECK", 13, WHITE, true)', normalized)
        self.assertIn("if (accountPanel == null || getContext() == null) return;", normalized)
        self.assertIn("for (SessionAccountStore.Profile profile : profiles) {", normalized)
        self.assertIn("accountPanel.addView(buildProfileCard(profile));", normalized)
        self.assertNotIn("buildProfileCard(selected)", normalized)
        self.assertEqual(normalized, normalize_manager_deck_source(normalized))

    def test_legacy_game_vault_interception_is_removed_with_real_indentation(self):
        source = (
            "\t\t\t\t\tif (!ru.playsoftware.j2meloader.RoleDeckCleanRoomShell.trySelectGame("
            "v.getContext(), item.getId(), item.getTitle(), item.getPathExt())) {\n"
            "                    Config.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);\n"
            "                }\n"
        )
        normalized = remove_legacy_adapter_hook(source)
        self.assertNotIn("RoleDeckCleanRoomShell.trySelectGame(", normalized)
        self.assertIn("Config.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);", normalized)



    def test_old_clean_room_shell_is_removed_not_reinstalled(self):
        self.assertIn("RoleDeckCleanRoomShell", CLEANROOM_PATCHER)
        self.assertIn("trySelectGame", CLEANROOM_PATCHER)
        self.assertIn("cleanroom.unlink()", CLEANROOM_PATCHER)
        self.assertIn("MainActivity still installs the duplicate Manager/Profile shell", CLEANROOM_PATCHER)
        self.assertNotIn("RoleDeckCleanRoomShell.attach(this)", RUNTIME_PATCHER)
        self.assertNotIn("INJECTION =", CLEANROOM_PATCHER)



    def test_first_profile_start_creates_private_defaults_without_overwriting(self):
        source = '''\
import java.io.File;
import android.content.Context;
import android.content.Intent;
import android.widget.Toast;
import ru.playsoftware.j2meloader.config.Config;
public final class SessionLaunchManager {
    public static void openProfile(Context context, String profileId) {
        SessionAccountStore.Profile profile = SessionAccountStore.get(context, profileId);
        if (!profile.hasGame() || !new File(profile.gamePath).exists()) {
            requestGameLibrary(context, profile.id);
            return;
        }
        Config.startAppInRole(context, profile.gameName, profile.gamePath, profile.id, 1);
    }
}
'''
        fixed = ensure_profile_launch_defaults(source)
        self.assertIn("private static boolean ensureProfileConfig(Context context,", fixed)
        self.assertIn("File configFile = new File(configDir, Config.MIDLET_CONFIG_FILE)", fixed)
        self.assertIn("if (configFile.isFile()) return true;", fixed)
        self.assertIn("FileUtils.copyFileUsingChannel(sharedConfig, configFile)", fixed)
        self.assertIn("ProfileModel defaults = new ProfileModel(configDir)", fixed)
        self.assertIn("ProfilesManager.saveConfig(defaults)", fixed)
        self.assertIn("ensureProfileConfig(context, profile)", fixed)
        self.assertIn("Existing data was not changed.", fixed)
        self.assertLess(
            fixed.index("ensureProfileConfig(context, profile)"),
            fixed.index("Config.startAppInRole(context, profile.gameName"),
        )


    def test_profile_worker_runtime_fixtures_are_retained(self):
        self.assertIn("SessionWorkerClassLoaderArtTest.java", CLEANROOM_PATCHER)
        self.assertIn("SessionWorkerAdmissionPolicyTest.java", CLEANROOM_PATCHER)
        self.assertIn("RoleDeckMidletWorkerFactory.java", CLEANROOM_PATCHER)
        self.assertIn("SessionTabsOverlay.java", CLEANROOM_PATCHER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
