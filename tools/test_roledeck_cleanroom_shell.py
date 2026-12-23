#!/usr/bin/env python3
"""Static contract checks for the RoleDeck clean-room Phase 1 UI shell."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
JAVA = (ROOT / "branding" / "RoleDeckCleanRoomShell.java").read_text(encoding="utf-8")
PATCHER = (ROOT / "tools" / "apply_roledeck_cleanroom_shell.py").read_text(encoding="utf-8")
RUNTIME_PATCHER = (ROOT / "tools" / "apply_roledeck_prerelease.py").read_text(encoding="utf-8")


class CleanRoomShellContractTest(unittest.TestCase):
    def test_shell_has_persistent_tab_records(self):
        self.assertIn('PREFS = "roledeck_cleanroom_tabs_v1"', JAVA)
        self.assertIn("JSONArray readTabs()", JAVA)
        self.assertIn('item.put("state", "NEW")', JAVA)
        self.assertIn('item.put("gameId", appId)', JAVA)
        self.assertIn('item.put("gameTitle", title.trim())', JAVA)
        self.assertIn('item.put("gamePath", path)', JAVA)
        self.assertIn("private static Activity findActivity(Context context)", JAVA)
        self.assertIn("((ContextWrapper) current).getBaseContext()", JAVA)

    def test_profiles_are_managed_outside_the_game_host(self):
        self.assertIn("private void showManager()", JAVA)
        self.assertIn("private void addManagerProfileCard(JSONObject profile, int index)", JAVA)
        self.assertIn("private void startProfile(JSONObject profile)", JAVA)
        self.assertIn("private void stopProfile(String profileId)", JAVA)
        install = JAVA[JAVA.index("private void install()"):JAVA.index("private LinearLayout buildHeader()")]
        self.assertNotIn("buildTabRail()", install)
        self.assertNotIn("tabScroll", install)
        self.assertIn("Profile tabs live only in RoleDeckHostActivity", JAVA)
        self.assertIn("private boolean assignSelectedGame", JAVA)
        self.assertIn("showManager();", JAVA[JAVA.index("private boolean assignSelectedGame"):JAVA.index("private void showLibrary()")])


    def test_manager_is_the_multi_role_deck_not_a_profile_tab(self):
        self.assertIn("ROLEDECK MULTI-ROLE CONTROL", JAVA)
        self.assertIn('"MULTI-ROLE DECK"', JAVA)
        self.assertIn("private void addManagerProfileCard(JSONObject profile, int index)", JAVA)
        self.assertIn("private void startProfile(JSONObject profile)", JAVA)
        self.assertIn("private void stopProfile(String profileId)", JAVA)
        self.assertIn("RoleDeckHostActivity.liveWorkerCount()", JAVA)
        self.assertIn("START", JAVA)
        self.assertIn("FOCUS", JAVA)
        self.assertIn("ASSIGN", JAVA)
        self.assertIn("STOP", JAVA)
        self.assertIn("+ ADD PROFILE", JAVA)
        self.assertNotIn("Manage every Profile", JAVA)
        self.assertNotIn("The Profile tabs above this Manager", JAVA)


    def test_library_and_settings_remain_reachable(self):
        self.assertIn('findViewById(R.id.container)', JAVA)
        self.assertIn("private void showLibrary()", JAVA)
        self.assertIn("ru.playsoftware.j2meloader.settings.SettingsActivity", JAVA)


    def test_worker_cache_paths_are_scoped_and_legacy_role_cache_is_retained(self):
        self.assertIn("SessionRuntimeScope.current()", RUNTIME_PATCHER)
        self.assertIn("RoleSessionContext.isRoleScoped()", RUNTIME_PATCHER)
        self.assertIn("roledeck-sessions/", RUNTIME_PATCHER)
        self.assertIn("roledeck-workers/", RUNTIME_PATCHER)

    def test_only_explicit_navigation_opens_settings(self):
        self.assertIn("settingsNav.setOnClickListener(v -> openSettings())", JAVA)
        self.assertNotIn("startActivity(new Intent", JAVA)
        self.assertIn("RoleDeckCleanRoomShell.attach(this);", PATCHER)
        self.assertIn("SessionWorkerClassLoaderArtTest.java", PATCHER)
        self.assertIn("SessionWorkerAdmissionPolicyTest.java", PATCHER)
        self.assertIn("RoleDeckMidletWorkerFactory.java", PATCHER)
        self.assertIn("WORKER_FACTORY_SOURCE", PATCHER)
        self.assertIn("ADAPTER_REL", PATCHER)
        self.assertIn("RoleDeckCleanRoomShell.trySelectGame(", PATCHER)
        self.assertIn("Config.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);", PATCHER)
        self.assertIn("if (!ru.playsoftware.j2meloader.RoleDeckCleanRoomShell.trySelectGame(", PATCHER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
