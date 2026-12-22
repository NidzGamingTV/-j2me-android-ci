#!/usr/bin/env python3
"""Static contract checks for the RoleDeck clean-room Phase 1 UI shell."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
JAVA = (ROOT / "branding" / "RoleDeckCleanRoomShell.java").read_text(encoding="utf-8")
PATCHER = (ROOT / "tools" / "apply_roledeck_cleanroom_shell.py").read_text(encoding="utf-8")


class CleanRoomShellContractTest(unittest.TestCase):
    def test_shell_has_persistent_tab_records(self):
        self.assertIn('PREFS = "roledeck_cleanroom_tabs_v1"', JAVA)
        self.assertIn("JSONArray readTabs()", JAVA)
        self.assertIn('item.put("state", "NEW")', JAVA)

    def test_tab_switch_is_ui_only(self):
        self.assertIn("private void showSession(String id, String label)", JAVA)
        self.assertIn('"NOT STARTED"', JAVA)
        self.assertIn("does not launch, pause, or stop a MIDlet", JAVA)
        self.assertNotIn("MicroActivity", JAVA)
        self.assertNotIn("pauseApp", JAVA)
        self.assertNotIn("destroyApp", JAVA)

    def test_library_and_settings_remain_reachable(self):
        self.assertIn('findViewById(R.id.container)', JAVA)
        self.assertIn("private void showLibrary()", JAVA)
        self.assertIn("ru.playsoftware.j2meloader.settings.SettingsActivity", JAVA)

    def test_only_explicit_navigation_opens_settings(self):
        self.assertIn("settingsNav.setOnClickListener(v -> openSettings())", JAVA)
        self.assertNotIn("startActivity(new Intent", JAVA)
        self.assertIn("RoleDeckCleanRoomShell.attach(this);", PATCHER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
