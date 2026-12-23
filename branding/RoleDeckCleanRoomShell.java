package ru.playsoftware.j2meloader;

import android.app.Activity;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import android.text.InputType;

import androidx.appcompat.app.AlertDialog;
import ru.playsoftware.j2meloader.sessions.RoleDeckHostActivity;
import ru.playsoftware.j2meloader.sessions.SessionWorkerRecoveryStore;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.UUID;
import java.lang.ref.WeakReference;

/**
 * RoleDeck clean-room Phase 1 shell.
 *
 * This class owns presentation and saved tab metadata only. It deliberately
 * does not create MIDlets, launch game Activities, or claim runtime isolation.
 */
public final class RoleDeckCleanRoomShell {
    private static final String PREFS = "roledeck_cleanroom_tabs_v1";
    private static final String KEY_TABS = "tabs";
    private static final String KEY_SELECTED = "selected";
    private static final int INK = Color.rgb(15, 23, 42);
    private static final int PANEL = Color.rgb(25, 36, 55);
    private static final int ACCENT = Color.rgb(45, 212, 191);
    private static final int MUTED = Color.rgb(148, 163, 184);
    private static final int WHITE = Color.WHITE;
    private static volatile WeakReference<RoleDeckCleanRoomShell> activeInstance = new WeakReference<>(null);

    private final Activity activity;
    private LinearLayout root;
    private LinearLayout tabItems;
    private LinearLayout dashboard;
    private FrameLayout library;
    private TextView managerNav;
    private TextView libraryNav;
    private TextView settingsNav;
    private String selectedId;
    private String pendingAssignmentId;

    private RoleDeckCleanRoomShell(Activity activity) {
        this.activity = activity;
    }

    public static void attach(Activity activity) {
        RoleDeckCleanRoomShell shell = new RoleDeckCleanRoomShell(activity);
        activeInstance = new WeakReference<>(shell);
        shell.install();
    }

    /**
     * Called by the existing Game Library adapter. Returns true only when a
     * Session tab explicitly opened the Library in game-assignment mode.
     * Normal Library taps keep the existing J2ME launch behavior.
     */
    public static boolean trySelectGame(Context context, int appId, String title, String path) {
        Activity owner = findActivity(context);
        if (owner == null) return false;
        RoleDeckCleanRoomShell shell = activeInstance.get();
        if (shell == null || shell.activity != owner) return false;
        return shell.assignSelectedGame(appId, title, path);
    }

    private static Activity findActivity(Context context) {
        Context current = context;
        while (current instanceof ContextWrapper) {
            if (current instanceof Activity) return (Activity) current;
            Context base = ((ContextWrapper) current).getBaseContext();
            if (base == current) break;
            current = base;
        }
        return current instanceof Activity ? (Activity) current : null;
    }

    private void install() {
        root = activity.findViewById(R.id.drawer_layout);
        library = activity.findViewById(R.id.container);
        if (root == null || library == null || library.getParent() != root) {
            throw new IllegalStateException("RoleDeck shell layout anchors are missing");
        }

        library.setVisibility(View.GONE);
        ViewGroup.LayoutParams oldParams = library.getLayoutParams();
        if (oldParams instanceof LinearLayout.LayoutParams) {
            LinearLayout.LayoutParams params = (LinearLayout.LayoutParams) oldParams;
            params.height = 0;
            params.weight = 1f;
            library.setLayoutParams(params);
        }

        LinearLayout header = buildHeader();
        LinearLayout navigation = buildNavigation();
        HorizontalScrollView tabScroll = buildTabRail();
        dashboard = new LinearLayout(activity);
        dashboard.setOrientation(LinearLayout.VERTICAL);
        dashboard.setGravity(Gravity.CENTER_VERTICAL);
        dashboard.setPadding(dp(22), dp(20), dp(22), dp(20));
        dashboard.setBackgroundColor(INK);

        root.addView(header, 0, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        root.addView(navigation, 1, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(50)));
        root.addView(tabScroll, 2, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(58)));
        root.addView(dashboard, 3, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        selectedId = activity.getSharedPreferences(PREFS, 0).getString(KEY_SELECTED, "");
        renderTabs();
        showManager();
    }

    private LinearLayout buildHeader() {
        LinearLayout header = new LinearLayout(activity);
        header.setOrientation(LinearLayout.VERTICAL);
        header.setPadding(dp(20), dp(17), dp(20), dp(14));
        header.setBackgroundColor(INK);

        TextView title = text("ROLEDECK", 20, WHITE, true);
        title.setLetterSpacing(0.12f);
        TextView subtitle = text("SESSION HUB  /  CLEAN-ROOM PREVIEW", 10, MUTED, true);
        subtitle.setPadding(0, dp(4), 0, 0);
        header.addView(title);
        header.addView(subtitle);
        return header;
    }

    private LinearLayout buildNavigation() {
        LinearLayout row = new LinearLayout(activity);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(12), dp(4), dp(12), dp(4));
        row.setBackgroundColor(PANEL);

        managerNav = navItem("MANAGER", true);
        libraryNav = navItem("LIBRARY", false);
        settingsNav = navItem("SETTINGS", false);
        row.addView(managerNav, new LinearLayout.LayoutParams(0, -1, 1f));
        row.addView(libraryNav, new LinearLayout.LayoutParams(0, -1, 1f));
        row.addView(settingsNav, new LinearLayout.LayoutParams(0, -1, 1f));

        managerNav.setOnClickListener(v -> showManager());
        libraryNav.setOnClickListener(v -> showLibrary());
        settingsNav.setOnClickListener(v -> openSettings());
        return row;
    }

    private TextView navItem(String label, boolean selected) {
        TextView view = text(label, 11, selected ? ACCENT : MUTED, true);
        view.setGravity(Gravity.CENTER);
        view.setBackground(round(selected ? 0x332DD4BF : Color.TRANSPARENT, 10));
        return view;
    }

    private HorizontalScrollView buildTabRail() {
        HorizontalScrollView scroll = new HorizontalScrollView(activity);
        scroll.setHorizontalScrollBarEnabled(false);
        scroll.setFillViewport(false);
        scroll.setBackgroundColor(PANEL);
        tabItems = new LinearLayout(activity);
        tabItems.setOrientation(LinearLayout.HORIZONTAL);
        tabItems.setGravity(Gravity.CENTER_VERTICAL);
        tabItems.setPadding(dp(12), dp(6), dp(12), dp(6));
        scroll.addView(tabItems, new HorizontalScrollView.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT));
        return scroll;
    }

    private void renderTabs() {
        tabItems.removeAllViews();
        addTabChip("Manager", "", selectedId.isEmpty(), false);
        JSONArray tabs = readTabs();
        for (int i = 0; i < tabs.length(); i++) {
            JSONObject item = tabs.optJSONObject(i);
            if (item == null) continue;
            String id = item.optString("id", "");
            String name = profileName(item.optString("name", ""), i + 1);
            addTabChip(name, id, id.equals(selectedId), true);
        }
        TextView add = text("+ ADD", 11, INK, true);
        add.setGravity(Gravity.CENTER);
        add.setPadding(dp(15), 0, dp(15), 0);
        add.setBackground(round(ACCENT, 18));
        add.setOnClickListener(v -> addSession());
        LinearLayout.LayoutParams addParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(36));
        addParams.setMargins(dp(8), 0, 0, 0);
        tabItems.addView(add, addParams);
    }

    private void addTabChip(String label, String id, boolean selected, boolean closable) {
        LinearLayout chip = new LinearLayout(activity);
        chip.setOrientation(LinearLayout.HORIZONTAL);
        chip.setGravity(Gravity.CENTER);
        chip.setPadding(dp(11), 0, dp(8), 0);
        chip.setBackground(round(selected ? 0xFF0F766E : 0xFF334155, 18));

        TextView name = text(label, 12, WHITE, true);
        name.setGravity(Gravity.CENTER);
        chip.addView(name);

        if (closable) {
            TextView close = text("×", 17, selected ? WHITE : MUTED, true);
            close.setGravity(Gravity.CENTER);
            close.setPadding(dp(8), 0, 0, 0);
            chip.addView(close);
            close.setOnClickListener(v -> confirmClose(id, label));
        }

        chip.setOnClickListener(v -> {
            if (id.isEmpty()) {
                selectedId = "";
                saveSelected();
                renderTabs();
                showManager();
            } else {
                selectedId = id;
                saveSelected();
                renderTabs();
                showSession(id, label);
            }
        });

        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(36));
        params.setMargins(0, 0, dp(8), 0);
        tabItems.addView(chip, params);
    }

    private void showManager() {
        pendingAssignmentId = null;
        selectedId = "";
        saveSelected();
        renderTabs();
        setNavigation(managerNav);
        library.setVisibility(View.GONE);
        dashboard.setVisibility(View.VISIBLE);
        dashboard.removeAllViews();

        JSONArray profiles = readTabs();
        TextView eyebrow = text("ROLEDECK MULTI-ROLE CONTROL", 11, ACCENT, true);
        TextView heading = text("Manage every Profile", 28, WHITE, true);
        heading.setPadding(0, dp(10), 0, dp(8));
        TextView description = text(
                "Each Profile tab owns its game assignment and runtime. Start, focus, or stop profiles here.",
                15, MUTED, false);
        description.setMaxWidth(dp(430));
        dashboard.addView(eyebrow);
        dashboard.addView(heading);
        dashboard.addView(description);

        LinearLayout stats = new LinearLayout(activity);
        stats.setOrientation(LinearLayout.HORIZONTAL);
        stats.setPadding(0, dp(22), 0, dp(18));
        stats.addView(statCard("PROFILES", String.valueOf(profiles.length())));
        stats.addView(statCard("LIVE PROFILES",
                String.valueOf(RoleDeckHostActivity.liveWorkerCount())));
        dashboard.addView(stats);

        dashboard.addView(text("PROFILE CONTROL", 10, MUTED, true));
        if (profiles.length() == 0) {
            TextView empty = text(
                    "No Profiles yet. Use + ADD PROFILE above to create your first game workspace.",
                    14, WHITE, false);
            empty.setPadding(dp(15), dp(16), dp(15), dp(16));
            empty.setBackground(round(0xFF1E293B, 14));
            dashboard.addView(empty);
        } else {
            for (int i = 0; i < profiles.length(); i++) {
                JSONObject profile = profiles.optJSONObject(i);
                if (profile != null) addManagerProfileCard(profile, i + 1);
            }
        }

        TextView libraryButton = actionButton("OPEN GAME LIBRARY");
        LinearLayout.LayoutParams buttonParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(46));
        buttonParams.setMargins(0, dp(20), 0, 0);
        dashboard.addView(libraryButton, buttonParams);
        libraryButton.setOnClickListener(v -> showLibrary());

        TextView note = text(
                "The Profile tabs above the Manager are the same tabs shown over a running game. Switching to a live Profile changes focus; it does not create a duplicate game.",
                12, MUTED, false);
        note.setPadding(0, dp(18), 0, 0);
        dashboard.addView(note);
    }

    private void addManagerProfileCard(JSONObject profile, int index) {
        String id = profile.optString("id", "");
        if (id.isEmpty()) return;
        String name = profileName(profile.optString("name", ""), index);
        String gameTitle = profile.optString("gameTitle", "");
        String gamePath = profile.optString("gamePath", "");
        boolean assigned = profile.optInt("gameId", -1) > 0 && !gamePath.trim().isEmpty();
        boolean live = RoleDeckHostActivity.isProfileLive(id);
        String state = live ? SessionWorkerRecoveryStore.RUNNING
            : SessionWorkerRecoveryStore.reconcile(activity, id);

        LinearLayout card = new LinearLayout(activity);
        card.setOrientation(LinearLayout.HORIZONTAL);
        card.setGravity(Gravity.CENTER_VERTICAL);
        card.setPadding(dp(13), dp(12), dp(10), dp(12));
        card.setBackground(round(0xFF1E293B, 13));
        LinearLayout.LayoutParams cardParams = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cardParams.setMargins(0, dp(9), 0, 0);
        card.setLayoutParams(cardParams);

        LinearLayout details = new LinearLayout(activity);
        details.setOrientation(LinearLayout.VERTICAL);
        details.setLayoutParams(new LinearLayout.LayoutParams(0,
            ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        details.addView(text(name, 16, WHITE, true));
        String gameLine = assigned ? gameTitle : "No game assigned";
        details.addView(text(gameLine, 12, MUTED, false));
        String stateLine = live ? "RUNNING  /  ACTIVE PROFILE"
            : SessionWorkerRecoveryStore.INTERRUPTED.equals(state) ? "INTERRUPTED  /  READY TO RESUME"
            : SessionWorkerRecoveryStore.FAILED.equals(state) ? "FAILED  /  RETRY AVAILABLE"
            : assigned ? "ASSIGNED  /  NOT RUNNING" : "NEEDS GAME ASSIGNMENT";
        details.addView(text(stateLine, 10, ACCENT, true));
        card.addView(details);

        LinearLayout actions = new LinearLayout(activity);
        actions.setOrientation(LinearLayout.VERTICAL);
        actions.setGravity(Gravity.CENTER);
        TextView open = actionButton(!assigned ? "ASSIGN" : live ? "FOCUS" : "START");
        LinearLayout.LayoutParams actionParams = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(38));
        actions.addView(open, actionParams);
        open.setOnClickListener(v -> {
            if (!assigned) {
                showLibraryForSession(id);
            } else {
                startProfile(profile);
            }
        });
        if (live) {
            TextView stop = text("STOP", 10, Color.rgb(252, 165, 165), true);
            stop.setGravity(Gravity.CENTER);
            stop.setPadding(dp(10), dp(8), dp(10), dp(6));
            stop.setOnClickListener(v -> stopProfile(id));
            actions.addView(stop);
        }
        card.addView(actions);
        dashboard.addView(card);
    }

    private void startProfile(JSONObject profile) {
        if (profile == null) return;
        String id = profile.optString("id", "");
        String gamePath = profile.optString("gamePath", "");
        String gameTitle = profile.optString("gameTitle", "Java Game");
        if (id.isEmpty() || gamePath.trim().isEmpty()) {
            Toast.makeText(activity, "Assign a game to this Profile first.", Toast.LENGTH_SHORT).show();
            return;
        }
        activity.startActivity(RoleDeckHostActivity.createSessionIntent(
            activity, id, gameTitle, gamePath,
            profile.optString("networkMode", "DIRECT"),
            profile.optString("proxyHost", ""),
            profile.optInt("proxyPort", 0),
            profile.optInt("maxFps", 0),
            profile.optBoolean("backgroundAllowed", false)));
    }

    private void stopProfile(String profileId) {
        if (profileId == null || profileId.trim().isEmpty()) return;
        activity.startActivity(RoleDeckHostActivity.createStopSessionIntent(activity, profileId));
    }

    private static String profileName(String storedName, int index) {
        if (storedName == null || storedName.trim().isEmpty()) return "Profile " + index;
        String name = storedName.trim();
        if (name.matches("(?i)^session\\\\s+\\\\d+$")) {
            return "Profile " + name.replaceFirst("(?i)^session\\\\s+", "");
        }
        if ("Session".equalsIgnoreCase(name)) return "Profile " + index;
        return name;
    }

    private void showSession(String id, String label) {
        pendingAssignmentId = null;
        selectedId = id;
        setNavigation(managerNav);
        library.setVisibility(View.GONE);
        dashboard.setVisibility(View.VISIBLE);
        dashboard.removeAllViews();

        JSONObject session = findSession(id);
        int gameId = session == null ? -1 : session.optInt("gameId", -1);
        String workerState = RoleDeckHostActivity.isProfileLive(id)
            ? SessionWorkerRecoveryStore.RUNNING
            : SessionWorkerRecoveryStore.reconcile(activity, id);
        String gameTitle = session == null ? "" : session.optString("gameTitle", "");
        String gamePath = session == null ? "" : session.optString("gamePath", "");

        dashboard.addView(text("PROFILE", 11, ACCENT, true));
        TextView title = text(label, 28, WHITE, true);
        title.setPadding(0, dp(10), 0, dp(8));
        dashboard.addView(title);

        String statusLabel;
        if (SessionWorkerRecoveryStore.INTERRUPTED.equals(workerState)) {
            statusLabel = "PROFILE INTERRUPTED  /  TAP START TO RESUME";
        } else if (SessionWorkerRecoveryStore.RUNNING.equals(workerState)) {
            statusLabel = "PROFILE RUNNING";
        } else if (SessionWorkerRecoveryStore.FAILED.equals(workerState)) {
            statusLabel = "PROFILE FAILED  /  CHECK DETAILS THEN RETRY";
        } else if (SessionWorkerRecoveryStore.STARTING.equals(workerState)) {
            statusLabel = "PROFILE STARTING";
        } else {
            statusLabel = gameId > 0 && !gamePath.isEmpty()
                ? "GAME ASSIGNED  /  NOT STARTED" : "NO GAME ASSIGNED";
        }
        TextView status = text(statusLabel, 12, ACCENT, true);
        status.setPadding(0, 0, 0, dp(14));
        dashboard.addView(status);

        if (gameId > 0 && !gamePath.isEmpty()) {
            dashboard.addView(text("ASSIGNED GAME", 10, MUTED, true));
            TextView game = text(gameTitle, 20, WHITE, true);
            game.setPadding(0, dp(5), 0, dp(8));
            dashboard.addView(game);
            TextView path = text(gamePath, 11, MUTED, false);
            path.setMaxLines(2);
            dashboard.addView(path);
        } else {
            TextView detail = text(
                    "Choose an installed game from your Game Library to attach it to this session.",
                    15, MUTED, false);
            dashboard.addView(detail);
        }

        TextView libraryButton = actionButton(gameId > 0 ? "CHANGE ASSIGNED GAME" : "ADD GAME FROM LIBRARY");
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(46));
        params.setMargins(0, dp(20), 0, 0);
        dashboard.addView(libraryButton, params);
        libraryButton.setOnClickListener(v -> showLibraryForSession(id));

        dashboard.addView(text("PROFILE RUNTIME OPTIONS", 10, MUTED, true));
        String networkMode = session == null ? "DIRECT" : session.optString("networkMode", "DIRECT");
        String proxyHost = session == null ? "" : session.optString("proxyHost", "");
        int proxyPort = session == null ? 0 : session.optInt("proxyPort", 0);
        int maxFps = session == null ? 0 : session.optInt("maxFps", 0);
        boolean backgroundAllowed = session != null && session.optBoolean("backgroundAllowed", false);

        TextView networkButton = actionButton(networkLabel(networkMode, proxyHost, proxyPort));
        addOptionButton(networkButton);
        networkButton.setOnClickListener(v -> showNetworkOptions(id));
        TextView fpsButton = actionButton("FRAME RATE: " + frameRateLabel(maxFps));
        addOptionButton(fpsButton);
        fpsButton.setOnClickListener(v -> showFrameRateOptions(id));
        TextView backgroundButton = actionButton(
            "BACKGROUND PLAY: " + (backgroundAllowed ? "ON" : "OFF"));
        addOptionButton(backgroundButton);
        backgroundButton.setOnClickListener(v -> {
            saveSessionOption(id, "backgroundAllowed", !backgroundAllowed);
            showSession(id, label);
        });

        if (gameId > 0 && !gamePath.isEmpty()) {
            TextView openSession = actionButton(
                RoleDeckHostActivity.isProfileLive(id) ? "FOCUS PROFILE"
                    : SessionWorkerRecoveryStore.INTERRUPTED.equals(workerState)
                        ? "RESUME PROFILE GAME" : "START PROFILE GAME");
            LinearLayout.LayoutParams openParams = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, dp(46));
            openParams.setMargins(0, dp(16), 0, 0);
            openSession.setText(SessionWorkerRecoveryStore.INTERRUPTED.equals(workerState)
                ? "RESUME GAME SESSION" : "START GAME SESSION");
            dashboard.addView(openSession, openParams);
            openSession.setOnClickListener(v -> startProfile(session));
        }

        TextView note = text(
                "This tab is a Profile. Start launches its game, Focus returns to an existing runtime, and Manager controls all Profiles.",
                12, MUTED, false);
        note.setPadding(0, dp(18), 0, 0);
        dashboard.addView(note);
    }


    private void addOptionButton(TextView button) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(44));
        params.setMargins(0, dp(9), 0, 0);
        dashboard.addView(button, params);
    }

    private static String networkLabel(String mode, String host, int port) {
        if ("DIRECT".equals(mode)) return "NETWORK: DIRECT";
        return "NETWORK: " + mode + "  /  " + host + ":" + port;
    }

    private static String frameRateLabel(int fps) {
        return fps <= 0 ? "INHERIT GAME SETTING" : fps + " FPS";
    }

    private void showNetworkOptions(String id) {
        JSONObject session = findSession(id);
        String current = session == null ? "DIRECT" : session.optString("networkMode", "DIRECT");
        int selected = "HTTP".equals(current) ? 1 : ("SOCKS".equals(current) ? 2 : 0);
        String[] modes = {"DIRECT", "HTTP PROXY", "SOCKS PROXY"};
        new AlertDialog.Builder(activity)
            .setTitle("Session network routing")
            .setSingleChoiceItems(modes, selected, (dialog, which) -> {
                dialog.dismiss();
                if (which == 0) {
                    saveSessionOption(id, "networkMode", "DIRECT");
                    saveSessionOption(id, "proxyHost", "");
                    saveSessionOption(id, "proxyPort", 0);
                    showSession(id, sessionName(id));
                } else {
                    showProxyDetails(id, which == 1 ? "HTTP" : "SOCKS");
                }
            })
            .setNegativeButton("Cancel", null)
            .show();
    }

    private void showProxyDetails(String id, String mode) {
        JSONObject session = findSession(id);
        EditText host = new EditText(activity);
        host.setSingleLine(true);
        host.setHint("Proxy host or IP address");
        host.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        if (session != null) host.setText(session.optString("proxyHost", ""));
        EditText port = new EditText(activity);
        port.setSingleLine(true);
        port.setHint("Proxy port (1–65535)");
        port.setInputType(InputType.TYPE_CLASS_NUMBER);
        if (session != null && session.optInt("proxyPort", 0) > 0) {
            port.setText(String.valueOf(session.optInt("proxyPort", 0)));
        }
        LinearLayout content = new LinearLayout(activity);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(20), dp(8), dp(20), dp(4));
        content.addView(host);
        content.addView(port);
        new AlertDialog.Builder(activity)
            .setTitle(mode + " proxy")
            .setMessage("This setting applies only to this Session. UDP and unsupported raw socket traffic will be blocked rather than sent directly.")
            .setView(content)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Save", (dialog, which) -> {
                String proxyHost = host.getText().toString().trim();
                String portText = port.getText().toString().trim();
                int proxyPort;
                try {
                    proxyPort = Integer.parseInt(portText);
                } catch (NumberFormatException failure) {
                    Toast.makeText(activity, "Enter a valid proxy port.", Toast.LENGTH_SHORT).show();
                    return;
                }
                if (!isValidProxyHost(proxyHost) || proxyPort < 1 || proxyPort > 65535) {
                    Toast.makeText(activity, "Enter a valid proxy host and port.", Toast.LENGTH_SHORT).show();
                    return;
                }
                saveSessionOption(id, "networkMode", mode);
                saveSessionOption(id, "proxyHost", proxyHost);
                saveSessionOption(id, "proxyPort", proxyPort);
                showSession(id, sessionName(id));
            })
            .show();
    }

    private void showFrameRateOptions(String id) {
        JSONObject session = findSession(id);
        int current = session == null ? 0 : session.optInt("maxFps", 0);
        int[] fps = {0, 30, 45, 60, 90, 120};
        String[] labels = {"Inherit game setting", "30 FPS", "45 FPS", "60 FPS", "90 FPS", "120 FPS"};
        int selected = 0;
        for (int i = 0; i < fps.length; i++) if (fps[i] == current) selected = i;
        new AlertDialog.Builder(activity)
            .setTitle("Session frame-rate cap")
            .setSingleChoiceItems(labels, selected, (dialog, which) -> {
                saveSessionOption(id, "maxFps", fps[which]);
                dialog.dismiss();
                showSession(id, sessionName(id));
            })
            .setNegativeButton("Cancel", null)
            .show();
    }

    private String sessionName(String id) {
        JSONObject session = findSession(id);
        return session == null ? "GAME SESSION" : session.optString("name", "GAME SESSION");
    }

    private static boolean isValidProxyHost(String host) {
        return host != null && host.length() <= 253 && !host.isEmpty()
            && host.matches("[A-Za-z0-9._:-]+")
            && !host.startsWith(".") && !host.endsWith(".")
            && !host.contains("..") && host.indexOf('@') < 0
            && !host.contains("://");
    }

    private void saveSessionOption(String id, String key, Object value) {
        JSONArray tabs = readTabs();
        for (int i = 0; i < tabs.length(); i++) {
            JSONObject item = tabs.optJSONObject(i);
            if (item == null || !id.equals(item.optString("id", ""))) continue;
            try {
                item.put(key, value);
                activity.getSharedPreferences(PREFS, 0).edit()
                    .putString(KEY_TABS, tabs.toString())
                    .apply();
            } catch (JSONException failure) {
                Toast.makeText(activity, "Unable to save Session option.", Toast.LENGTH_SHORT).show();
            }
            return;
        }
    }

    private JSONObject findSession(String id) {
        JSONArray tabs = readTabs();
        for (int i = 0; i < tabs.length(); i++) {
            JSONObject item = tabs.optJSONObject(i);
            if (item != null && id.equals(item.optString("id", ""))) return item;
        }
        return null;
    }

    private void showLibraryForSession(String id) {
        if (findSession(id) == null) return;
        pendingAssignmentId = id;
        setNavigation(libraryNav);
        dashboard.setVisibility(View.GONE);
        library.setVisibility(View.VISIBLE);
    }

    private boolean assignSelectedGame(int appId, String title, String path) {
        String targetId = pendingAssignmentId;
        if (targetId == null || appId <= 0 || title == null || title.trim().isEmpty()
                || path == null || path.trim().isEmpty()) {
            return false;
        }
        JSONArray tabs = readTabs();
        String sessionName = "Session";
        boolean updated = false;
        for (int i = 0; i < tabs.length(); i++) {
            JSONObject item = tabs.optJSONObject(i);
            if (item == null || !targetId.equals(item.optString("id", ""))) continue;
            try {
                item.put("gameId", appId);
                item.put("gameTitle", title.trim());
                item.put("gamePath", path);
                item.put("state", "ASSIGNED");
                sessionName = item.optString("name", sessionName);
                updated = true;
            } catch (JSONException error) {
                return false;
            }
            break;
        }
        if (!updated) {
            pendingAssignmentId = null;
            return false;
        }
        activity.getSharedPreferences(PREFS, 0).edit()
                .putString(KEY_TABS, tabs.toString())
                .putString(KEY_SELECTED, targetId)
                .apply();
        pendingAssignmentId = null;
        selectedId = targetId;
        renderTabs();
        showSession(targetId, sessionName);
        Toast.makeText(activity, "Game assigned to " + sessionName, Toast.LENGTH_SHORT).show();
        return true;
    }

    private void showLibrary() {
        pendingAssignmentId = null;
        setNavigation(libraryNav);
        dashboard.setVisibility(View.GONE);
        library.setVisibility(View.VISIBLE);
    }

    private void openSettings() {
        try {
            Intent intent = new Intent();
            intent.setClassName(activity, "ru.playsoftware.j2meloader.settings.SettingsActivity");
            activity.startActivity(intent);
        } catch (RuntimeException error) {
            new AlertDialog.Builder(activity)
                    .setTitle("Settings unavailable")
                    .setMessage("The existing emulator settings screen could not be opened.")
                    .setPositiveButton(android.R.string.ok, null)
                    .show();
        }
    }

    private void setNavigation(TextView selected) {
        TextView[] items = {managerNav, libraryNav, settingsNav};
        for (TextView item : items) {
            boolean active = item == selected;
            item.setTextColor(active ? ACCENT : MUTED);
            item.setBackground(round(active ? 0x332DD4BF : Color.TRANSPARENT, 10));
        }
    }

    private void addSession() {
        JSONArray tabs = readTabs();
        String id = UUID.randomUUID().toString();
        String name = "Profile " + (tabs.length() + 1);
        try {
            JSONObject item = new JSONObject();
            item.put("id", id);
            item.put("name", name);
            item.put("state", "NEW");
            item.put("networkMode", "DIRECT");
            item.put("proxyHost", "");
            item.put("proxyPort", 0);
            item.put("maxFps", 0);
            item.put("backgroundAllowed", false);
            tabs.put(item);
        } catch (JSONException error) {
            return;
        }
        activity.getSharedPreferences(PREFS, 0).edit()
                .putString(KEY_TABS, tabs.toString())
                .putString(KEY_SELECTED, id)
                .apply();
        selectedId = id;
        renderTabs();
        showSession(id, name);
    }

    private void confirmClose(String id, String label) {
        new AlertDialog.Builder(activity)
                .setTitle("Remove " + label + "?")
                .setMessage("This removes the saved Profile tab entry. Imported game files and RMS/private save data are not deleted.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Remove Profile", (dialog, which) -> removeSession(id))
                .show();
    }

    private void removeSession(String id) {
        JSONArray source = readTabs();
        JSONArray kept = new JSONArray();
        for (int i = 0; i < source.length(); i++) {
            JSONObject item = source.optJSONObject(i);
            if (item != null && !id.equals(item.optString("id"))) kept.put(item);
        }
        activity.getSharedPreferences(PREFS, 0).edit()
                .putString(KEY_TABS, kept.toString())
                .putString(KEY_SELECTED, "")
                .apply();
        selectedId = "";
        renderTabs();
        showManager();
    }

    private JSONArray readTabs() {
        String raw = activity.getSharedPreferences(PREFS, 0).getString(KEY_TABS, "[]");
        try {
            return new JSONArray(raw);
        } catch (JSONException error) {
            return new JSONArray();
        }
    }

    private void saveSelected() {
        activity.getSharedPreferences(PREFS, 0).edit()
                .putString(KEY_SELECTED, selectedId)
                .apply();
    }

    private LinearLayout statCard(String label, String value) {
        LinearLayout card = new LinearLayout(activity);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(14), dp(12), dp(14), dp(12));
        card.setBackground(round(0xFF1E293B, 12));
        TextView heading = text(label, 10, MUTED, true);
        TextView number = text(value, 24, WHITE, true);
        number.setPadding(0, dp(5), 0, 0);
        card.addView(heading);
        card.addView(number);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, dp(78), 1f);
        params.setMargins(0, 0, dp(9), 0);
        card.setLayoutParams(params);
        return card;
    }

    private TextView actionButton(String label) {
        TextView button = text(label, 11, INK, true);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(18), 0, dp(18), 0);
        button.setBackground(round(ACCENT, 12));
        return button;
    }

    private TextView text(String value, float size, int color, boolean bold) {
        TextView view = new TextView(activity);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setTypeface(Typeface.DEFAULT, bold ? Typeface.BOLD : Typeface.NORMAL);
        return view;
    }

    private GradientDrawable round(int color, int radius) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(radius));
        return drawable;
    }

    private int dp(int value) {
        return Math.round(value * activity.getResources().getDisplayMetrics().density);
    }
}
