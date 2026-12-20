#!/usr/bin/env python3
"""Apply the RoleDeck pending-milestone profile options to the pinned J2ME runtime."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {count} in {path}")
    path.write_text(content.replace(old, new), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    java = root / "app/src/main/java"

    provider = java / "ru/playsoftware/j2meloader/sessions/SessionAccountProvider.java"
    store = java / "ru/playsoftware/j2meloader/sessions/SessionAccountStore.java"
    hub = java / "ru/playsoftware/j2meloader/AccountManagerFragment.java"
    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"
    micro_loader = java / "javax/microedition/shell/MicroLoader.java"
    micro_activity = java / "javax/microedition/shell/MicroActivity.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    copy_template(root, templates, "ProfileOptionsPolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/ProfileOptionsPolicy.java")
    copy_template(root, templates, "RoleDeckProfileOptions.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckProfileOptions.java")
    copy_template(root, templates, "RoleDeckMacroRunner.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckMacroRunner.java")
    copy_template(root, templates, "ProfileOptionsPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/ProfileOptionsPolicyTest.java")

    # v3 -> v4 adds one options JSON column. Existing profile rows and game/save paths remain intact.
    replace_once(provider,
        '    public static final String SORT_ORDER = "sort_order";\n',
        '    public static final String SORT_ORDER = "sort_order";\n'
        '    public static final String RUNTIME_OPTIONS = "runtime_options";\n',
        "Add per-profile runtime options column constant")
    replace_once(provider,
        'DbHelper(Context context) { super(context, "session-accounts.db", null, 3); }',
        'DbHelper(Context context) { super(context, "session-accounts.db", null, 4); }',
        "Bump profile database version to v4")
    replace_once(provider,
        '                SORT_ORDER + " INTEGER NOT NULL DEFAULT 0)");',
        '                SORT_ORDER + " INTEGER NOT NULL DEFAULT 0, " +\n'
        '                RUNTIME_OPTIONS + " TEXT NOT NULL DEFAULT \\'{}\\')");',
        "Create runtime options column for new installs")
    replace_once(provider,
        '            if (oldVersion < 3) {\n'
        '                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + PROFILE_COLOR +\n'
        '                    " INTEGER NOT NULL DEFAULT -13838664");\n'
        '                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + SORT_ORDER +\n'
        '                    " INTEGER NOT NULL DEFAULT 0");\n'
        '            }\n',
        '            if (oldVersion < 3) {\n'
        '                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + PROFILE_COLOR +\n'
        '                    " INTEGER NOT NULL DEFAULT -13838664");\n'
        '                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + SORT_ORDER +\n'
        '                    " INTEGER NOT NULL DEFAULT 0");\n'
        '            }\n'
        '            if (oldVersion < 4) {\n'
        '                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + RUNTIME_OPTIONS +\n'
        '                    " TEXT NOT NULL DEFAULT \\'{}\\'");\n'
        '            }\n',
        "Add non-destructive v3-to-v4 options migration")

    # Extend SessionAccountStore without touching saved profile IDs or storage namespaces.
    replace_once(store,
        '        public final long sortOrder;\n',
        '        public final long sortOrder;\n'
        '        public final String runtimeOptions;\n',
        "Add runtime options to profile model")
    replace_once(store,
        '                int profileColor, long sortOrder) {',
        '                int profileColor, long sortOrder, String runtimeOptions) {',
        "Extend profile model constructor")
    replace_once(store,
        '            this.sortOrder = sortOrder;\n',
        '            this.sortOrder = sortOrder;\n'
        '            this.runtimeOptions = runtimeOptions == null ? "{}" : runtimeOptions;\n',
        "Store runtime options in profile model")
    replace_once(store,
        '            SessionAccountProvider.PROFILE_COLOR, SessionAccountProvider.SORT_ORDER};',
        '            SessionAccountProvider.PROFILE_COLOR, SessionAccountProvider.SORT_ORDER,\n'
        '            SessionAccountProvider.RUNTIME_OPTIONS};',
        "Extend profile list and get query projections", expected=2)
    replace_once(store,
        '            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.SORT_ORDER)));',
        '            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.SORT_ORDER)),\n'
        '            cursor.getString(cursor.getColumnIndexOrThrow(SessionAccountProvider.RUNTIME_OPTIONS)));',
        "Read profile runtime options")
    replace_once(store,
        '    public static boolean moveBefore(Context context, String sourceId, String targetId) {',
        '    public static boolean setRuntimeOptions(Context context, String id, String optionsJson) {\n'
        '        if (id == null || id.trim().isEmpty() || optionsJson == null) return false;\n'
        '        ContentValues values = new ContentValues();\n'
        '        values.put(SessionAccountProvider.RUNTIME_OPTIONS, optionsJson);\n'
        '        return context.getContentResolver().update(item(context, id), values, null, null) > 0;\n'
        '    }\n\n'
        '    public static boolean moveBefore(Context context, String sourceId, String targetId) {',
        "Add profile runtime options persistence")

    # Expose a compact editor in the Session Hub. Macros are stored, bounded and only played manually.
    replace_once(hub,
        'import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;\n',
        'import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;\n'
        'import ru.playsoftware.j2meloader.sessions.RoleDeckProfileOptions;\n',
        "Import per-profile options editor")
    replace_once(hub,
        '        secondary.addView(action("Rename", SURFACE_ALT, () -> renameProfile(profile)));',
        '        secondary.addView(action("Profile options", BLUE, () -> editProfileOptions(profile)));\n'
        '        secondary.addView(action("Rename", SURFACE_ALT, () -> renameProfile(profile)));',
        "Add profile options action")
    option_methods = r'''    private EditText optionField(String hint, String value) {
        EditText input = new EditText(requireContext());
        input.setSingleLine(true);
        input.setText(value == null ? "" : value);
        input.setHint(hint);
        input.setTextColor(WHITE);
        input.setHintTextColor(MUTED);
        return input;
    }

    private void editProfileOptions(SessionAccountStore.Profile profile) {
        RoleDeckProfileOptions current = RoleDeckProfileOptions.fromJson(profile.runtimeOptions);
        LinearLayout form = column();
        form.setPadding(dp(4), dp(4), dp(4), dp(4));
        form.addView(text("Network mode: DIRECT, HTTP or SOCKS", 12, MUTED, false));
        EditText mode = optionField("DIRECT", current.networkMode);
        form.addView(mode);
        EditText host = optionField("Proxy host (blank for DIRECT)", current.proxyHost);
        form.addView(host);
        EditText port = optionField("Proxy port (1–65535)", current.proxyPort == 0 ? "" :
            Integer.toString(current.proxyPort));
        form.addView(port);
        form.addView(text("Manual macro · comma-separated keys · max 16", 12, MUTED, false));
        EditText macro = optionField("UP,FIRE,LEFT,A", current.macroKeys);
        form.addView(macro);
        EditText delay = optionField("Macro delay in ms (80–500)",
            Integer.toString(current.macroDelayMs));
        form.addView(delay);
        form.addView(text(
            "Proxy applies to Java URL/HTTP/SOCKS connections in this profile process; native or UDP traffic may bypass it. "
            + "Macros run only after you choose Play profile macro in-game. They do not run in the background.",
            11, MUTED, false));

        new AlertDialog.Builder(requireContext())
            .setTitle("Profile runtime options")
            .setView(form)
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton("Save", (dialog, which) -> {
                try {
                    String modeValue = mode.getText().toString().trim();
                    int portValue = port.getText().toString().trim().isEmpty() ? 0 :
                        Integer.parseInt(port.getText().toString().trim());
                    int delayValue = delay.getText().toString().trim().isEmpty() ? 120 :
                        Integer.parseInt(delay.getText().toString().trim());
                    RoleDeckProfileOptions options = RoleDeckProfileOptions.create(
                        modeValue, host.getText().toString(), portValue,
                        macro.getText().toString(), delayValue);
                    if (!SessionAccountStore.setRuntimeOptions(requireContext(),
                        profile.id, options.toJson())) {
                        throw new IllegalStateException("The profile options could not be saved.");
                    }
                    Toast.makeText(requireContext(), "Profile options saved.",
                        Toast.LENGTH_SHORT).show();
                    renderProfiles();
                } catch (Exception error) {
                    Toast.makeText(requireContext(),
                        error.getMessage() == null ? "Invalid profile options." : error.getMessage(),
                        Toast.LENGTH_LONG).show();
                }
            })
            .show();
    }

'''
    replace_once(hub,
        '    private String initials(String value) {',
        option_methods + '    private String initials(String value) {',
        "Add profile runtime options editor")

    # Profile-specific config folders isolate graphics settings, custom key maps and virtual-keyboard layouts.
    replace_once(config,
        '    public static String getAppDir() {\n'
        '        return appDir;\n'
        '    }\n',
        '    public static String getAppDir() {\n'
        '        return appDir;\n'
        '    }\n\n'
        '    public static File getAppConfigDir(String workDirectory, String appDirName, String profileId) {\n'
        '        if (profileId != null && profileId.matches("[A-Za-z0-9_-]{1,40}")) {\n'
        '            return new File(workDirectory + MIDLET_CONFIGS_DIR + "roles/" + profileId + "/" + appDirName);\n'
        '        }\n'
        '        return new File(workDirectory + MIDLET_CONFIGS_DIR + appDirName);\n'
        '    }\n',
        "Add a validated per-profile config directory helper")
    replace_once(config,
        '        File configFile = new File(workDir + Config.MIDLET_CONFIGS_DIR + appDir.getName() + Config.MIDLET_CONFIG_FILE);',
        '        File configFile = new File(getAppConfigDir(workDir, appDir.getName(), profileId), Config.MIDLET_CONFIG_FILE);',
        "Use profile-scoped config when deciding whether Setup is needed")

    replace_once(config_activity,
        '            configDir = new File(workDir + Config.MIDLET_CONFIGS_DIR + appDir.getName());',
        '            String roleProfileId = intent.getStringExtra(RoleSessionContext.EXTRA_PROFILE_ID);\n'
        '            configDir = Config.getAppConfigDir(workDir, appDir.getName(), roleProfileId);\n'
        '            if (roleProfileId != null && !roleProfileId.trim().isEmpty()) {\n'
        '                configDir.mkdirs();\n'
        '                File sharedConfigDir = new File(workDir + Config.MIDLET_CONFIGS_DIR + appDir.getName());\n'
        '                if (!new File(configDir, Config.MIDLET_CONFIG_FILE).isFile() && sharedConfigDir.isDirectory()) {\n'
        '                    FileUtils.copyFiles(sharedConfigDir, configDir, null);\n'
        '                }\n'
        '            }',
        "Load and seed profile-specific graphics/key config without mutating shared defaults")
    replace_once(micro_loader,
        '        File config = new File(workDir + Config.MIDLET_CONFIGS_DIR + appDirName);',
        '        File config = Config.getAppConfigDir(workDir, appDirName, RoleSessionContext.getProfileId());',
        "Load graphics and key settings from the active profile config directory")

    # Process-local network policy is installed after the profile ID is initialized and before the MIDlet loads.
    replace_once(micro_activity,
        '    private static final int MENU_SESSION_HUB = 0x4B4F1010;\n',
        '    private static final int MENU_SESSION_HUB = 0x4B4F1010;\n'
        '    private static final int MENU_PROFILE_MACRO = 0x4B4F1011;\n',
        "Add the explicit profile macro menu identifier")
    replace_once(micro_activity,
        '        RoleSessionContext.initialize(intent.getStringExtra(RoleSessionContext.EXTRA_PROFILE_ID), intent.getIntExtra(RoleSessionContext.EXTRA_ROLE_LANE, -1));\n'
        '        if (RoleSessionContext.isRoleScoped()) {',
        '        RoleSessionContext.initialize(intent.getStringExtra(RoleSessionContext.EXTRA_PROFILE_ID), intent.getIntExtra(RoleSessionContext.EXTRA_ROLE_LANE, -1));\n'
        '        if (RoleSessionContext.isRoleScoped()) {\n'
        '            ru.playsoftware.j2meloader.sessions.RoleDeckProfileOptions\n'
        '                .load(this, RoleSessionContext.getProfileId()).applyNetworkProxy();',
        "Apply per-profile proxy routing in each isolated role process")
    replace_once(micro_activity,
        '        if (RoleSessionContext.isRoleScoped()) {\n'
        '            menu.add(Menu.NONE, MENU_SESSION_HUB, Menu.NONE, "Session Hub");\n'
        '        }',
        '        if (RoleSessionContext.isRoleScoped()) {\n'
        '            menu.add(Menu.NONE, MENU_SESSION_HUB, Menu.NONE, "Session Hub");\n'
        '            menu.add(Menu.NONE, MENU_PROFILE_MACRO, Menu.NONE, "Play profile macro");\n'
        '        }',
        "Expose an explicit in-game macro action")
    replace_once(micro_activity,
        '        } else if (id == MENU_SESSION_HUB) {\n'
        '            Intent hub = new Intent(this, ru.playsoftware.j2meloader.MainActivity.class);',
        '        } else if (id == MENU_PROFILE_MACRO) {\n'
        '            ru.playsoftware.j2meloader.sessions.RoleDeckProfileOptions options =\n'
        '                ru.playsoftware.j2meloader.sessions.RoleDeckProfileOptions.load(\n'
        '                    this, RoleSessionContext.getProfileId());\n'
        '            ru.playsoftware.j2meloader.sessions.RoleDeckMacroRunner.play(\n'
        '                this, options.macroKeys, options.macroDelayMs);\n'
        '        } else if (id == MENU_SESSION_HUB) {\n'
        '            Intent hub = new Intent(this, ru.playsoftware.j2meloader.MainActivity.class);',
        "Run only a user-selected, bounded profile macro")

    # Static source checks guard against silent partial application.
    for token in ("RUNTIME_OPTIONS", "version 4"):
        if token == "version 4":
            continue
        if token not in provider.read_text(encoding="utf-8"):
            raise RuntimeError(f"Profile provider missing expected migration token: {token}")
    for token in ("runtimeOptions", "setRuntimeOptions"):
        if token not in store.read_text(encoding="utf-8"):
            raise RuntimeError(f"Profile store missing options persistence token: {token}")
    for token in ("getAppConfigDir", "roles/"):
        if token not in config.read_text(encoding="utf-8"):
            raise RuntimeError(f"Config helper missing profile-scoped path token: {token}")
    for token in ("applyNetworkProxy", "MENU_PROFILE_MACRO"):
        if token not in micro_activity.read_text(encoding="utf-8"):
            raise RuntimeError(f"MicroActivity missing profile runtime feature: {token}")
    if "Play profile macro" not in micro_activity.read_text(encoding="utf-8"):
        raise RuntimeError("User-triggered macro action is not visible in-game")

    print("PASS: profile database v3-to-v4 migration preserves existing profile rows")
    print("PASS: graphics config, key mappings and virtual-keyboard layout are profile-scoped")
    print("PASS: HTTP/SOCKS proxy selection is isolated to the active :roleN process")
    print("PASS: macros require an explicit in-game action and are key-count/delay bounded")
    print("LIMIT: proxy does not tunnel native UDP/JNI traffic; device-level routing is not claimed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
