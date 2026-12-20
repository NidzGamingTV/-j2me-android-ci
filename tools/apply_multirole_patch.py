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
    micro_activity = java / "javax/microedition/shell/MicroActivity.java"
    replace_once(micro_activity,
        "\tprivate static final int ORIENTATION_LANDSCAPE = 3;",
        "\tprivate static final int ORIENTATION_LANDSCAPE = 3;\n\tprivate static final int MENU_SESSION_HUB = 0x4B4F1010;",
        "Add Session Hub menu action")
    replace_once(micro_activity,
        "\t\tif (ContextHolder.getVk() == null) {\n\t\t\tmenu.findItem(R.id.action_submenu_vk).setVisible(false);\n\t\t}\n\t\treturn true;",
        "\t\tif (ContextHolder.getVk() == null) {\n\t\t\tmenu.findItem(R.id.action_submenu_vk).setVisible(false);\n\t\t}\n\t\tif (RoleSessionContext.isRoleScoped()) {\n\t\t\tmenu.add(Menu.NONE, MENU_SESSION_HUB, Menu.NONE, \"Session Hub\");\n\t\t}\n\t\treturn true;",
        "Expose Session Hub from isolated game sessions")
    replace_once(micro_activity,
        "\t\t} else if (id == R.id.action_limit_fps) {\n\t\t\tshowLimitFpsDialog();",
        "\t\t} else if (id == R.id.action_limit_fps) {\n\t\t\tshowLimitFpsDialog();\n\t\t} else if (id == MENU_SESSION_HUB) {\n\t\t\tIntent hub = new Intent(this, ru.playsoftware.j2meloader.MainActivity.class);\n\t\t\thub.setAction(\"ru.playsoftware.j2meloader.ACTION_SHOW_SESSION_HUB\");\n\t\t\thub.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);\n\t\t\tstartActivity(hub);",
        "Return to the manager without destroying the role process")

    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"
    replace_once(main_activity,
        "\tprotected void onNewIntent(Intent intent) {\n\t\tsuper.onNewIntent(intent);\n\t\tUri uri = intent.getData();",
        "\tprotected void onNewIntent(Intent intent) {\n\t\tsuper.onNewIntent(intent);\n\t\tif (\"ru.playsoftware.j2meloader.ACTION_SHOW_SESSION_HUB\".equals(intent.getAction())) {\n\t\t\tgetSupportFragmentManager().popBackStack(null, androidx.fragment.app.FragmentManager.POP_BACK_STACK_INCLUSIVE);\n\t\t\tgetSupportFragmentManager().beginTransaction()\n\t\t\t\t.replace(R.id.container, new AccountManagerFragment()).commit();\n\t\t\treturn;\n\t\t}\n\t\tUri uri = intent.getData();",
        "Restore the Session Hub when returning from a role")

    write_new(java / "javax/microedition/shell/RoleSlot1Activity.java", '''package javax.microedition.shell;
public final class RoleSlot1Activity extends RoleSlotActivity {
    @Override protected String getRoleId() { return "role-1"; }
}
''')
    write_new(java / "javax/microedition/shell/RoleSlot2Activity.java", '''package javax.microedition.shell;
public final class RoleSlot2Activity extends RoleSlotActivity {
    @Override protected String getRoleId() { return "role-2"; }
}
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
\t/** Launch a MIDlet in the selected isolated process, preserving the role through first-time setup. */
\tpublic static void startAppInRole(Context context, String name, String path, String roleId, int slot) {
\t\tif (slot != 1 && slot != 2) throw new IllegalArgumentException("Unsupported role process slot: " + slot);
\t\tif (!("role-" + slot).equals(roleId)) throw new IllegalArgumentException("Role ID does not match process slot");
\t\tFile appDir = new File(path);
\t\tString workDir = appDir.getParentFile().getParent();
\t\tFile configFile = new File(workDir + Config.MIDLET_CONFIGS_DIR + appDir.getName() + Config.MIDLET_CONFIG_FILE);
\t\tIntent intent;
\t\tif (!configFile.isFile()) {
\t\t\tintent = new Intent(ACTION_EDIT, Uri.parse(path), context, ConfigActivity.class);
\t\t} else {
\t\t\tintent = new Intent(Intent.ACTION_DEFAULT, Uri.parse(path), context,
\t\t\t\t\tslot == 1 ? RoleSlot1Activity.class : RoleSlot2Activity.class);
\t\t}
\t\tintent.putExtra(KEY_MIDLET_NAME, name);
\t\tintent.putExtra(KEY_START_ARGUMENTS, (String) null);
\t\tintent.putExtra(RoleSessionContext.EXTRA_ROLE_ID, roleId);
\t\tintent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
\t\tcontext.startActivity(intent);
\t}

\t/** Open emulator settings for an account without losing its process slot. */
\tpublic static void configureAppInRole(Context context, String name, String path, String roleId, int slot) {
\t\tif (slot != 1 && slot != 2) throw new IllegalArgumentException("Unsupported role process slot: " + slot);
\t\tif (!("role-" + slot).equals(roleId)) throw new IllegalArgumentException("Role ID does not match process slot");
\t\tIntent intent = new Intent(ACTION_EDIT, Uri.parse(path), context, ConfigActivity.class);
\t\tintent.putExtra(KEY_MIDLET_NAME, name);
\t\tintent.putExtra(KEY_START_ARGUMENTS, (String) null);
\t\tintent.putExtra(RoleSessionContext.EXTRA_ROLE_ID, roleId);
\t\tintent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
\t\tcontext.startActivity(intent);
\t}
'''
    append_before(config, "\n\tprivate static void initDirs(String path) {", role_method, "Add role launch and setup methods")

    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"
    replace_once(config_activity,
        "import javax.microedition.shell.MicroActivity;",
        "import javax.microedition.shell.MicroActivity;\nimport javax.microedition.shell.RoleSessionContext;\nimport javax.microedition.shell.RoleSlot1Activity;\nimport javax.microedition.shell.RoleSlot2Activity;",
        "Import isolated role targets into setup screen")
    replace_once(config_activity,
        "\t\tIntent i = new Intent(this, MicroActivity.class);\n\t\ti.setData(getIntent().getData());\n\t\ti.putExtra(KEY_MIDLET_NAME, getIntent().getStringExtra(KEY_MIDLET_NAME));",
        "\t\tString roleId = getIntent().getStringExtra(RoleSessionContext.EXTRA_ROLE_ID);\n\t\tClass<?> target = MicroActivity.class;\n\t\tif (\"role-1\".equals(roleId)) target = RoleSlot1Activity.class;\n\t\telse if (\"role-2\".equals(roleId)) target = RoleSlot2Activity.class;\n\t\tIntent i = new Intent(this, target);\n\t\ti.setData(getIntent().getData());\n\t\ti.putExtra(KEY_MIDLET_NAME, getIntent().getStringExtra(KEY_MIDLET_NAME));\n\t\tif (roleId != null) i.putExtra(RoleSessionContext.EXTRA_ROLE_ID, roleId);",
        "Preserve isolated role through initial game configuration")

    app_adapter = java / "ru/playsoftware/j2meloader/applist/AppsListAdapter.java"
    replace_once(app_adapter,
        "import androidx.recyclerview.widget.RecyclerView;",
        "import android.content.Context;\nimport androidx.preference.PreferenceManager;\nimport androidx.recyclerview.widget.RecyclerView;",
        "Import account slot selection into app list")
    replace_once(app_adapter,
        "\t\t\t\t} else {\n\t\t\t\t\tAppItem item = (AppItem) entry;\n\t\t\t\t\tConfig.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);\n\t\t\t\t}",
        "\t\t\t\t} else {\n\t\t\t\t\tAppItem item = (AppItem) entry;\n\t\t\t\t\tContext context = v.getContext();\n\t\t\t\t\tandroid.content.SharedPreferences defaults = PreferenceManager.getDefaultSharedPreferences(context);\n\t\t\t\t\tint pendingSlot = defaults.getInt(\"ko.pending_role_slot\", 0);\n\t\t\t\t\tif (pendingSlot == 1 || pendingSlot == 2) {\n\t\t\t\t\t\tdefaults.edit().remove(\"ko.pending_role_slot\").apply();\n\t\t\t\t\t\tcontext.getSharedPreferences(\"ko_account_manager\", Context.MODE_PRIVATE).edit()\n\t\t\t\t\t\t\t.putString(\"game_name_\" + pendingSlot, item.getTitle())\n\t\t\t\t\t\t\t.putString(\"game_path_\" + pendingSlot, item.getPathExt()).apply();\n\t\t\t\t\t\tConfig.startAppInRole(context, item.getTitle(), item.getPathExt(), \"role-\" + pendingSlot, pendingSlot);\n\t\t\t\t\t} else {\n\t\t\t\t\t\tConfig.startApp(context, item.getTitle(), item.getPathExt(), false);\n\t\t\t\t\t}\n\t\t\t\t}",
        "Bind selected game to pending account slot")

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

    write_new(java / "javax/microedition/shell/RoleSlotActivity.java", '''package javax.microedition.shell;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Bundle;
import androidx.core.content.ContextCompat;
public abstract class RoleSlotActivity extends MicroActivity {
    public static final String ACTION_CLOSE_ROLE = "ru.playsoftware.j2meloader.ACTION_CLOSE_ROLE";
    public static final String EXTRA_CLOSE_ROLE_ID = "ru.playsoftware.j2meloader.EXTRA_CLOSE_ROLE_ID";
    private BroadcastReceiver closeReceiver;
    protected abstract String getRoleId();
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        closeReceiver = new BroadcastReceiver() {
            @Override public void onReceive(Context context, Intent intent) {
                if (getRoleId().equals(intent.getStringExtra(EXTRA_CLOSE_ROLE_ID))) finish();
            }
        };
        ContextCompat.registerReceiver(this, closeReceiver,
            new IntentFilter(ACTION_CLOSE_ROLE), ContextCompat.RECEIVER_NOT_EXPORTED);
    }
    @Override protected void onDestroy() {
        if (closeReceiver != null) {
            unregisterReceiver(closeReceiver);
            closeReceiver = null;
        }
        super.onDestroy();
    }
}
''')

    write_new(java / "ru/playsoftware/j2meloader/AccountManagerFragment.java", '''package ru.playsoftware.j2meloader;
import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.fragment.app.Fragment;
import androidx.preference.PreferenceManager;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import ru.playsoftware.j2meloader.applist.AppsListFragment;
import ru.playsoftware.j2meloader.config.Config;
import javax.microedition.shell.RoleSlotActivity;

public final class AccountManagerFragment extends Fragment {
    private static final String PREFS = "ko_account_manager";
    private static final String PENDING_SLOT = "ko.pending_role_slot";
    private static final int MAX_SLOTS = 2;
    private static final int BG = Color.rgb(10, 18, 35);
    private static final int CARD = Color.rgb(31, 51, 79);
    private static final int GOLD = Color.rgb(255, 190, 45);
    private static final int MUTED = Color.rgb(151, 168, 190);
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Set<Integer> selectedSlots = new HashSet<>();
    private SharedPreferences accounts;
    private LinearLayout accountList;
    private LinearLayout roleTabs;
    private int selectedSlot = 1;
    private int lastRoleStateMask = -1;
    private TextView title;
    private TextView cpuValue;
    private TextView ramValue;
    private TextView javaValue;
    private TextView tabValue;
    private long lastCpu;
    private long lastWall;
    private View root;

    private final Runnable metricsTicker = new Runnable() {
        @Override public void run() {
            updateMetrics();
            handler.postDelayed(this, 1000L);
        }
    };

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private LinearLayout linear(boolean horizontal) {
        LinearLayout result = new LinearLayout(requireContext());
        result.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        return result;
    }

    private TextView label(String value, float size, int color, boolean bold) {
        TextView text = new TextView(requireContext());
        text.setText(value);
        text.setTextSize(size);
        text.setTextColor(color);
        if (bold) text.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return text;
    }

    private GradientDrawable shape(int color, int strokeColor, int radius) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(radius));
        if (strokeColor != 0) drawable.setStroke(dp(2), strokeColor);
        return drawable;
    }

    private Button actionButton(String text, int color, Runnable action) {
        Button button = new Button(requireContext());
        button.setText(text);
        button.setAllCaps(false);
        button.setTextColor(Color.WHITE);
        button.setTextSize(14);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setMinHeight(dp(42));
        button.setPadding(dp(12), 0, dp(12), 0);
        button.setBackground(shape(color, Color.argb(90, 255, 255, 255), 11));
        button.setOnClickListener(v -> action.run());
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(42));
        params.setMargins(dp(3), dp(2), dp(3), dp(2));
        button.setLayoutParams(params);
        return button;
    }

    private void line(LinearLayout parent) {
        View divider = new View(requireContext());
        divider.setBackgroundColor(Color.rgb(48, 63, 87));
        parent.addView(divider, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
    }

    @Nullable @Override public View onCreateView(@NonNull android.view.LayoutInflater inflater,
            @Nullable ViewGroup container, @Nullable Bundle state) {
        accounts = requireContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        if (!accounts.contains("enabled_1")) {
            accounts.edit().putBoolean("enabled_1", true)
                .putString("name_1", "Account 1").putBoolean("enabled_2", false).apply();
        }

        LinearLayout page = linear(false);
        page.setBackgroundColor(BG);
        page.setPadding(dp(14), dp(8), dp(14), dp(8));
        root = page;

        boolean wide = getResources().getConfiguration().screenWidthDp >= 700;
        LinearLayout header = linear(wide);
        header.setGravity(Gravity.CENTER_VERTICAL);
        title = label("KNIGHTONLINE • SESSION HUB", 18, GOLD, true);
        title.setGravity(Gravity.CENTER_VERTICAL);
        if (wide) header.addView(title, new LinearLayout.LayoutParams(0, dp(48), 1f));
        else header.addView(title, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(42)));

        HorizontalScrollView actionsScroll = new HorizontalScrollView(requireContext());
        actionsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout actions = linear(true);
        actions.setGravity(Gravity.CENTER_VERTICAL);
        actions.addView(actionButton("Library", Color.rgb(0, 130, 190), () -> openLibrary(0)));
        actions.addView(actionButton("Memory", Color.rgb(111, 55, 226), this::showMemory));
        actions.addView(actionButton("Add", Color.rgb(20, 157, 75), this::addAccount));
        actions.addView(actionButton("Remove", Color.rgb(205, 32, 43), this::deleteSelected));
        actionsScroll.addView(actions);
        header.addView(actionsScroll, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(48)));
        page.addView(header);
        line(page);

        LinearLayout metrics = linear(true);
        metrics.setGravity(Gravity.CENTER_VERTICAL);
        cpuValue = label("CPU MAIN: --", 13, Color.rgb(65, 190, 245), true);
        ramValue = label("APP RAM: --", 13, Color.WHITE, true);
        javaValue = label("JAVA: --", 13, GOLD, true);
        tabValue = label("SLOTS: 0/2", 13, Color.rgb(70, 220, 140), true);
        TextView[] metricViews = {cpuValue, ramValue, javaValue, tabValue};
        for (TextView metric : metricViews) {
            metric.setGravity(Gravity.CENTER);
            metric.setSingleLine(true);
            metric.setTextSize(12);
            metrics.addView(metric, new LinearLayout.LayoutParams(0, dp(42), 1f));
        }
        page.addView(metrics);
        line(page);

        HorizontalScrollView tabsScroll = new HorizontalScrollView(requireContext());
        tabsScroll.setHorizontalScrollBarEnabled(false);
        roleTabs = linear(true);
        roleTabs.setGravity(Gravity.CENTER_VERTICAL);
        tabsScroll.addView(roleTabs);
        page.addView(tabsScroll, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(48)));
        line(page);

        ScrollView listScroll = new ScrollView(requireContext());
        listScroll.setFillViewport(true);
        accountList = linear(false);
        accountList.setPadding(0, dp(10), 0, dp(10));
        listScroll.addView(accountList);
        page.addView(listScroll, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        renderAccounts();
        updateMetrics();
        return page;
    }

    @Override public void onResume() {
        super.onResume();
        if (getActivity() instanceof AppCompatActivity) {
            androidx.appcompat.app.ActionBar bar =
                ((AppCompatActivity) getActivity()).getSupportActionBar();
            if (bar != null) bar.hide();
        }
        handler.removeCallbacks(metricsTicker);
        PreferenceManager.getDefaultSharedPreferences(requireContext()).edit().remove(PENDING_SLOT).apply();
        handler.post(metricsTicker);
        renderAccounts();
    }

    @Override public void onPause() {
        handler.removeCallbacks(metricsTicker);
        super.onPause();
    }

    @Override public void onDestroyView() {
        handler.removeCallbacks(metricsTicker);
        accountList = null;
        roleTabs = null;
        root = null;
        super.onDestroyView();
    }

    private int enabledCount() {
        int count = 0;
        for (int slot = 1; slot <= MAX_SLOTS; slot++)
            if (accounts.getBoolean("enabled_" + slot, false)) count++;
        return count;
    }

    private void renderAccounts() {
        if (accountList == null || roleTabs == null || accounts == null) return;
        accountList.removeAllViews();
        roleTabs.removeAllViews();
        int count = enabledCount();
        if (!accounts.getBoolean("enabled_" + selectedSlot, false)) {
            selectedSlot = 0;
            for (int slot = 1; slot <= MAX_SLOTS; slot++) {
                if (accounts.getBoolean("enabled_" + slot, false)) {
                    selectedSlot = slot;
                    break;
                }
            }
        }
        if (title != null) title.setText("KNIGHTONLINE • SESSION HUB (" + count + "/2)");
        for (int slot = 1; slot <= MAX_SLOTS; slot++) {
            if (accounts.getBoolean("enabled_" + slot, false)) {
                final int targetSlot = slot;
                String accountName = accounts.getString("name_" + slot, "Account " + slot);
                boolean selected = slot == selectedSlot;
                roleTabs.addView(actionButton(
                    (selected ? "●  " : "○  ") + "SLOT " + slot + "  " + accountName,
                    selected ? Color.rgb(145, 105, 24) : Color.rgb(36, 54, 78),
                    () -> {
                        selectedSlot = targetSlot;
                        renderAccounts();
                    }));
            }
        }
        if (count == 0) {
            TextView empty = label("No accounts yet. Add a slot, then choose the KnightOnline game for it.", 15, MUTED, false);
            empty.setGravity(Gravity.CENTER);
            accountList.addView(empty, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(120)));
        } else {
            accountList.addView(buildAccountCard(selectedSlot));
        }
    }

    private View buildAccountCard(int slot) {
        boolean wide = getResources().getConfiguration().screenWidthDp >= 620;
        LinearLayout card = linear(wide);
        card.setGravity(Gravity.CENTER_VERTICAL);
        card.setPadding(dp(10), dp(8), dp(10), dp(8));
        card.setBackground(shape(CARD, GOLD, 10));
        LinearLayout.LayoutParams cardParams = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cardParams.setMargins(0, dp(5), 0, dp(7));
        card.setLayoutParams(cardParams);

        LinearLayout info = linear(true);
        info.setGravity(Gravity.CENTER_VERTICAL);
        CheckBox check = new CheckBox(requireContext());
        check.setButtonTintList(new ColorStateList(
            new int[][] {new int[] {android.R.attr.state_checked}, new int[] {}},
            new int[] {GOLD, MUTED}));
        check.setChecked(selectedSlots.contains(slot));
        check.setOnCheckedChangeListener((button, checked) -> {
            if (checked) selectedSlots.add(slot); else selectedSlots.remove(slot);
        });
        info.addView(check, new LinearLayout.LayoutParams(dp(34), dp(42)));

        LinearLayout textBlock = linear(false);
        TextView name = label("#" + slot + "  " +
            accounts.getString("name_" + slot, "Account " + slot), 17, GOLD, true);
        boolean running = isRoleRunning(slot);
        String gameName = accounts.getString("game_name_" + slot, null);
        String gamePath = accounts.getString("game_path_" + slot, null);
        String statusText;
        if (running) statusText = "RUNNING • ISOLATED ROLE " + slot;
        else if (gamePath == null || gamePath.trim().isEmpty()) statusText = "NO GAME ASSIGNED • SELECT GAME";
        else if (!new java.io.File(gamePath).exists()) statusText = "GAME NOT FOUND • SELECT AGAIN";
        else statusText = "READY • " + gameName;
        TextView status = label(statusText, 13, running ? Color.rgb(80, 224, 150) : MUTED, true);
        textBlock.addView(name);
        textBlock.addView(status);
        info.addView(textBlock, new LinearLayout.LayoutParams(0,
            ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        card.addView(info, new LinearLayout.LayoutParams(
            wide ? 0 : ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT, wide ? 1f : 0f));

        LinearLayout controls = linear(true);
        controls.setGravity(Gravity.CENTER_VERTICAL);
        controls.addView(actionButton("Game", Color.rgb(0, 130, 190), () -> openLibrary(slot)));
        controls.addView(actionButton("Setup", Color.rgb(111, 55, 190), () -> configureAccount(slot)));
        if (running) {
            controls.addView(actionButton("Open", Color.rgb(71, 87, 108), () ->
                Toast.makeText(requireContext(), "This account is already running.", Toast.LENGTH_SHORT).show()));
            controls.addView(actionButton("Stop", Color.rgb(205, 55, 55), () -> closeRole(slot)));
        } else {
            controls.addView(actionButton("Open", Color.rgb(24, 150, 78), () -> launchAccount(slot)));
            controls.addView(actionButton("Stop", Color.rgb(71, 87, 108), () ->
                Toast.makeText(requireContext(), "This account is not running.", Toast.LENGTH_SHORT).show()));
        }
        if (wide) {
            card.addView(controls);
        } else {
            card.setOrientation(LinearLayout.VERTICAL);
            card.addView(controls);
        }
        return card;
    }

    private boolean isRoleRunning(int slot) {
        ActivityManager manager = (ActivityManager) requireContext().getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return false;
        String expected = slot == 1 ?
            "javax.microedition.shell.RoleSlot1Activity" :
            "javax.microedition.shell.RoleSlot2Activity";
        try {
            for (ActivityManager.AppTask task : manager.getAppTasks()) {
                ActivityManager.RecentTaskInfo info = task.getTaskInfo();
                if (info != null && info.topActivity != null &&
                    expected.equals(info.topActivity.getClassName())) return true;
            }
        } catch (RuntimeException ignored) { }
        return false;
    }

    private int activeCount() {
        int count = 0;
        for (int slot = 1; slot <= MAX_SLOTS; slot++)
            if (accounts.getBoolean("enabled_" + slot, false) && isRoleRunning(slot)) count++;
        return count;
    }

    private float getAppRamMb() {
        ActivityManager manager = (ActivityManager) requireContext().getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return 0f;
        try {
            List<ActivityManager.RunningAppProcessInfo> processes = manager.getRunningAppProcesses();
            ArrayList<Integer> ids = new ArrayList<>();
            String appId = requireContext().getPackageName();
            if (processes != null) {
                for (ActivityManager.RunningAppProcessInfo process : processes) {
                    if (process.processName != null &&
                        (process.processName.equals(appId) || process.processName.startsWith(appId + ":"))) {
                        ids.add(process.pid);
                    }
                }
            }
            if (ids.isEmpty()) ids.add(Process.myPid());
            int[] pids = new int[ids.size()];
            for (int i = 0; i < ids.size(); i++) pids[i] = ids.get(i);
            android.os.Debug.MemoryInfo[] memory = manager.getProcessMemoryInfo(pids);
            long totalPssKb = 0L;
            for (android.os.Debug.MemoryInfo item : memory) totalPssKb += item.getTotalPss();
            return totalPssKb / 1024f;
        } catch (RuntimeException ignored) {
            return 0f;
        }
    }

    private void updateMetrics() {
        if (cpuValue == null || getContext() == null || accounts == null) return;
        long nowCpu = Process.getElapsedCpuTime();
        long nowWall = SystemClock.elapsedRealtime();
        float cpu = 0f;
        if (lastWall > 0 && nowWall > lastWall) {
            cpu = Math.max(0f, (nowCpu - lastCpu) * 100f / (nowWall - lastWall));
        }
        lastCpu = nowCpu;
        lastWall = nowWall;
        if (cpu > 100f) cpu = 100f;

        float ramMb = getAppRamMb();
        Runtime runtime = Runtime.getRuntime();
        float javaUsed = (runtime.totalMemory() - runtime.freeMemory()) / (1024f * 1024f);
        float javaMax = runtime.maxMemory() / (1024f * 1024f);
        cpuValue.setText(String.format(Locale.US, "CPU: %.1f%%", cpu));
        ramValue.setText(String.format(Locale.US, "RAM: %.1f MB", ramMb));
        javaValue.setText(String.format(Locale.US, "JAVA: %.1f/%.0f MB", javaUsed, javaMax));
        int roleStateMask = (isRoleRunning(1) ? 1 : 0) | (isRoleRunning(2) ? 2 : 0);
        tabValue.setText("RUNNING: " + Integer.bitCount(roleStateMask) + "/" + MAX_SLOTS);
        if (roleStateMask != lastRoleStateMask) {
            lastRoleStateMask = roleStateMask;
            if (accountList != null) renderAccounts();
        }
    }

    private void showMemory() {
        Runtime runtime = Runtime.getRuntime();
        float used = (runtime.totalMemory() - runtime.freeMemory()) / (1024f * 1024f);
        float max = runtime.maxMemory() / (1024f * 1024f);
        float ram = getAppRamMb();
        new AlertDialog.Builder(requireContext())
            .setTitle("Memory usage")
            .setMessage(String.format(Locale.US,
                "App RAM (all app processes): %.1f MB\\nMain Java heap: %.1f / %.0f MB\\n\\nHeap limits are still controlled by Android; per-account heap caps are not available in this build.",
                ram, used, max))
            .setPositiveButton(android.R.string.ok, null).show();
    }

    private void addAccount() {
        int available = -1;
        for (int slot = 1; slot <= MAX_SLOTS; slot++) {
            if (!accounts.getBoolean("enabled_" + slot, false)) { available = slot; break; }
        }
        if (available < 0) {
            Toast.makeText(requireContext(), "The current build supports two isolated account slots.", Toast.LENGTH_LONG).show();
            return;
        }
        final int slot = available;
        EditText input = new EditText(requireContext());
        input.setSingleLine(true);
        input.setHint("Account name");
        input.setText("Account " + slot);
        new AlertDialog.Builder(requireContext())
            .setTitle("Add account")
            .setView(input)
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton("Add", (dialog, which) -> {
                String name = input.getText().toString().trim();
                if (name.isEmpty()) name = "Account " + slot;
                accounts.edit().putString("name_" + slot, name)
                    .putBoolean("enabled_" + slot, true).apply();
                selectedSlot = slot;
                renderAccounts();
                updateMetrics();
            }).show();
    }

    private void deleteSelected() {
        if (selectedSlots.isEmpty()) {
            Toast.makeText(requireContext(), "Select an account first.", Toast.LENGTH_SHORT).show();
            return;
        }
        for (int slot : selectedSlots) {
            if (isRoleRunning(slot)) {
                Toast.makeText(requireContext(), "Close the selected role before deleting it.", Toast.LENGTH_LONG).show();
                return;
            }
        }
        new AlertDialog.Builder(requireContext())
            .setTitle("Delete selected accounts?")
            .setMessage("This removes the account entries from the manager. It does not delete installed games or their saved data.")
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton("Delete", (dialog, which) -> {
                SharedPreferences.Editor edit = accounts.edit();
                for (int slot : selectedSlots) {
                    edit.putBoolean("enabled_" + slot, false)
                        .remove("name_" + slot).remove("game_name_" + slot).remove("game_path_" + slot);
                }
                edit.apply();
                selectedSlots.clear();
                renderAccounts();
                updateMetrics();
            }).show();
    }

    private void openLibrary(int slot) {
        if (slot > 0 && isRoleRunning(slot)) {
            Toast.makeText(requireContext(), "This role is already running.", Toast.LENGTH_SHORT).show();
            return;
        }
        PreferenceManager.getDefaultSharedPreferences(requireContext()).edit()
            .putInt(PENDING_SLOT, slot).apply();
        if (getActivity() instanceof AppCompatActivity) {
            androidx.appcompat.app.ActionBar bar =
                ((AppCompatActivity) getActivity()).getSupportActionBar();
            if (bar != null) bar.show();
        }
        getParentFragmentManager().beginTransaction()
            .replace(R.id.container, AppsListFragment.newInstance(null))
            .addToBackStack("app-library").commit();
        if (slot > 0) {
            Toast.makeText(requireContext(),
                "Tap a game to assign it to Account " + slot + ". First-time setup keeps this isolated role.",
                Toast.LENGTH_LONG).show();
        }
    }

    private void launchAccount(int slot) {
        if (isRoleRunning(slot)) {
            Toast.makeText(requireContext(), "This account is already running.", Toast.LENGTH_SHORT).show();
            return;
        }
        String path = accounts.getString("game_path_" + slot, null);
        String name = accounts.getString("game_name_" + slot, null);
        if (path == null || name == null || !new java.io.File(path).exists()) {
            openLibrary(slot);
            return;
        }
        Config.startAppInRole(requireContext(), name, path, "role-" + slot, slot);
    }

    private void configureAccount(int slot) {
        if (isRoleRunning(slot)) {
            Toast.makeText(requireContext(), "Stop this role before changing its setup.", Toast.LENGTH_SHORT).show();
            return;
        }
        String path = accounts.getString("game_path_" + slot, null);
        String name = accounts.getString("game_name_" + slot, null);
        if (path == null || name == null || !new java.io.File(path).exists()) {
            openLibrary(slot);
            return;
        }
        Config.configureAppInRole(requireContext(), name, path, "role-" + slot, slot);
    }

    private void closeRole(int slot) {
        if (!isRoleRunning(slot)) {
            Toast.makeText(requireContext(), "This account is already closed.", Toast.LENGTH_SHORT).show();
            return;
        }
        Intent close = new Intent(RoleSlotActivity.ACTION_CLOSE_ROLE);
        close.setPackage(requireContext().getPackageName());
        close.putExtra(RoleSlotActivity.EXTRA_CLOSE_ROLE_ID, "role-" + slot);
        requireContext().sendBroadcast(close);
        Toast.makeText(requireContext(), "Close requested for Role " + slot + ".", Toast.LENGTH_SHORT).show();
        handler.postDelayed(() -> {
            renderAccounts();
            updateMetrics();
        }, 500L);
    }
}
''')

    main_activity = java / "ru/playsoftware/j2meloader/MainActivity.java"
    replace_once(main_activity,
        "\t\t\tAppsListFragment fragment = AppsListFragment.newInstance(uri);\n\t\t\tgetSupportFragmentManager().beginTransaction()\n\t\t\t\t\t.replace(R.id.container, fragment).commit();",
        "\t\t\tif (uri != null) {\n\t\t\t\tAppsListFragment fragment = AppsListFragment.newInstance(uri);\n\t\t\t\tgetSupportFragmentManager().beginTransaction().replace(R.id.container, fragment).commit();\n\t\t\t} else {\n\t\t\t\tgetSupportFragmentManager().beginTransaction()\n\t\t\t\t\t.replace(R.id.container, new AccountManagerFragment()).commit();\n\t\t\t}",
        "Show Account Manager as the launcher screen")

    replace_once(apps,
        "\t\tmenu.add(Menu.NONE, MENU_START_ROLE_1, Menu.NONE, R.string.action_start_role_1);\n\t\tmenu.add(Menu.NONE, MENU_START_ROLE_2, Menu.NONE, R.string.action_start_role_2);",
        "\t\tint pendingSlot = PreferenceManager.getDefaultSharedPreferences(requireContext()).getInt(\"ko.pending_role_slot\", 0);\n\t\tif (pendingSlot == 1) menu.add(Menu.NONE, MENU_START_ROLE_1, Menu.NONE, R.string.action_start_role_1);\n\t\telse if (pendingSlot == 2) menu.add(Menu.NONE, MENU_START_ROLE_2, Menu.NONE, R.string.action_start_role_2);\n\t\telse {\n\t\t\tmenu.add(Menu.NONE, MENU_START_ROLE_1, Menu.NONE, R.string.action_start_role_1);\n\t\t\tmenu.add(Menu.NONE, MENU_START_ROLE_2, Menu.NONE, R.string.action_start_role_2);\n\t\t}",
        "Show the requested account role action")
    replace_once(apps,
        "\t\t} else if (itemId == MENU_START_ROLE_1 || itemId == MENU_START_ROLE_2) {\n\t\t\tint slot = itemId == MENU_START_ROLE_1 ? 1 : 2;",
        "\t\t} else if (itemId == MENU_START_ROLE_1 || itemId == MENU_START_ROLE_2) {\n\t\t\tPreferenceManager.getDefaultSharedPreferences(requireContext()).edit().remove(\"ko.pending_role_slot\").apply();\n\t\t\tint slot = itemId == MENU_START_ROLE_1 ? 1 : 2;",
        "Clear the pending account role selection")


    print("PASS: two isolated Android process slots, role-specific storage, and a custom two-tab Session Hub with persistent game assignments and role-aware launch/stop flow.")
    print("INCOMPLETE: more than two slots, per-account proxy/network routing and emulator profiles, user-configured macro tooling, low-RAM/thermal governor, and real-device validation.")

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
