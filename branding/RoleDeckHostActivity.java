package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.os.Build;
import android.os.Debug;
import android.os.PowerManager;
import android.widget.Toast;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;

import android.os.Bundle;

import androidx.annotation.Nullable;

import java.io.File;
import java.io.IOException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import javax.microedition.shell.MicroActivity;

import ru.playsoftware.j2meloader.MainActivity;
import ru.playsoftware.j2meloader.config.Config;
import ru.playsoftware.j2meloader.config.ProfileModel;
import ru.playsoftware.j2meloader.config.ProfilesManager;
import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge.LaunchSpec;

/**
 * Default-process RoleDeck host Activity.
 *
 * Legacy MicroActivity remains in the isolated :midlet process. This separate
 * manifest component has no process override and inherits the application's
 * default process. It owns the worker controller but does not start MIDlets.
 */
public final class RoleDeckHostActivity extends MicroActivity {
    public static final String EXTRA_PROFILE_ID = "roledeck.host.profile_id";
    public static final String EXTRA_GAME_DIRECTORY = "roledeck.host.game_directory";
    public static final String EXTRA_GAME_TITLE = "roledeck.host.game_title";
    private static final String EXTRA_NETWORK_MODE = "roledeck.host.network_mode";
    private static final String EXTRA_PROXY_HOST = "roledeck.host.proxy_host";
    private static final String EXTRA_PROXY_PORT = "roledeck.host.proxy_port";
    private static final String EXTRA_MAX_FPS = "roledeck.host.max_fps";
    private static final String EXTRA_BACKGROUND_ALLOWED = "roledeck.host.background_allowed";
    private static final String EXTRA_MIDLET_CLASS = "roledeck.host.midlet_class";
    private static final String EXTRA_PREPARE_ONLY = "roledeck.host.prepare_only";
    private static final String EXTRA_STOP_PROFILE_ID = "roledeck.host.stop_profile_id";
    private static final String EXTRA_STOP_ALL_PROFILES = "roledeck.host.stop_all_profiles";

    private static final String SESSION_PREFS = "roledeck_cleanroom_tabs_v1";
    private static final String SESSION_TABS_KEY = "tabs";
    private static final String SESSION_SELECTED_KEY = "selected";
    private static final int MAX_LIVE_WORKERS = 8;
    private static final long DEFAULT_WORKER_PSS_KB = 128L * 1024L;
    private static final Set<String> LIVE_PROFILE_IDS = ConcurrentHashMap.newKeySet();

    private static final String FACTORY_CLASS =
        "javax.microedition.shell.RoleDeckMidletWorkerFactory";
    private static final int INK = Color.rgb(15, 23, 42);
    private static final int ACCENT = Color.rgb(45, 212, 191);
    private static final int MUTED = Color.rgb(148, 163, 184);

    private SessionWorkerHostController controller;
    private TextView statusView;
    private TextView stopButton;
    private TextView hostTitleView;
    private HorizontalScrollView sessionTabScroll;
    private LinearLayout sessionTabRow;
    private String currentProfileId;
    private String currentGameDirectory;
    private String currentGameTitle;
    private String currentNetworkMode = "DIRECT";
    private String currentProxyHost = "";
    private int currentProxyPort;
    private int currentMaxFps;
    private boolean currentBackgroundAllowed;

    public static Intent createHostIntent(Context context) {
        Intent intent = new Intent(context, RoleDeckHostActivity.class);
        intent.putExtra(MicroActivity.EXTRA_ROLEDECK_HOST_MODE, true);
        return intent;
    }

    public static Intent createSessionIntent(
            Context context, String profileId, String gameTitle, String gameDirectory) {
        return createSessionIntent(
            context, profileId, gameTitle, gameDirectory, "DIRECT", "", 0, 0, false);
    }

    public static Intent createSessionIntent(
            Context context, String profileId, String gameTitle, String gameDirectory,
            String networkMode, String proxyHost, int proxyPort,
            int maxFps, boolean backgroundAllowed) {
        Intent intent = createHostIntent(context);
        intent.putExtra(EXTRA_PROFILE_ID, profileId);
        intent.putExtra(EXTRA_GAME_TITLE, gameTitle);
        intent.putExtra(EXTRA_GAME_DIRECTORY, gameDirectory);
        intent.putExtra(EXTRA_NETWORK_MODE, networkMode);
        intent.putExtra(EXTRA_PROXY_HOST, proxyHost);
        intent.putExtra(EXTRA_PROXY_PORT, proxyPort);
        intent.putExtra(EXTRA_MAX_FPS, maxFps);
        intent.putExtra(EXTRA_BACKGROUND_ALLOWED, backgroundAllowed);
        intent.addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return intent;
    }

    public static int liveWorkerCount() {
        return LIVE_PROFILE_IDS.size();
    }

    public static boolean isProfileLive(String profileId) {
        return profileId != null && LIVE_PROFILE_IDS.contains(profileId);
    }

    /**
     * Merge the authoritative Manager profile list into the host's lightweight
     * tab metadata. Existing worker state, network options and selection are
     * retained for matching IDs; deleted IDs are not resurrected.
     */
    public static void syncSavedProfiles(Context context) {
        if (context == null) return;
        SharedPreferences preferences = context.getSharedPreferences(
            SESSION_PREFS, Context.MODE_PRIVATE);
        JSONArray oldTabs;
        try {
            oldTabs = new JSONArray(preferences.getString(SESSION_TABS_KEY, "[]"));
        } catch (JSONException failure) {
            oldTabs = new JSONArray();
        }

        Map<String, JSONObject> existing = new HashMap<>();
        for (int i = 0; i < oldTabs.length(); i++) {
            JSONObject item = oldTabs.optJSONObject(i);
            if (item == null) continue;
            String id = item.optString("id", "");
            if (!id.isEmpty()) existing.put(id, item);
        }

        JSONArray updated = new JSONArray();
        String firstId = "";
        try {
            for (SessionAccountStore.Profile profile : SessionAccountStore.list(context)) {
                if (profile == null || profile.id == null || profile.id.trim().isEmpty()) continue;
                String id = profile.id;
                if (firstId.isEmpty()) firstId = id;

                JSONObject item = existing.remove(id);
                if (item == null) item = new JSONObject();
                item.put("id", id);
                item.put("name", profile.name == null ? "Profile" : profile.name);
                if (profile.hasGame() && profile.gamePath != null
                        && !profile.gamePath.trim().isEmpty()) {
                    item.put("gamePath", profile.gamePath);
                    item.put("gameTitle", profile.gameName == null ? "Java Game" : profile.gameName);
                } else {
                    item.remove("gamePath");
                    item.remove("gameTitle");
                }
                if (!item.has("networkMode")) item.put("networkMode", "DIRECT");
                if (!item.has("proxyHost")) item.put("proxyHost", "");
                if (!item.has("proxyPort")) item.put("proxyPort", 0);
                if (!item.has("maxFps")) item.put("maxFps", 0);
                if (!item.has("backgroundAllowed")) item.put("backgroundAllowed", false);
                if (!item.has("state")) item.put("state", "ASSIGNED");
                updated.put(item);
            }
        } catch (JSONException failure) {
            throw new IllegalStateException("Unable to synchronize saved Profile tabs", failure);
        }

        String selected = preferences.getString(SESSION_SELECTED_KEY, "");
        boolean selectionExists = false;
        for (int i = 0; i < updated.length(); i++) {
            JSONObject item = updated.optJSONObject(i);
            if (item != null && selected.equals(item.optString("id", ""))) {
                selectionExists = true;
                break;
            }
        }
        if (!selectionExists) selected = firstId;
        preferences.edit()
            .putString(SESSION_TABS_KEY, updated.toString())
            .putString(SESSION_SELECTED_KEY, selected)
            .commit();
    }

    /** Open a Profile in the shared worker host, preserving an older live RoleSlot. */
    public static boolean openProfile(Context context, String profileId) {
        if (context == null || profileId == null || profileId.trim().isEmpty()) return false;
        SessionAccountStore.Profile profile = SessionAccountStore.get(context, profileId);
        if (profile == null) {
            Toast.makeText(context, "This saved Profile is no longer available.",
                Toast.LENGTH_SHORT).show();
            return false;
        }
        if (!profile.hasGame() || profile.gamePath == null
                || !new File(profile.gamePath).isDirectory()) {
            Toast.makeText(context, "Assign a game to this Profile before launching it.",
                Toast.LENGTH_LONG).show();
            return false;
        }

        // A live legacy RoleSlot must not be duplicated into the shared worker
        // host. Keep returning to that process until the user explicitly stops it.
        if (!isProfileLive(profile.id)
                && SessionLaunchManager.isProfileRunning(context, profile)) {
            SessionLaunchManager.openProfile(context, profile.id);
            return true;
        }

        syncSavedProfiles(context);
        Intent intent = createSessionIntent(
            context, profile.id, profile.gameName, profile.gamePath);
        if (!(context instanceof android.app.Activity)) {
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        }
        context.startActivity(intent);
        return true;
    }

    public static boolean isProfileRunning(
            Context context, SessionAccountStore.Profile profile) {
        if (profile == null) return false;
        return isProfileLive(profile.id)
            || SessionLaunchManager.isProfileRunning(context, profile);
    }

    public static int runningCount(Context context) {
        return liveWorkerCount() + SessionLaunchManager.runningCount(context);
    }

    /** Stop a worker in the host process or stop an older RoleSlot lane. */
    public static void stopProfile(Context context, String profileId) {
        if (context == null || profileId == null || profileId.trim().isEmpty()) return;
        if (isProfileLive(profileId)) {
            Intent intent = createStopSessionIntent(context, profileId);
            if (!(context instanceof android.app.Activity)) {
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            }
            context.startActivity(intent);
            return;
        }
        SessionLaunchManager.stopProfile(context, profileId);
    }

    /** Stop every shared-host worker plus any still-running legacy RoleSlot lanes. */
    public static void stopAllProfiles(
            Context context, List<SessionAccountStore.Profile> profiles) {
        if (context == null) return;
        if (liveWorkerCount() > 0) {
            Intent intent = createStopAllSessionIntent(context);
            if (!(context instanceof android.app.Activity)) {
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            }
            context.startActivity(intent);
        }
        if (profiles != null) {
            for (SessionAccountStore.Profile profile : profiles) {
                if (profile != null
                        && SessionLaunchManager.isProfileRunning(context, profile)) {
                    SessionLaunchManager.stopProfile(context, profile.id);
                }
            }
        }
    }

    public static Intent createStopSessionIntent(Context context, String profileId) {
        if (profileId == null || profileId.trim().isEmpty()) {
            throw new IllegalArgumentException("profileId is empty");
        }
        Intent intent = createHostIntent(context);
        intent.putExtra(EXTRA_STOP_PROFILE_ID, profileId);
        intent.addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return intent;
    }

    public static Intent createStopAllSessionIntent(Context context) {
        Intent intent = createHostIntent(context);
        intent.putExtra(EXTRA_STOP_ALL_PROFILES, true);
        intent.addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return intent;
    }

    SessionWorkerHostController controllerForIntegrationTests() {
        return controller;
    }

    int hostProcessIdForIntegrationTests() {
        return android.os.Process.myPid();
    }

    @Override
    public void onCreate(@Nullable Bundle savedInstanceState) {
        Intent hostIntent = getIntent();
        if (hostIntent == null) hostIntent = new Intent();
        hostIntent.putExtra(MicroActivity.EXTRA_ROLEDECK_HOST_MODE, true);
        setIntent(hostIntent);

        super.onCreate(savedInstanceState);

        controller = installWorkerHostController(new SessionWorkerManager());
        renderHostLanding();
        // A restored Activity must never replay an old Start intent after process
        // death. The Manager explicitly resumes the selected Profile.
        if (savedInstanceState == null) {
            processStopRequest(hostIntent);
            processSessionRequest(hostIntent);
            processExplicitPrepareRequest(hostIntent);
            clearOneShotRequestExtras();
        } else {
            statusView.setText("Session host restored. Select Resume from the Session Hub to start a game.");
        }
    }

    private void renderHostLanding() {
        if (binding == null || binding.displayableContainer == null || binding.midletFrame == null) {
            throw new IllegalStateException("RoleDeck worker host layout is unavailable");
        }
        binding.displayableContainer.removeAllViews();

        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(14), dp(10), dp(14), dp(10));
        panel.setBackgroundColor(0xE60F172A);

        hostTitleView = new TextView(this);
        hostTitleView.setText("PROFILE GAME");
        hostTitleView.setTextColor(Color.WHITE);
        hostTitleView.setTextSize(13);
        hostTitleView.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        hostTitleView.setGravity(Gravity.CENTER);

        statusView = new TextView(this);
        statusView.setText(
            "Profile runtime ready.\n"
            + "Use the Profile tabs to switch between assigned games.");
        statusView.setTextColor(MUTED);
        statusView.setTextSize(14);
        statusView.setGravity(Gravity.CENTER);
        statusView.setPadding(0, dp(14), 0, dp(20));

        stopButton = new TextView(this);
        stopButton.setText("STOP THIS PROFILE");
        stopButton.setTextColor(Color.WHITE);
        stopButton.setTextSize(11);
        stopButton.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        stopButton.setGravity(Gravity.CENTER);
        stopButton.setPadding(dp(18), dp(13), dp(18), dp(13));
        stopButton.setBackground(roundBackground(0xFFB91C1C, 12));
        stopButton.setVisibility(View.GONE);
        stopButton.setOnClickListener(v -> stopCurrentWorker());

        panel.addView(hostTitleView, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        panel.addView(statusView, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams stopParams = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        stopParams.topMargin = dp(12);
        panel.addView(stopButton, stopParams);
        FrameLayout.LayoutParams panelParams = new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT,
            Gravity.BOTTOM);
        binding.midletFrame.addView(panel, panelParams);
        createSessionTabRail();

        if (getSupportActionBar() != null) {
            getSupportActionBar().setTitle("RoleDeck Profile");
        }
    }

    /**
     * Resolve the assigned game to immutable worker launch inputs. This does
     * not create a ClassLoader or start a MIDlet; the later Launch action must
     * still pass the admission and device-validation gates.
     */
    public LaunchSpec prepareWorkerLaunch(
            String profileId, File convertedGameDirectory, String mainClassName)
            throws IOException {
        if (controller == null) {
            throw new IllegalStateException("worker controller is not installed");
        }
        if (mainClassName == null || mainClassName.trim().isEmpty()) {
            throw new IllegalArgumentException("select a MIDlet class before preparing the worker");
        }
        SessionWorkerProfilePaths paths = SessionWorkerProfilePaths.resolve(
            profileId, new File(Config.getEmulatorDir()), convertedGameDirectory);
        return prepareWorkerLaunch(paths, mainClassName.trim(), null);
    }

    private LaunchSpec prepareWorkerLaunch(
            SessionWorkerProfilePaths paths,
            String mainClassName,
            File workerNativeLibraryDirectory) throws IOException {
        if (mainClassName == null || mainClassName.trim().isEmpty()) {
            throw new IllegalArgumentException("select a MIDlet class before preparing the worker");
        }
        File optimizedDirectory = paths.optimizedDirectory(getCodeCacheDir());
        seedSessionConfig(paths);
        String nativePath = workerNativeLibraryDirectory == null
            ? null : workerNativeLibraryDirectory.getAbsolutePath();
        return paths.launchSpec(
            FACTORY_CLASS,
            mainClassName.trim(),
            optimizedDirectory,
            nativePath);
    }

    /**
     * Seed a Profile's private game settings from existing game configuration,
     * or create safe defaults for a newly imported game. Existing Profile files
     * are never overwritten.
     */
    private void seedSessionConfig(SessionWorkerProfilePaths paths) throws IOException {
        File targetDirectory = new File(paths.runtimeContext().appConfigDir());
        File targetConfig = new File(targetDirectory, Config.MIDLET_CONFIG_FILE);
        if (targetConfig.isFile()) return;

        // Never overwrite or partially replace a Profile's existing settings.
        File[] existingSessionFiles = targetDirectory.listFiles();
        if (existingSessionFiles != null && existingSessionFiles.length > 0) {
            throw new IOException(
                "Profile settings are incomplete. Refusing to overwrite existing Profile files.");
        }
        if (!targetDirectory.isDirectory() && !targetDirectory.mkdirs()) {
            throw new IOException("Unable to create this Profile's private game settings folder.");
        }

        // Reuse a saved game configuration when one exists. A newly imported
        // game may not have a previous Profile config, so create a default
        // config inside this Profile's own directory rather than blocking launch.
        File sharedDirectory = new File(
            new File(Config.getConfigsDir()), paths.gameDirectory().getName());
        File sharedConfig = new File(sharedDirectory, Config.MIDLET_CONFIG_FILE);
        if (sharedConfig.isFile()) {
            ru.playsoftware.j2meloader.util.FileUtils.copyFiles(
                sharedDirectory, targetDirectory, null);
        } else {
            ProfileModel defaults = new ProfileModel(targetDirectory);
            if (!ProfilesManager.saveConfig(defaults)) {
                throw new IOException("Default Profile game settings could not be created.");
            }
        }
        if (!targetConfig.isFile()) {
            throw new IOException("Profile game settings could not be initialized.");
        }
    }

    private SessionWorkerProfilePaths resolvePaths(String profileId, String gameDirectory)
            throws IOException {
        return SessionWorkerProfilePaths.resolve(
            profileId, new File(Config.getEmulatorDir()), new File(gameDirectory),
            currentNetworkMode, currentProxyHost, currentProxyPort,
            currentMaxFps, currentBackgroundAllowed);
    }

    private File createWorkerNativeLibraryDirectory(
            SessionWorkerProfilePaths paths, String workerInstanceId) throws IOException {
        return SessionNativeLibraryStore.prepare(
            this, getCodeCacheDir(), paths.profileId(), workerInstanceId);
    }

    private SessionWorkerClassLoader createWorkerLoader(
            SessionWorkerProfilePaths paths, String workerInstanceId) throws IOException {
        return createWorkerLoader(
            paths, createWorkerNativeLibraryDirectory(paths, workerInstanceId));
    }

    private SessionWorkerClassLoader createWorkerLoader(
            SessionWorkerProfilePaths paths, File workerNativeDirectory) throws IOException {
        File optimizedDirectory = paths.optimizedDirectory(getCodeCacheDir());
        return SessionWorkerClassLoader.forProfile(
            this, paths.gameDexFile(), optimizedDirectory,
            workerNativeDirectory, getClassLoader(), paths.profileId());
    }

    private String[] inspectMidlets(
            SessionWorkerClassLoader workerLoader, SessionWorkerProfilePaths paths)
            throws Exception {
        Class<?> factory = Class.forName(FACTORY_CLASS, true, workerLoader);
        Method method = factory.getMethod(
            "listMidlets",
            String.class,
            Context.class,
            SessionRuntimeContext.class);
        Object result = method.invoke(
            null,
            paths.gameDirectory().getAbsolutePath(),
            this,
            paths.runtimeContext());
        return (String[]) result;
    }

    private void processSessionRequest(Intent intent) {
        if (intent == null) return;
        String profileId = intent.getStringExtra(EXTRA_PROFILE_ID);
        String gameDirectory = intent.getStringExtra(EXTRA_GAME_DIRECTORY);
        String gameTitle = intent.getStringExtra(EXTRA_GAME_TITLE);
        if (profileId == null || profileId.trim().isEmpty()
                || gameDirectory == null || gameDirectory.trim().isEmpty()) return;

        currentProfileId = profileId;
        currentGameDirectory = gameDirectory;
        currentGameTitle = gameTitle == null ? "Java Game" : gameTitle;
        currentNetworkMode = intent.getStringExtra(EXTRA_NETWORK_MODE);
        if (currentNetworkMode == null) currentNetworkMode = "DIRECT";
        currentProxyHost = intent.getStringExtra(EXTRA_PROXY_HOST);
        if (currentProxyHost == null) currentProxyHost = "";
        currentProxyPort = intent.getIntExtra(EXTRA_PROXY_PORT, 0);
        currentMaxFps = intent.getIntExtra(EXTRA_MAX_FPS, 0);
        currentBackgroundAllowed = intent.getBooleanExtra(EXTRA_BACKGROUND_ALLOWED, false);

        if (controller.containsWorker(profileId)) {
            controller.select(profileId);
            persistSelectedSession(profileId);
            showRunningSession(profileId);
            refreshSessionTabRail();
            return;
        }

        try {
            SessionWorkerProfilePaths paths = resolvePaths(profileId, gameDirectory);
            String inspectionInstanceId = UUID.randomUUID().toString();
            SessionWorkerClassLoader inspectionLoader = createWorkerLoader(
                paths, inspectionInstanceId);
            String[] midlets = inspectMidlets(inspectionLoader, paths);
            if (midlets.length == 0 || midlets.length % 2 != 0) {
                throw new IllegalStateException("the assigned game has no readable MIDlet entries");
            }
            showMidletChooser(profileId, gameDirectory, gameTitle, midlets);
        } catch (Exception failure) {
            statusView.setText("Unable to inspect " + currentGameTitle + ": "
                + failure.getMessage());
        }
        refreshSessionTabRail();
    }


    /**
     * Horizontal NRO-style Session rail. Selecting a live tab changes only
     * render/input focus inside the existing host Activity; it never starts
     * another Android Activity or creates a replacement worker.
     */
    private void createSessionTabRail() {
        sessionTabScroll = new HorizontalScrollView(this);
        sessionTabScroll.setHorizontalScrollBarEnabled(false);
        sessionTabScroll.setFillViewport(false);
        sessionTabScroll.setClipToPadding(false);
        sessionTabScroll.setPadding(dp(8), dp(7), dp(8), dp(7));
        sessionTabScroll.setBackgroundColor(0xB80F172A);
        sessionTabScroll.setElevation(dp(4));

        sessionTabRow = new LinearLayout(this);
        sessionTabRow.setOrientation(LinearLayout.HORIZONTAL);
        sessionTabRow.setGravity(Gravity.CENTER_VERTICAL);
        sessionTabRow.setClipChildren(false);
        sessionTabRow.setClipToPadding(false);
        sessionTabScroll.addView(sessionTabRow, new HorizontalScrollView.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        FrameLayout.LayoutParams railParams = new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT,
            Gravity.TOP);
        railParams.topMargin = dp(8);
        binding.midletFrame.addView(sessionTabScroll, railParams);
        refreshSessionTabRail();
    }

    private JSONArray readSavedSessions() {
        String raw = getSharedPreferences(SESSION_PREFS, MODE_PRIVATE)
            .getString(SESSION_TABS_KEY, "[]");
        try {
            return new JSONArray(raw);
        } catch (JSONException failure) {
            return new JSONArray();
        }
    }

    private JSONObject findSavedSession(String profileId) {
        if (profileId == null) return null;
        JSONArray sessions = readSavedSessions();
        for (int i = 0; i < sessions.length(); i++) {
            JSONObject item = sessions.optJSONObject(i);
            if (item != null && profileId.equals(item.optString("id", ""))) return item;
        }
        return null;
    }

    private void persistSelectedSession(String profileId) {
        getSharedPreferences(SESSION_PREFS, MODE_PRIVATE).edit()
            .putString(SESSION_SELECTED_KEY, profileId == null ? "" : profileId)
            .apply();
    }

    private void refreshSessionTabRail() {
        if (sessionTabRow == null) return;
        sessionTabRow.removeAllViews();

        TextView managerTab = new TextView(this);
        managerTab.setText("MANAGER");
        managerTab.setTextColor(Color.WHITE);
        managerTab.setTextSize(11);
        managerTab.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        managerTab.setGravity(Gravity.CENTER);
        managerTab.setSingleLine(true);
        managerTab.setPadding(dp(14), dp(9), dp(14), dp(9));
        managerTab.setBackground(roundBackground(0xFF263748, 10));
        LinearLayout.LayoutParams managerParams = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(38));
        managerParams.setMarginEnd(dp(7));
        sessionTabRow.addView(managerTab, managerParams);
        managerTab.setContentDescription("Open RoleDeck Manager and Multi-Role Deck");
        managerTab.setOnClickListener(v -> returnToManager());

        JSONArray sessions = readSavedSessions();
        String savedSelection = getSharedPreferences(SESSION_PREFS, MODE_PRIVATE)
            .getString(SESSION_SELECTED_KEY, "");
        String focusedId = controller == null ? null : controller.activeProfileId();
        String selectedId = focusedId == null ? savedSelection : focusedId;
        TextView selectedTab = null;

        for (int i = 0; i < sessions.length(); i++) {
            JSONObject session = sessions.optJSONObject(i);
            if (session == null) continue;
            String id = session.optString("id", "");
            if (id.isEmpty()) continue;

            String name = profileLabel(session.optString("name", ""), i + 1);
            boolean loaded = controller != null && controller.containsWorker(id);
            boolean active = id.equals(selectedId);
            TextView tab = new TextView(this);
            tab.setText((loaded ? "● " : "") + name);
            tab.setTextColor(active ? INK : Color.WHITE);
            tab.setTextSize(11);
            tab.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            tab.setGravity(Gravity.CENTER);
            tab.setSingleLine(true);
            tab.setPadding(dp(14), dp(9), dp(14), dp(9));
            tab.setBackground(roundBackground(
                active ? ACCENT : (loaded ? 0xFF1D4D50 : 0xFF263748), 10));
            tab.setContentDescription("Switch to " + name);
            LinearLayout.LayoutParams tabParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(38));
            tabParams.setMarginEnd(dp(7));
            sessionTabRow.addView(tab, tabParams);
            tab.setOnClickListener(v -> openSavedSession(id));
            if (active) selectedTab = tab;
        }

        if (selectedTab != null) {
            TextView target = selectedTab;
            sessionTabScroll.post(() -> sessionTabScroll.smoothScrollTo(
                Math.max(0, target.getLeft() - dp(18)), 0));
        }
    }

    private static String profileLabel(String storedName, int index) {
        if (storedName == null || storedName.trim().isEmpty()) return "Profile " + index;
        String value = storedName.trim();
        if (value.matches("(?i)^session\\s+\\d+$")) {
            return "Profile " + value.replaceFirst("(?i)^session\\s+", "");
        }
        if ("Session".equalsIgnoreCase(value)) return "Profile " + index;
        return value;
    }

    private void openSavedSession(String profileId) {
        JSONObject session = findSavedSession(profileId);
        if (session == null) {
            statusView.setText("This saved Profile is no longer available.");
            refreshSessionTabRail();
            return;
        }

        currentProfileId = profileId;
        currentGameDirectory = session.optString("gamePath", "");
        currentGameTitle = session.optString("gameTitle", "Java Game");
        currentNetworkMode = session.optString("networkMode", "DIRECT");
        currentProxyHost = session.optString("proxyHost", "");
        currentProxyPort = session.optInt("proxyPort", 0);
        currentMaxFps = session.optInt("maxFps", 0);
        currentBackgroundAllowed = session.optBoolean("backgroundAllowed", false);
        persistSelectedSession(profileId);

        if (controller != null && controller.containsWorker(profileId)) {
            // The worker remains registered in the same host process. Only its
            // selected render surface and input focus change here.
            controller.select(profileId);
            showRunningSession(profileId);
            refreshSessionTabRail();
            return;
        }

        if (currentGameDirectory == null || currentGameDirectory.trim().isEmpty()) {
            statusView.setText(session.optString("name", "Session")
                + " has no game assigned. Open Manager to assign one.");
            showStopButton(false);
            refreshSessionTabRail();
            return;
        }

        processSessionRequest(createSessionIntent(
            this, profileId, currentGameTitle, currentGameDirectory,
            currentNetworkMode, currentProxyHost, currentProxyPort,
            currentMaxFps, currentBackgroundAllowed));
        refreshSessionTabRail();
    }

    private void clearOneShotRequestExtras() {
        Intent current = getIntent();
        if (current == null) return;
        Intent safe = new Intent(current);
        safe.removeExtra(EXTRA_PROFILE_ID);
        safe.removeExtra(EXTRA_GAME_DIRECTORY);
        safe.removeExtra(EXTRA_GAME_TITLE);
        safe.removeExtra(EXTRA_NETWORK_MODE);
        safe.removeExtra(EXTRA_PROXY_HOST);
        safe.removeExtra(EXTRA_PROXY_PORT);
        safe.removeExtra(EXTRA_MAX_FPS);
        safe.removeExtra(EXTRA_BACKGROUND_ALLOWED);
        safe.removeExtra(EXTRA_MIDLET_CLASS);
        safe.removeExtra(EXTRA_PREPARE_ONLY);
        safe.removeExtra(EXTRA_STOP_PROFILE_ID);
        setIntent(safe);
    }

    private void showMidletChooser(
            String profileId, String gameDirectory, String gameTitle, String[] midlets) {
        int count = midlets.length / 2;
        CharSequence[] labels = new CharSequence[count];
        for (int i = 0; i < count; i++) {
            String title = midlets[i * 2 + 1];
            String className = midlets[i * 2];
            labels[i] = title + "  (" + className + ")";
        }
        if (count == 1) {
            startWorker(profileId, gameDirectory, gameTitle, midlets[0]);
            return;
        }
        new AlertDialog.Builder(this)
            .setTitle("Choose a MIDlet")
            .setItems(labels, (dialog, which) ->
                startWorker(profileId, gameDirectory, gameTitle, midlets[which * 2]))
            .setNegativeButton("Cancel", null)
            .show();
    }

    private void startWorker(
            String profileId, String gameDirectory, String gameTitle, String mainClassName) {
        try {
            SessionWorkerAdmissionPolicy.Decision decision = evaluateAdmission();
            if (!decision.allowed()) {
                statusView.setText("Cannot start another session: " + decision.reason()
                    + ". Current live worker limit: " + decision.activeLimit());
                return;
            }

            SessionWorkerProfilePaths paths = resolvePaths(profileId, gameDirectory);
            seedSessionConfig(paths);
            SessionWorkerRecoveryStore.markStarting(this, profileId);
            String workerInstanceId = UUID.randomUUID().toString();
            File workerNativeDirectory = createWorkerNativeLibraryDirectory(paths, workerInstanceId);
            LaunchSpec spec = prepareWorkerLaunch(paths, mainClassName, workerNativeDirectory);
            SessionWorkerClassLoader workerLoader = createWorkerLoader(paths, workerNativeDirectory);
            LIVE_PROFILE_IDS.add(profileId);
            try {
                controller.createAndRegisterWorker(workerLoader, spec);
                controller.select(profileId);
                SessionWorkerRecoveryStore.markRunning(this, profileId);
                persistSelectedSession(profileId);
                RoleDeckKeepAliveService.ensureStarted(this);
                showRunningSession(profileId);
                refreshSessionTabRail();
            } catch (Exception failure) {
                SessionWorkerRecoveryStore.markFailed(this, profileId, failure.getMessage());
                if (controller.containsWorker(profileId)) {
                    try {
                        controller.stop(profileId);
                    } catch (RuntimeException cleanupFailure) {
                        failure.addSuppressed(cleanupFailure);
                    }
                }
                if (!controller.containsWorker(profileId)) {
                    LIVE_PROFILE_IDS.remove(profileId);
                }
                throw failure;
            }
        } catch (Exception failure) {
            SessionWorkerRecoveryStore.markFailed(this, profileId, failure.getMessage());
            statusView.setText("Unable to start Profile " + profileId + " (" + gameTitle + "): "
                + failure.getClass().getSimpleName() + ": " + failure.getMessage());
        }
        refreshSessionTabRail();
    }

    private SessionWorkerAdmissionPolicy.Decision evaluateAdmission() {
        ActivityManager manager = getSystemService(ActivityManager.class);
        ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
        if (manager != null) manager.getMemoryInfo(memory);

        boolean lowRam = manager != null && manager.isLowRamDevice();
        int thermal = 0;
        PowerManager power = getSystemService(PowerManager.class);
        if (power != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            try {
                thermal = power.getCurrentThermalStatus();
            } catch (RuntimeException ignored) {
                thermal = 0;
            }
        }

        int activeWorkers = controller.workerCount();
        long pssKb = Debug.getPss();
        long averagePss = activeWorkers == 0
            ? DEFAULT_WORKER_PSS_KB
            : Math.max(DEFAULT_WORKER_PSS_KB, pssKb / activeWorkers);

        return SessionWorkerAdmissionPolicy.evaluate(
            memory.totalMem,
            memory.availMem,
            memory.lowMemory,
            lowRam,
            MAX_LIVE_WORKERS,
            activeWorkers,
            averagePss,
            thermal);
    }

    private void showRunningSession(String profileId) {
        hostTitleView.setText("PROFILE GAME");
        statusView.setText((currentGameTitle == null ? "Java Game" : currentGameTitle)
            + "\\nProfile: " + profileId);
        showStopButton(true);
        persistSelectedSession(profileId);
        refreshSessionTabRail();
    }

    private void showStopButton(boolean visible) {
        if (stopButton != null) stopButton.setVisibility(visible ? View.VISIBLE : View.GONE);
    }

    private void stopCurrentWorker() {
        if (controller == null || currentProfileId == null) return;
        try {
            stopProfileWorker(currentProfileId);
            statusView.setText("Profile " + currentProfileId + " stopped.");
            hostTitleView.setText("PROFILE STOPPED");
            showStopButton(false);
            refreshSessionTabRail();
        } catch (RuntimeException failure) {
            SessionWorkerRecoveryStore.markFailed(this, currentProfileId, failure.getMessage());
            statusView.setText("Unable to stop Profile: " + failure.getMessage());
        }
    }

    private void processStopRequest(Intent intent) {
        if (intent == null) return;
        if (intent.getBooleanExtra(EXTRA_STOP_ALL_PROFILES, false)) {
            List<SessionWorkerManager.Snapshot> workers =
                controller == null ? new ArrayList<>() : controller.snapshot();
            int stopped = 0;
            for (SessionWorkerManager.Snapshot worker : workers) {
                if (worker == null || worker.profileId == null) continue;
                try {
                    stopProfileWorker(worker.profileId);
                    stopped++;
                } catch (RuntimeException failure) {
                    SessionWorkerRecoveryStore.markFailed(
                        this, worker.profileId, failure.getMessage());
                }
            }
            statusView.setText("Stopped " + stopped + " shared worker session(s).");
            showStopButton(false);
            refreshSessionTabRail();
            returnToManager();
            return;
        }

        String profileId = intent.getStringExtra(EXTRA_STOP_PROFILE_ID);
        if (profileId == null || profileId.trim().isEmpty()) return;
        currentProfileId = profileId;
        try {
            stopProfileWorker(profileId);
            statusView.setText("Profile " + profileId + " stopped.");
            showStopButton(false);
        } catch (RuntimeException failure) {
            SessionWorkerRecoveryStore.markFailed(this, profileId, failure.getMessage());
            statusView.setText("Unable to stop Profile " + profileId + ": " + failure.getMessage());
        }
        refreshSessionTabRail();
        returnToManager();
    }

    private void stopProfileWorker(String profileId) {
        SessionWorkerRecoveryStore.markStopping(this, profileId);
        if (controller != null && controller.containsWorker(profileId)) {
            controller.stop(profileId);
        }
        LIVE_PROFILE_IDS.remove(profileId);
        SessionWorkerRecoveryStore.markStopped(this, profileId);
        RoleDeckKeepAliveService.refresh(this);
    }

    @Override
    public void onWorkerDestroyed(String profileId) {
        LIVE_PROFILE_IDS.remove(profileId);
        super.onWorkerDestroyed(profileId);
        if (profileId.equals(currentProfileId) && statusView != null) {
            statusView.setText("Session stopped: " + profileId);
            showStopButton(false);
        }
        refreshSessionTabRail();
    }

    private void processExplicitPrepareRequest(Intent intent) {
        if (intent == null || !intent.getBooleanExtra(EXTRA_PREPARE_ONLY, false)) return;
        String profileId = intent.getStringExtra(EXTRA_PROFILE_ID);
        String gameDirectory = intent.getStringExtra(EXTRA_GAME_DIRECTORY);
        String midletClass = intent.getStringExtra(EXTRA_MIDLET_CLASS);
        try {
            LaunchSpec spec = prepareWorkerLaunch(
                profileId, gameDirectory == null ? null : new File(gameDirectory), midletClass);
            statusView.setText(
                "Worker launch data validated for " + spec.profileId()
                + ".\nThe worker has been prepared but has not been started.");
        } catch (Exception failure) {
            statusView.setText("Worker preparation failed: " + failure.getMessage());
        }
    }

    private android.graphics.drawable.GradientDrawable roundBackground(int color, int radius) {
        android.graphics.drawable.GradientDrawable drawable =
            new android.graphics.drawable.GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(radius));
        return drawable;
    }

    private void returnToManager() {
        Intent intent = new Intent(this, MainActivity.class);
        intent.addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(intent);
    }

    @Override
    public void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        processStopRequest(intent);
        processSessionRequest(intent);
        processExplicitPrepareRequest(intent);
        clearOneShotRequestExtras();
        refreshSessionTabRail();
    }

    @Override
    public void onResume() {
        super.onResume();
        refreshSessionTabRail();
    }

    @Override
    public void onBackPressed() {
        // Reorder Manager to the front instead of destroying the shared host.
        returnToManager();
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
