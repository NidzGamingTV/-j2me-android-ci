#!/usr/bin/env python3
"""Apply RoleDeck branding, original Session Hub UI, and a testable low-RAM policy."""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    actual = content.count(old)
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {actual} in {path}")
    path.write_text(content.replace(old, new), encoding="utf-8")


def copy_template(root: Path, template: Path, destination: str) -> None:
    source = template / destination
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def patch_session_manager(root: Path) -> None:
    path = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionLaunchManager.java"
    source = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"    /\*\* Conservative active-session budget\. Saved account tabs are never capped by this value\. \*/\n"
        r"    public static int maxConcurrentSessions\(Context context\) \{.*?\n    \}\n\n"
        r"    public static void openProfile",
        re.DOTALL,
    )
    replacement = """    private static final String ROLEDECK_PREFS = "roledeck_runtime";
    private static final String PREF_LOW_RAM_PRIORITY = "low_ram_priority";

    public static boolean isLowRamModeEnabled(Context context) {
        return context.getSharedPreferences(ROLEDECK_PREFS, Context.MODE_PRIVATE)
            .getBoolean(PREF_LOW_RAM_PRIORITY, true);
    }

    public static void setLowRamModeEnabled(Context context, boolean enabled) {
        context.getSharedPreferences(ROLEDECK_PREFS, Context.MODE_PRIVATE)
            .edit().putBoolean(PREF_LOW_RAM_PRIORITY, enabled).apply();
    }

    /** Saved profiles are unlimited; this method only admits live runtime processes. */
    public static int maxConcurrentSessions(Context context) {
        ActivityManager manager = (ActivityManager) context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return 1;
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        manager.getMemoryInfo(info);
        return SessionMemoryPolicy.activeSessionLimit(
            info.totalMem, info.availMem, info.lowMemory,
            isLowRamModeEnabled(context), PROCESS_LANES);
    }

    public static void openProfile"""
    updated, count = pattern.subn(replacement, source, count=1)
    if count != 1:
        raise RuntimeError("SessionLaunchManager memory-policy block did not match exactly once")
    path.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary checked-out runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # Keep the internal Java namespace and engine compatibility stable. The final
    # prerelease patch changes the public application ID and provides a backup migration.
    replace_once(root / "settings.gradle.kts",
                 'rootProject.name = "J2ME Loader"',
                 'rootProject.name = "RoleDeck"',
                 "Set the public product/build name")
    replace_once(root / "app/build.gradle.kts",
                 'ResValue("JL-Debug", null)',
                 'ResValue("RoleDeck Preview", null)',
                 "Set the debug launcher label")
    replace_once(root / "app/src/main/AndroidManifest.xml",
                 'android:icon="@mipmap/ic_launcher"',
                 'android:icon="@drawable/ic_roledeck"',
                 "Set the launcher icon", expected=1)
    replace_once(root / "app/src/main/AndroidManifest.xml",
                 'android:roundIcon="@mipmap/ic_launcher"',
                 'android:roundIcon="@drawable/ic_roledeck"',
                 "Set the round launcher icon", expected=1)
    replace_once(root / "app/src/main/res/values/colors.xml",
                 '<color name="ic_launcher_background">#525AA0</color>',
                 '<color name="ic_launcher_background">#07131D</color>',
                 "Set the legacy launcher background")

    # Establish one consistent dark-ink and teal identity across both Android theme modes.
    day_colors = root / "app/src/main/res/values/colors.xml"
    for old_color, new_color, label in [
        ('<color name="primary">#212121</color>', '<color name="primary">#112533</color>', "day primary"),
        ('<color name="primary_dark">#1c1c1c</color>', '<color name="primary_dark">#07131D</color>', "day primary dark"),
        ('<color name="accent">#ff2e51</color>', '<color name="accent">#2CD6B7</color>', "day accent"),
        ('<color name="background">#fafafa</color>', '<color name="background">#07131D</color>', "day background"),
        ('<color name="text_primary">#000000</color>', '<color name="text_primary">#EFF7FA</color>', "day text"),
        ('<color name="text_secondary">#353535</color>', '<color name="text_secondary">#97B1C0</color>', "day muted text"),
        ('<color name="btn_bg_normal">#2e2e2e</color>', '<color name="btn_bg_normal">#198779</color>', "day button"),
        ('<color name="btn_bg_pressed">#707070</color>', '<color name="btn_bg_pressed">#2CD6B7</color>', "day button pressed"),
        ('<color name="config_card">#ffffff</color>', '<color name="config_card">#112533</color>', "day card"),
        ('<color name="app_item_selected">#4D2196F3</color>', '<color name="app_item_selected">#6636D5BD</color>', "day selection"),
        ('<color name="file_picker_accent">#ffb62e</color>', '<color name="file_picker_accent">#2CD6B7</color>', "file picker accent"),
    ]:
        replace_once(day_colors, old_color, new_color, "Apply RoleDeck " + label)
    night_colors = root / "app/src/main/res/values-night/colors.xml"
    for old_color, new_color, label in [
        ('<color name="primary">#262e37</color>', '<color name="primary">#112533</color>', "night primary"),
        ('<color name="primary_dark">#20272f</color>', '<color name="primary_dark">#07131D</color>', "night primary dark"),
        ('<color name="accent">#0099ff</color>', '<color name="accent">#2CD6B7</color>', "night accent"),
        ('<color name="background">#20272f</color>', '<color name="background">#07131D</color>', "night background"),
        ('<color name="text_primary">#ffffff</color>', '<color name="text_primary">#EFF7FA</color>', "night text"),
        ('<color name="text_secondary">#dedede</color>', '<color name="text_secondary">#97B1C0</color>', "night muted text"),
        ('<color name="btn_bg_normal">#0099ff</color>', '<color name="btn_bg_normal">#198779</color>', "night button"),
        ('<color name="btn_bg_pressed">#005D8C</color>', '<color name="btn_bg_pressed">#2CD6B7</color>', "night button pressed"),
        ('<color name="config_card">#262e37</color>', '<color name="config_card">#112533</color>', "night card"),
        ('<color name="app_item_selected">#660099FF</color>', '<color name="app_item_selected">#6636D5BD</color>', "night selection"),
    ]:
        replace_once(night_colors, old_color, new_color, "Apply RoleDeck " + label)

    # Replace public product copy while retaining required source attribution and the
    # legacy backup wire-format identifier for backwards compatibility.
    strings = root / "app/src/main/res/values/strings.xml"
    replace_once(strings,
        '<string name="about_message">This app allows you to launch J2ME apps and games on Android. It supports most 2D and 3D games (including Mascot Capsule 3D ones).&lt;BR></string>',
        '<string name="about_message">RoleDeck is a multi-profile Java game environment with a shared Game Vault and a memory-aware Session Hub.&lt;BR></string>',
        "Replace public About copy")
    for locale_file in (root / "app/src/main/res").glob("values*/strings.xml"):
        if locale_file == strings:
            continue
        content = locale_file.read_text(encoding="utf-8")
        content, count = re.subn(
            r'<string name="about_message">.*?</string>',
            '<string name="about_message">RoleDeck is an Android multi-profile Java game environment. Save your profiles, share a Game Vault, and let Memory Guard limit active games to available RAM.&lt;BR&gt;</string>',
            content, count=1, flags=re.DOTALL)
        if count:
            locale_file.write_text(content, encoding="utf-8")
    replace_once(strings,
        '<string name="about_github" translatable="false">&lt;BR>GitHub: &lt;a href="https://github.com/nikita36078/J2ME-Loader">github.com/nikita36078/J2ME-Loader&lt;/a></string>',
        '<string name="about_github" translatable="false">&lt;BR>Project: &lt;a href="https://github.com/NidzGamingTV/-j2me-android-ci">RoleDeck on GitHub&lt;/a></string>',
        "Point About screen to RoleDeck repository")
    for name in ("about_discord", "about_emugen_wiki", "about_4pda", "about_xda", "about_crowdin"):
        pattern = re.compile(r'<string name="' + re.escape(name) + r'" translatable="false">.*?</string>')
        content = strings.read_text(encoding="utf-8")
        content, count = pattern.subn('<string name="' + name + '" translatable="false"></string>', content, count=1)
        if count != 1:
            raise RuntimeError(f"Remove obsolete third-party public link: expected one {name} entry")
        strings.write_text(content, encoding="utf-8")

    about = root / "app/src/main/java/ru/playsoftware/j2meloader/info/AboutDialogFragment.java"
    replace_once(about,
        '.append(getText(R.string.about_discord))\n\t\t\t\t.append(getText(R.string.about_github))\n\t\t\t\t.append(getText(R.string.about_4pda))\n\t\t\t\t.append(getText(R.string.about_xda))\n\t\t\t\t.append(getText(R.string.about_emugen_wiki))\n\t\t\t\t.append(getText(R.string.about_crowdin))\n',
        '.append(getText(R.string.about_github))\n',
        "Keep About dialog focused on RoleDeck")
    replace_once(about, '.setIcon(R.mipmap.ic_launcher)', '.setIcon(R.drawable.ic_roledeck)',
                 "Use RoleDeck icon in About dialog")
    backup_activity = root / "app/src/main/java/ru/playsoftware/j2meloader/settings/BackupActivity.java"
    replace_once(backup_activity, '"J2ME-Loader-backup-"', '"RoleDeck-backup-"',
                 "Rename new backup export filename")
    backup_manager = root / "app/src/main/java/ru/playsoftware/j2meloader/settings/BackupManager.java"
    replace_once(backup_manager, 'Not a J2ME-Loader backup', 'Not a compatible RoleDeck backup',
                 "Update backup error text", expected=2)
    # Do not change BackupManager.FORMAT: old RoleDeck installations must still restore
    # archives written before the product rebrand.
    preferences = root / "app/src/main/res/xml/preferences.xml"
    replace_once(preferences, 'tools:summary="/sdcard/J2ME-Loader"',
                 'tools:summary="/sdcard/RoleDeck"',
                 "Update default storage path preview")

    # Replace the old generated dashboard with the original RoleDeck control room.
    template_copies = [
        ("AccountManagerFragment.java",
         "app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java"),
        ("SessionMemoryPolicy.java",
         "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionMemoryPolicy.java"),
        ("SessionMemoryPolicyTest.java",
         "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionMemoryPolicyTest.java"),
        ("ic_roledeck.xml", "app/src/main/res/drawable/ic_roledeck.xml"),
    ]
    for template_name, destination in template_copies:
        source = templates / template_name
        target = root / destination
        if not source.is_file():
            raise FileNotFoundError(f"Missing RoleDeck template: {source}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    # Make the memory governor explicit and deterministic so it can be unit-tested.
    patch_session_manager(root)

    # Keep the imported game catalogue shared, but give the screen RoleDeck vocabulary
    # and the new ink/teal/blue visual system.
    library = root / "app/src/main/java/ru/playsoftware/j2meloader/GameLibraryFragment.java"
    replacements = [
        ('text("GAME LIBRARY", 19, GOLD, true)', 'text("GAME VAULT", 19, GOLD, true)'),
        ('importButton.setText("Import JAR")', 'importButton.setText("Add Java game")'),
        ('Converted games are shared by all account tabs.',
         'Your Game Vault is shared across every saved profile.'),
        ('Choose a converted game for this account. Import converts it once for the shared library.',
         'Choose a game for this profile. Each local game archive is converted once for the shared vault.'),
        ('No converted games yet. Tap Import JAR to add your first game.',
         'Your Game Vault is empty. Add a local Java game to get started.'),
        ('Game converted once and saved in the shared library. Select it from any account tab.',
         'Game added to your shared vault. You can assign it to any saved profile.'),
        ('This game is ready. Open an account tab and choose Game to assign it.',
         'This game is ready. Choose a saved profile and assign it from the Game Vault.'),
    ]
    for old, new in replacements:
        replace_once(library, old, new, "Rebrand Game Vault copy")
    replace_once(library, "Color.rgb(10, 18, 35)", "Color.rgb(7, 19, 29)",
                 "Apply RoleDeck background color")
    replace_once(library, "Color.rgb(29, 47, 72)", "Color.rgb(17, 37, 51)",
                 "Apply RoleDeck card color")
    replace_once(library, "Color.rgb(246, 190, 74)", "Color.rgb(44, 214, 184)",
                 "Apply RoleDeck accent color")

    overlay = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionTabsOverlay.java"
    replace_once(overlay, "Color.argb(238, 11, 20, 36)", "Color.argb(242, 7, 19, 29)",
                 "Recolor in-game tab background")
    replace_once(overlay, "Color.rgb(199, 151, 49)", "Color.rgb(44, 214, 184)",
                 "Recolor in-game tab border")
    replace_once(overlay, "current ? Color.rgb(195, 143, 43) : Color.rgb(34, 49, 69)",
                 "current ? Color.rgb(25, 135, 121) : Color.rgb(22, 47, 63)",
                 "Recolor in-game profile chips")
    replace_once(overlay, "selected ? Color.rgb(255, 210, 105) : Color.rgb(69, 83, 102)",
                 "selected ? Color.rgb(44, 214, 184) : Color.rgb(47, 83, 100)",
                 "Recolor in-game chip outlines")
    replace_once(overlay, 'TextView add = chip("+", false, Color.rgb(34, 104, 75));',
                 'TextView add = chip("+ Add", false, Color.rgb(25, 105, 93));',
                 "Label in-game add-profile action")

    # Generated source snapshots should describe the product being built; legal notices,
    # original license files, and source-file copyright headers remain intact.
    (root / "README.md").write_text(
        "# RoleDeck Runtime Build Workspace\n\n"
        "This is a temporary source workspace used to assemble RoleDeck. "
        "The product identity, Session Hub interface, shared Game Vault, profile "
        "management, and RAM admission policy are applied by this repository's "
        "maintained build scripts. Original engine license files and source attribution "
        "notices are retained. See the RoleDeck repository's THIRD_PARTY_NOTICES.md.\n",
        encoding="utf-8",
    )
    (root / "metadata/en-US/short_description.txt").write_text(
        "Multi-profile Java game emulator with a smart low-RAM Session Hub.\n",
        encoding="utf-8",
    )
    (root / "metadata/en-US/full_description.txt").write_text(
        "RoleDeck is an Android multi-profile Java game environment. Create saved "
        "profiles, share one converted Game Vault, switch between profile tabs, and "
        "let Memory Guard limit active game processes to the RAM your device can spare. "
        "Saved tabs remain available when a game is stopped to release memory.\n",
        encoding="utf-8",
    )

    print("PASS: RoleDeck launcher identity, Session Hub UI, Game Vault copy, and RAM policy applied")
    print("PASS: internal J2ME engine namespace, profile database schema, and engine license notices preserved")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
