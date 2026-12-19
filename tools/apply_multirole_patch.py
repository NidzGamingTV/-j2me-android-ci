#!/usr/bin/env python3
from __future__ import annotations
import argparse
from pathlib import Path
import sys

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match in {path}, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def append_before(path: Path, marker: str, addition: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if addition.strip() in text:
        raise RuntimeError(f"{label}: already patched in {path}")
    count = text.count(marker)
    if count != 1:
        raise RuntimeError(f"{label}: expected one marker in {path}, found {count}")
    path.write_text(text.replace(marker, addition + marker, 1), encoding="utf-8")

def write_new(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise RuntimeError(f"Refusing to overwrite existing source file: {path}")
    path.write_text(content, encoding="utf-8")

def patch(root: Path) -> None:
    java = root / "app/src/main/java"
    manifest = root / "app/src/main/AndroidManifest.xml"
    strings = root / "app/src/main/res/values/strings.xml"

    write_new(java / "javax/microedition/shell/RoleSessionContext.java", '''package javax.microedition.shell;
import java.util.regex.Pattern;
public final class RoleSessionContext {
    public static final String EXTRA_ROLE_ID = "ru.playsoftware.j2meloader.extra.ROLE_ID";
    private static final Pattern VALID_ROLE_ID = Pattern.compile("[A-Za-z0-9_-]{1,40}");
    private static volatile String roleId = "";
    private RoleSessionContext() { }
    public static synchronized void initialize(String candidate) {
        if (candidate == null || candidate.trim().isEmpty()) { roleId = ""; return; }
        String normalized = candidate.trim();
        if (!VALID_ROLE_ID.matcher(normalized).matches()) throw new IllegalArgumentException("Invalid role identifier");
        roleId = normalized;
    }
    public static String getRoleId() { return roleId; }
    public static boolean isRoleScoped() { return !roleId.isEmpty(); }
    public static String getStoragePathSuffix() { return isRoleScoped() ? "/roles/" + roleId : ""; }
}
''')
    write_new(java / "javax/microedition/shell/RoleSlot1Activity.java", '''package javax.microedition.shell;
public final class RoleSlot1Activity extends MicroActivity { }
''')
    write_new(java / "javax/microedition/shell/RoleSlot2Activity.java", '''package javax.microedition.shell;
public final class RoleSlot2Activity extends MicroActivity { }
''')

    activity = java / "javax/microedition/shell/MicroActivity.java"
    replace_once(activity,
        "\t\tIntent intent = getIntent();\n\t\tif (BuildConfig.FULL_EMULATOR) {",
        "\t\tIntent intent = getIntent();\n\t\tRoleSessionContext.initialize(intent.getStringExtra(RoleSessionContext.EXTRA_ROLE_ID));\n\t\tif (BuildConfig.FULL_EMULATOR) {",
        "Initialize role identity")
    replace_once(activity,
        "\t\t}\n\t\tString arguments = intent.getStringExtra(KEY_START_ARGUMENTS);",
        "\t\t}\n\t\tif (BuildConfig.FULL_EMULATOR) {\n\t\t\tAppClassLoader.setDataDir(new File(appPath));\n\t\t}\n\t\tString arguments = intent.getStringExtra(KEY_START_ARGUMENTS);",
        "Set role data root before loader initialization")

    app_loader = java / "javax/microedition/shell/AppClassLoader.java"
    replace_once(app_loader,
        "\t\tdataDir = appDir.getParentFile().getParent() + Config.MIDLET_DATA_DIR + appDir.getName();",
        "\t\tdataDir = appDir.getParentFile().getParent() + Config.MIDLET_DATA_DIR + appDir.getName()\n\t\t\t\t+ RoleSessionContext.getStoragePathSuffix();",
        "Namespace RMS and private data")

    micro_loader = java / "javax/microedition/shell/MicroLoader.java"
    replace_once(micro_loader,
        "\t\tFile appDataDir = new File(Config.getDataDir(), appDirName);",
        "\t\tFile appDataDir = new File(AppClassLoader.getDataDir());",
        "Use role-scoped app data")
    replace_once(micro_loader,
        "\t\tString dataUri = \"file:///sys/\" + appDirName;",
        "\t\tString dataUri = \"file:///sys/\" + appDirName + RoleSessionContext.getStoragePathSuffix();",
        "Namespace JSR-75 sys URI")

    context_holder = java / "javax/microedition/util/ContextHolder.java"
    replace_once(context_holder,
        "import javax.microedition.shell.MicroActivity;",
        "import javax.microedition.shell.MicroActivity;\nimport javax.microedition.shell.RoleSessionContext;",
        "Import role context")
    replace_once(context_holder,
        "\t\tif (BuildConfig.FULL_EMULATOR) {\n\t\t\tFile dir = new File(Config.getEmulatorDir() + \"/cache\");\n\t\t\tif (dir.isDirectory() || dir.mkdirs())\n\t\t\t\treturn dir;\n\t\t}",
        "\t\tif (BuildConfig.FULL_EMULATOR) {\n\t\t\tif (RoleSessionContext.isRoleScoped()) {\n\t\t\t\tFile dir = new File(AppClassLoader.getDataDir(), \"cache\");\n\t\t\t\tif (dir.isDirectory() || dir.mkdirs()) return dir;\n\t\t\t}\n\t\t\tFile dir = new File(Config.getEmulatorDir() + \"/cache\");\n\t\t\tif (dir.isDirectory() || dir.mkdirs())\n\t\t\t\treturn dir;\n\t\t}",
        "Use role-specific cache")

    versions = root / "gradle/libs.versions.toml"
    replace_once(versions, 'minSdk = "21"', 'minSdk = "29"', "Set the supported Android floor to API 29")

    config = java / "ru/playsoftware/j2meloader/config/Config.java"
    replace_once(config,
        "import javax.microedition.shell.MicroActivity;",
        "import javax.microedition.shell.MicroActivity;\nimport javax.microedition.shell.RoleSessionContext;\nimport javax.microedition.shell.RoleSlot1Activity;\nimport javax.microedition.shell.RoleSlot2Activity;",
        "Import role components")
    replace_once(config,
        "\tpublic static String getFsInternalDir() {\n\t\treturn emulatorDir + FS_DIR + \"c/\";\n\t}\n\n\tpublic static String getFsExternalDir() {\n\t\tif (FileUtils.isExternalStorageLegacy()) {\n\t\t\treturn Environment.getExternalStorageDirectory().getPath() + \"/\";\n\t\t} else {\n\t\t\treturn emulatorDir + FS_DIR + \"e/\";\n\t\t}\n\t}",
        "\tpublic static String getFsInternalDir() {\n\t\tString path = emulatorDir + FS_DIR + \"c/\";\n\t\treturn RoleSessionContext.isRoleScoped() ? path + \"roles/\" + RoleSessionContext.getRoleId() + \"/\" : path;\n\t}\n\n\tpublic static String getFsExternalDir() {\n\t\tif (RoleSessionContext.isRoleScoped()) return emulatorDir + FS_DIR + \"e/roles/\" + RoleSessionContext.getRoleId() + \"/\";\n\t\tif (FileUtils.isExternalStorageLegacy()) return Environment.getExternalStorageDirectory().getPath() + \"/\";\n\t\treturn emulatorDir + FS_DIR + \"e/\";\n\t}",
        "Namespace C and E virtual filesystems")

    role_method = '''
\t/** Launch a configured MIDlet in a dedicated process and role storage namespace. */
\tpublic static void startAppInRole(Context context, String name, String path, String roleId, int slot) {
\t\tif (slot != 1 && slot != 2) throw new IllegalArgumentException("Unsupported role process slot: " + slot);
\t\tFile appDir = new File(path);
\t\tString workDir = appDir.getParentFile().getParent();
\t\tFile profile = new File(workDir + Config.MIDLET_CONFIGS_DIR + appDir.getName());
\t\tif (!profile.exists()) { startApp(context, name, path, true, null); return; }
\t\tIntent intent = new Intent(Intent.ACTION_DEFAULT, Uri.parse(path), context,
\t\t\t\tslot == 1 ? RoleSlot1Activity.class : RoleSlot2Activity.class);
\t\tintent.putExtra(KEY_MIDLET_NAME, name);
\t\tintent.putExtra(KEY_START_ARGUMENTS, (String) null);
\t\tintent.putExtra(RoleSessionContext.EXTRA_ROLE_ID, roleId);
\t\tintent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
\t\tcontext.startActivity(intent);
\t}
'''
    append_before(config, "\n\tprivate static void initDirs(String path) {", role_method, "Add role launch method")

    apps = java / "ru/playsoftware/j2meloader/applist/AppsListFragment.java"
    replace_once(apps,
        "\tprivate static final String TAG = AppsListFragment.class.getSimpleName();",
        "\tprivate static final String TAG = AppsListFragment.class.getSimpleName();\n\tprivate static final int MENU_START_ROLE_1 = 0x4B4F0011;\n\tprivate static final int MENU_START_ROLE_2 = 0x4B4F0012;",
        "Add role menu IDs")
    replace_once(apps,
        "\t\tif (!ShortcutManagerCompat.isRequestPinShortcutSupported(requireContext())) {",
        "\t\tmenu.add(Menu.NONE, MENU_START_ROLE_1, Menu.NONE, R.string.action_start_role_1);\n\t\tmenu.add(Menu.NONE, MENU_START_ROLE_2, Menu.NONE, R.string.action_start_role_2);\n\t\tif (!ShortcutManagerCompat.isRequestPinShortcutSupported(requireContext())) {",
        "Add isolated role menu items")
    replace_once(apps,
        "\t\t} else if (itemId == R.id.action_context_delete) {",
        "\t\t} else if (itemId == MENU_START_ROLE_1 || itemId == MENU_START_ROLE_2) {\n\t\t\tint slot = itemId == MENU_START_ROLE_1 ? 1 : 2;\n\t\t\tif (isRoleSlotRunning(slot)) {\n\t\t\t\tToast.makeText(requireContext(), R.string.role_slot_already_active, Toast.LENGTH_SHORT).show();\n\t\t\t} else {\n\t\t\t\tAppItem app = (AppItem) entry;\n\t\t\t\tConfig.startAppInRole(requireActivity(), app.getTitle(), app.getPathExt(), \"role-\" + slot, slot);\n\t\t\t}\n\t\t} else if (itemId == R.id.action_context_delete) {",
        "Dispatch role menu actions")
    helper = '''
\tprivate boolean isRoleSlotRunning(int slot) {
\t\tActivityManager manager = (ActivityManager) requireContext().getSystemService(Context.ACTIVITY_SERVICE);
\t\tif (manager == null) return true;
\t\tList<ActivityManager.RunningAppProcessInfo> processes = manager.getRunningAppProcesses();
\t\tif (processes == null) return true;
\t\tString expected = requireContext().getPackageName() + (slot == 1 ? ":role1" : ":role2");
\t\tfor (ActivityManager.RunningAppProcessInfo process : processes) if (expected.equals(process.processName)) return true;
\t\treturn false;
\t}
'''
    append_before(apps, "\n\tprivate void openFolder(@Nullable AppFolder folder) {", helper, "Add conservative slot occupancy check")

    addition = '''\n        <activity
            android:name="javax.microedition.shell.RoleSlot1Activity"
            android:exported="false"
            android:launchMode="singleTask"
            android:theme="@style/AppTheme.NoActionBar"
            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"
            android:process=":role1" />
        <activity
            android:name="javax.microedition.shell.RoleSlot2Activity"
            android:exported="false"
            android:launchMode="singleTask"
            android:theme="@style/AppTheme.NoActionBar"
            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"
            android:process=":role2" />
'''
    replace_once(manifest,
        "            android:name=\"javax.microedition.shell.MicroActivity\"\n            android:exported=\"false\"\n            android:theme=\"@style/AppTheme.NoActionBar\"\n            android:configChanges=\"orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode\"\n            android:process=\":midlet\" />",
        "            android:name=\"javax.microedition.shell.MicroActivity\"\n            android:exported=\"false\"\n            android:theme=\"@style/AppTheme.NoActionBar\"\n            android:configChanges=\"orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode\"\n            android:process=\":midlet\" />" + addition.rstrip(),
        "Declare independent Android processes")
    append_before(strings, "</resources>", '''
    <string name="action_start_role_1">Start in isolated Role 1</string>
    <string name="action_start_role_2">Start in isolated Role 2</string>
    <string name="role_slot_already_active">This role process is already active. Stop it before reusing this slot.</string>
''', "Add role launch strings")
    write_new(root / "app/src/test/java/javax/microedition/shell/RoleSessionContextTest.java", '''package javax.microedition.shell;
import static org.junit.Assert.*;
import org.junit.After;
import org.junit.Test;
public class RoleSessionContextTest {
    @After public void reset() { RoleSessionContext.initialize(null); }
    @Test public void defaultLaunchKeepsLegacyStoragePath() {
        RoleSessionContext.initialize(null);
        assertFalse(RoleSessionContext.isRoleScoped());
        assertEquals("", RoleSessionContext.getStoragePathSuffix());
    }
    @Test public void rolesReceiveDifferentNamespaces() {
        RoleSessionContext.initialize("role-1");
        assertEquals("/roles/role-1", RoleSessionContext.getStoragePathSuffix());
        RoleSessionContext.initialize("role-2");
        assertEquals("/roles/role-2", RoleSessionContext.getStoragePathSuffix());
    }
    @Test public void rejectsUnsafeIdentifiers() {
        try { RoleSessionContext.initialize("../shared"); fail("unsafe id accepted"); }
        catch (IllegalArgumentException expected) { assertFalse(RoleSessionContext.isRoleScoped()); }
    }
}
''')
    print("PASS: applied first two-role isolation milestone (two Android process slots; role-scoped mutable storage).")
    print("INCOMPLETE: full tab UI, persistent role profiles, macro engine, and low-RAM governor are not included.")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    if not (root / "app/src/main/java/javax/microedition/shell/MicroActivity.java").is_file():
        parser.error(f"not a J2ME Loader source root: {root}")
    patch(root)
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: role isolation patch not applied: {exc}", file=sys.stderr)
        raise SystemExit(1)
