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
        self.assertIn('actionButton("START GAME SESSION")', JAVA)
        self.assertIn("import ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity;", JAVA)
        self.assertIn(
            "RoleDeckHostActivity.createSessionIntent(\n"
            "                        activity, id, gameTitle, gamePath,\n"
            "                        networkMode, proxyHost, proxyPort, maxFps, backgroundAllowed)",
            JAVA,
        )
        self.assertIn('saveSessionOption(id, "maxFps", fps[which])', JAVA)
        self.assertIn('saveSessionOption(id, "networkMode", mode)', JAVA)
        self.assertIn("BACKGROUND PLAY:", JAVA)
        self.assertIn("SessionWorkerRecoveryStore.reconcile(activity, id)", JAVA)
        self.assertIn("SESSION INTERRUPTED  /  TAP START TO RESUME", JAVA)
        self.assertIn("RESUME GAME SESSION", JAVA)
        self.assertIn("Game assignment is saved per Session. Enable Live Session Preview in the debug host only when ready to test; no Session starts automatically.", JAVA)
        self.assertNotIn("MicroActivity", JAVA)
        self.assertNotIn("pauseApp", JAVA)
        self.assertNotIn("destroyApp", JAVA)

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
