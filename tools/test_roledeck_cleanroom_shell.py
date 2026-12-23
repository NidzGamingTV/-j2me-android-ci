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

    def test_tab_switch_is_ui_only(self):
        self.assertIn("private void showSession(String id, String label)", JAVA)
        self.assertIn("NOT STARTED", JAVA)
        self.assertIn('"GAME ASSIGNED  /  NOT STARTED"', JAVA)
        self.assertIn("START PROFILE GAME", JAVA)
        self.assertIn("FOCUS PROFILE", JAVA)
        self.assertIn("startProfile(session)", JAVA)
        self.assertIn("import ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity;", JAVA)
        self.assertIn("RoleDeckHostActivity.createSessionIntent(", JAVA)
        self.assertIn("RoleDeckHostActivity.createStopSessionIntent(", JAVA)
        self.assertIn("RoleDeckHostActivity.isProfileLive(id)", JAVA)
        self.assertIn('saveSessionOption(id, "maxFps", fps[which])', JAVA)
        self.assertIn('saveSessionOption(id, "networkMode", mode)', JAVA)
        self.assertIn("BACKGROUND PLAY:", JAVA)
        self.assertIn("SessionWorkerRecoveryStore.reconcile(activity, id)", JAVA)
        self.assertIn("PROFILE INTERRUPTED", JAVA)
        self.assertIn("RESUME PROFILE GAME", JAVA)
        self.assertIn("This tab is a Profile.", JAVA)
        self.assertNotIn("Enable Live Session Preview", JAVA)
        self.assertNotIn("MicroActivity", JAVA)
        self.assertNotIn("pauseApp", JAVA)
        self.assertNotIn("destroyApp", JAVA)

    def test_manager_owns_multi_role_controls_and_profiles_are_tabs(self):
        self.assertIn("ROLEDECK MULTI-ROLE CONTROL", JAVA)
        self.assertIn("Manage every Profile", JAVA)
        self.assertIn("private void addManagerProfileCard(JSONObject profile, int index)", JAVA)
        self.assertIn("RoleDeckHostActivity.liveWorkerCount()", JAVA)
        self.assertIn("private void startProfile(JSONObject profile)", JAVA)
        self.assertIn("private void stopProfile(String profileId)", JAVA)
        self.assertIn('String name = "Profile " + (tabs.length() + 1);', JAVA)
        self.assertIn("private static String profileName(String storedName, int index)", JAVA)
        self.assertIn("+ ADD PROFILE", JAVA)
        self.assertIn("The Profile tabs above this Manager", JAVA)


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
