package ru.playsoftware.j2meloader;

import android.app.ActivityManager;
import android.content.Context;
import android.database.ContentObserver;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.widget.SwitchCompat;
import androidx.fragment.app.Fragment;

import java.util.List;
import java.util.Locale;

import ru.playsoftware.j2meloader.sessions.SessionAccountProvider;
import ru.playsoftware.j2meloader.sessions.SessionAccountStore;
import ru.playsoftware.j2meloader.sessions.SessionLaunchManager;

/**
 * Original RoleDeck Session Hub UI.
 * Saved profiles are lightweight records; only actively running games consume runtime lanes.
 */
public final class AccountManagerFragment extends Fragment {
    private static final int BG = Color.rgb(7, 19, 29);
    private static final int SURFACE = Color.rgb(17, 37, 51);
    private static final int SURFACE_ALT = Color.rgb(22, 47, 63);
    private static final int TEAL = Color.rgb(44, 214, 184);
    private static final int BLUE = Color.rgb(75, 145, 255);
    private static final int AMBER = Color.rgb(255, 190, 92);
    private static final int MUTED = Color.rgb(151, 177, 192);
    private static final int WHITE = Color.rgb(239, 247, 250);

    private final Handler handler = new Handler(Looper.getMainLooper());
    private LinearLayout profileTabs;
    private LinearLayout accountPanel;
    private TextView activeValue;
    private TextView memoryValue;
    private TextView memoryHint;
    private TextView profileCount;
    private ProgressBar memoryBar;
    private SwitchCompat lowRamSwitch;
    private ContentObserver profileObserver;
    private String selectedProfileId;

    public static AccountManagerFragment newInstance(String selectedId) {
        AccountManagerFragment fragment = new AccountManagerFragment();
        Bundle args = new Bundle();
        args.putString("selected_profile_id", selectedId);
        fragment.setArguments(args);
        return fragment;
    }

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private LinearLayout column() {
        LinearLayout view = new LinearLayout(requireContext());
        view.setOrientation(LinearLayout.VERTICAL);
        return view;
    }

    private LinearLayout row() {
        LinearLayout view = new LinearLayout(requireContext());
        view.setOrientation(LinearLayout.HORIZONTAL);
        view.setGravity(Gravity.CENTER_VERTICAL);
        return view;
    }

    private TextView text(String value, float size, int color, boolean bold) {
        TextView view = new TextView(requireContext());
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return view;
    }

    private GradientDrawable shape(int fill, int stroke, int radius) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fill);
        drawable.setCornerRadius(dp(radius));
        if (stroke != 0) drawable.setStroke(dp(1), stroke);
        return drawable;
    }

    private void space(LinearLayout parent, int heightDp) {
        parent.addView(new View(requireContext()),
            new LinearLayout.LayoutParams(1, dp(heightDp)));
    }

    private Button action(String caption, int fill, Runnable callback) {
        Button button = new Button(requireContext());
        button.setText(caption);
        button.setAllCaps(false);
        button.setTextColor(WHITE);
        button.setTextSize(12);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setMinHeight(dp(42));
        button.setMinimumHeight(dp(42));
        button.setPadding(dp(12), 0, dp(12), 0);
        button.setBackground(shape(fill, Color.rgb(63, 91, 108), 12));
        button.setOnClickListener(view -> callback.run());
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(42));
        params.setMargins(0, 0, dp(7), 0);
        button.setLayoutParams(params);
        return button;
    }

    private LinearLayout card() {
        LinearLayout view = column();
        view.setPadding(dp(15), dp(14), dp(15), dp(14));
        view.setBackground(shape(SURFACE, Color.rgb(40, 75, 91), 17));
        view.setElevation(dp(2));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, 0, 0, dp(12));
        view.setLayoutParams(params);
        return view;
    }

    @Nullable
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup parent,
                             @Nullable Bundle state) {
        selectedProfileId = getArguments() == null ? null :
            getArguments().getString("selected_profile_id");

        ScrollView scroll = new ScrollView(requireContext());
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(BG);

        LinearLayout page = column();
        page.setPadding(dp(16), dp(13), dp(16), dp(22));
        scroll.addView(page);

        // Brand masthead
        LinearLayout masthead = row();
        TextView mark = text("RD", 16, BG, true);
        mark.setGravity(Gravity.CENTER);
        mark.setBackground(shape(TEAL, TEAL, 13));
        masthead.addView(mark, new LinearLayout.LayoutParams(dp(44), dp(44)));

        LinearLayout brand = column();
        brand.setPadding(dp(11), 0, 0, 0);
        brand.addView(text("ROLEDECK", 21, WHITE, true));
        brand.addView(text("MULTI-ROLE CONTROL", 10, TEAL, true));
        masthead.addView(brand, new LinearLayout.LayoutParams(0,
            ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        masthead.addView(action("+ Profile", TEAL, this::addAccount));
        page.addView(masthead);
        space(page, 16);

        // Live memory governor
        LinearLayout governor = card();
        LinearLayout governorTop = row();
        TextView governorTitle = text("MEMORY GUARD", 12, TEAL, true);
        governorTop.addView(governorTitle, new LinearLayout.LayoutParams(0, dp(22), 1f));
        TextView automatic = text("LIVE", 10, BG, true);
        automatic.setGravity(Gravity.CENTER);
        automatic.setPadding(dp(10), 0, dp(10), 0);
        automatic.setBackground(shape(TEAL, 0, 20));
        governorTop.addView(automatic, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, dp(24)));
        governor.addView(governorTop);
        space(governor, 7);

        activeValue = text("0 active sessions", 22, WHITE, true);
        governor.addView(activeValue);
        memoryValue = text("Checking available memory…", 13, MUTED, false);
        memoryValue.setPadding(0, dp(3), 0, 0);
        governor.addView(memoryValue);
        memoryValue.setOnClickListener(view -> showMemoryDetails());

        memoryBar = new ProgressBar(requireContext(), null,
            android.R.attr.progressBarStyleHorizontal);
        memoryBar.setMax(100);
        memoryBar.setProgressTintList(android.content.res.ColorStateList.valueOf(TEAL));
        memoryBar.setProgressBackgroundTintList(
            android.content.res.ColorStateList.valueOf(Color.rgb(40, 64, 78)));
        LinearLayout.LayoutParams barParams = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(7));
        barParams.setMargins(0, dp(13), 0, dp(6));
        governor.addView(memoryBar, barParams);

        memoryHint = text("Saved profiles stay available. Only running games use session memory.",
            12, MUTED, false);
        governor.addView(memoryHint);

        lowRamSwitch = new SwitchCompat(requireContext());
        lowRamSwitch.setText("Low RAM priority");
        lowRamSwitch.setTextColor(WHITE);
        lowRamSwitch.setTextSize(13);
        lowRamSwitch.setChecked(SessionLaunchManager.isLowRamModeEnabled(requireContext()));
        lowRamSwitch.setPadding(0, dp(8), 0, 0);
        lowRamSwitch.setOnCheckedChangeListener((button, checked) -> {
            SessionLaunchManager.setLowRamModeEnabled(requireContext(), checked);
            updateMetrics();
        });
        governor.addView(lowRamSwitch);
        page.addView(governor);

        // Main actions
        LinearLayout actions = row();
        actions.addView(action("Game Vault", BLUE, () -> openLibrary(selectedProfileId)));
        actions.addView(action("Stop all", Color.rgb(164, 66, 74), this::confirmStopAll));
        page.addView(actions);
        space(page, 8);

        // Quick profile tabs and selected profile details
        LinearLayout profilesHeader = row();
        profilesHeader.addView(text("YOUR PROFILES", 13, WHITE, true),
            new LinearLayout.LayoutParams(0, dp(28), 1f));
        profileCount = text("0 SAVED", 10, MUTED, true);
        profilesHeader.addView(profileCount);
        page.addView(profilesHeader);

        HorizontalScrollView tabScroll = new HorizontalScrollView(requireContext());
        tabScroll.setHorizontalScrollBarEnabled(false);
        profileTabs = row();
        profileTabs.setPadding(0, dp(3), 0, dp(8));
        tabScroll.addView(profileTabs);
        page.addView(tabScroll);

        accountPanel = column();
        page.addView(accountPanel);

        profileObserver = new ContentObserver(handler) {
            @Override public void onChange(boolean selfChange) {
                renderProfiles();
                updateMetrics();
            }
        };
        requireContext().getContentResolver().registerContentObserver(
            SessionAccountProvider.contentUri(requireContext()), true, profileObserver);

        renderProfiles();
        updateMetrics();
        return scroll;
    }

    @Override
    public void onResume() {
        super.onResume();
        if (getActivity() instanceof AppCompatActivity) {
            androidx.appcompat.app.ActionBar bar =
                ((AppCompatActivity) getActivity()).getSupportActionBar();
            if (bar != null) bar.hide();
        }
        handler.removeCallbacks(metricsTicker);
        handler.post(metricsTicker);
        renderProfiles();
        updateMetrics();
    }

    @Override
    public void onPause() {
        handler.removeCallbacks(metricsTicker);
        super.onPause();
    }

    @Override
    public void onDestroyView() {
        handler.removeCallbacks(metricsTicker);
        if (profileObserver != null && getContext() != null) {
            requireContext().getContentResolver().unregisterContentObserver(profileObserver);
        }
        profileObserver = null;
        profileTabs = null;
        accountPanel = null;
        activeValue = null;
        memoryValue = null;
        memoryHint = null;
        profileCount = null;
        memoryBar = null;
        lowRamSwitch = null;
        super.onDestroyView();
    }

    private final Runnable metricsTicker = new Runnable() {
        @Override public void run() {
            updateMetrics();
            handler.postDelayed(this, 5000L);
        }
    };

    private void renderProfiles() {
        if (profileTabs == null || accountPanel == null || getContext() == null) return;
        List<SessionAccountStore.Profile> profiles =
            SessionAccountStore.list(requireContext());
        profileTabs.removeAllViews();
        accountPanel.removeAllViews();

        if (selectedProfileId == null ||
            SessionAccountStore.get(requireContext(), selectedProfileId) == null) {
            selectedProfileId = profiles.isEmpty() ? null : profiles.get(0).id;
        }

        if (profileCount != null) {
            profileCount.setText(profiles.size() + " SAVED");
        }

        for (SessionAccountStore.Profile profile : profiles) {
            boolean selected = profile.id.equals(selectedProfileId);
            boolean running = SessionLaunchManager.isProfileRunning(requireContext(), profile);
            TextView tab = text((running ? "●  " : "○  ") + profile.name,
                12, selected ? BG : WHITE, true);
            tab.setGravity(Gravity.CENTER);
            tab.setSingleLine(true);
            tab.setPadding(dp(13), 0, dp(13), 0);
            tab.setBackground(shape(selected ? TEAL : SURFACE_ALT,
                selected ? TEAL : Color.rgb(47, 83, 100), 18));
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(37));
            params.setMargins(0, 0, dp(7), 0);
            tab.setLayoutParams(params);
            tab.setOnClickListener(view -> {
                selectedProfileId = profile.id;
                renderProfiles();
            });
            profileTabs.addView(tab);
        }

        if (profiles.isEmpty()) {
            LinearLayout empty = card();
            TextView title = text("Your first profile starts here.", 18, WHITE, true);
            empty.addView(title);
            space(empty, 6);
            empty.addView(text(
                "Create a profile for each character or game setup. Your saved tabs remain here even when a game is stopped to free RAM.",
                13, MUTED, false));
            space(empty, 12);
            empty.addView(action("Create first profile", TEAL, this::addAccount));
            accountPanel.addView(empty);
        } else {
            SessionAccountStore.Profile selected =
                SessionAccountStore.get(requireContext(), selectedProfileId);
            if (selected != null) accountPanel.addView(buildProfileCard(selected));
        }
    }

    private View buildProfileCard(SessionAccountStore.Profile profile) {
        LinearLayout panel = card();

        LinearLayout header = row();
        TextView initials = text(initials(profile.name), 16, BG, true);
        initials.setGravity(Gravity.CENTER);
        initials.setBackground(shape(AMBER, 0, 13));
        header.addView(initials, new LinearLayout.LayoutParams(dp(44), dp(44)));

        LinearLayout identity = column();
        identity.setPadding(dp(11), 0, 0, 0);
        identity.addView(text(profile.name, 18, WHITE, true));
        boolean running = SessionLaunchManager.isProfileRunning(requireContext(), profile);
        String status;
        int statusColor;
        if (running) {
            status = "RUNNING  •  LANE " + profile.lane;
            statusColor = TEAL;
        } else if (!profile.hasGame()) {
            status = "NEEDS A GAME";
            statusColor = AMBER;
        } else if (!new java.io.File(profile.gamePath).exists()) {
            status = "GAME FILE NOT FOUND";
            statusColor = AMBER;
        } else {
            status = "READY TO LAUNCH";
            statusColor = MUTED;
        }
        identity.addView(text(status, 10, statusColor, true));
        header.addView(identity, new LinearLayout.LayoutParams(0,
            ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        panel.addView(header);

        space(panel, 12);
        panel.addView(text(profile.hasGame() ? profile.gameName : "No game assigned yet",
            14, profile.hasGame() ? WHITE : MUTED, true));
        panel.addView(text(profile.hasGame()
                ? "This profile has its own save, RMS and private-data space."
                : "Choose a game from your shared Game Vault to finish setup.",
            12, MUTED, false));
        space(panel, 13);

        HorizontalScrollView controlsScroll = new HorizontalScrollView(requireContext());
        controlsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout controls = row();
        controls.addView(action("Game", BLUE, () -> openLibrary(profile.id)));
        controls.addView(action("Setup", Color.rgb(102, 91, 194),
            () -> SessionLaunchManager.configureProfile(requireContext(), profile.id)));
        controls.addView(action(running ? "Return" : "Launch",
            running ? Color.rgb(34, 125, 111) : TEAL,
            () -> SessionLaunchManager.openProfile(requireContext(), profile.id)));
        controls.addView(action("Stop & free RAM", Color.rgb(164, 66, 74),
            () -> confirmStop(profile)));
        controlsScroll.addView(controls);
        panel.addView(controlsScroll);

        LinearLayout secondary = row();
        secondary.addView(action("Rename", SURFACE_ALT, () -> renameProfile(profile)));
        secondary.addView(action("Remove profile", SURFACE_ALT, () -> removeProfile(profile)));
        panel.addView(secondary);
        return panel;
    }

    private String initials(String value) {
        if (value == null || value.trim().isEmpty()) return "RD";
        String[] parts = value.trim().split("\\s+");
        if (parts.length == 1) return parts[0].substring(0, 1).toUpperCase(Locale.ROOT);
        return (parts[0].substring(0, 1) + parts[1].substring(0, 1)).toUpperCase(Locale.ROOT);
    }

    private void updateMetrics() {
        if (activeValue == null || getContext() == null) return;
        ActivityManager manager = (ActivityManager)
            requireContext().getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        if (manager != null) manager.getMemoryInfo(info);

        int active = SessionLaunchManager.runningCount(requireContext());
        int limit = SessionLaunchManager.maxConcurrentSessions(requireContext());
        boolean lowRam = SessionLaunchManager.isLowRamModeEnabled(requireContext());
        activeValue.setText(active + " / " + limit + " active sessions");
        if (info.totalMem > 0) {
            memoryValue.setText(String.format(Locale.US,
                "%.1f GB available of %.1f GB total",
                info.availMem / 1073741824f, info.totalMem / 1073741824f));
            memoryBar.setProgress((int) Math.max(0, Math.min(100,
                info.availMem * 100L / info.totalMem)));
        } else {
            memoryValue.setText("Device memory information unavailable");
            memoryBar.setProgress(0);
        }

        if (info.lowMemory || limit == 0) {
            memoryHint.setText("Android is reporting memory pressure. Stop a running game before opening another.");
        } else if (active > limit) {
            memoryHint.setText("You are above the current memory target. Saved profiles remain safe; stop a session to reduce RAM use.");
        } else if (lowRam) {
            memoryHint.setText("Low RAM priority is on. Saved tabs stay open while inactive games release their process memory when stopped.");
        } else {
            memoryHint.setText("Balanced mode allows more active sessions when device memory permits. Android may still reclaim background processes.");
        }

        if (lowRamSwitch != null && lowRamSwitch.isChecked() != lowRam) {
            lowRamSwitch.setOnCheckedChangeListener(null);
            lowRamSwitch.setChecked(lowRam);
            lowRamSwitch.setOnCheckedChangeListener((button, checked) -> {
                SessionLaunchManager.setLowRamModeEnabled(requireContext(), checked);
                updateMetrics();
            });
        }
    }

    private void addAccount() {
        EditText input = new EditText(requireContext());
        input.setSingleLine(true);
        input.setHint("Profile name");
        input.setText("Profile " + (SessionAccountStore.list(requireContext()).size() + 1));
        new AlertDialog.Builder(requireContext())
            .setTitle("Create profile")
            .setMessage("Give this saved tab a name.")
            .setView(input)
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton("Create", (dialog, which) -> {
                String name = input.getText().toString().trim();
                if (name.isEmpty()) name = "Profile " + (SessionAccountStore.list(requireContext()).size() + 1);
                selectedProfileId = SessionAccountStore.create(requireContext(), name);
                renderProfiles();
                updateMetrics();
            }).show();
    }

    private void renameProfile(SessionAccountStore.Profile profile) {
        EditText input = new EditText(requireContext());
        input.setSingleLine(true);
        input.setText(profile.name);
        input.setHint("Profile name");
        new AlertDialog.Builder(requireContext())
            .setTitle("Rename profile")
            .setView(input)
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton("Save", (dialog, which) -> {
                if (!SessionAccountStore.rename(requireContext(), profile.id,
                    input.getText().toString().trim())) {
                    Toast.makeText(requireContext(), "Enter a profile name.", Toast.LENGTH_SHORT).show();
                }
                renderProfiles();
            }).show();
    }

    private void removeProfile(SessionAccountStore.Profile profile) {
        if (SessionLaunchManager.isProfileRunning(requireContext(), profile)) {
            Toast.makeText(requireContext(),
                "Stop this profile before removing its tab.", Toast.LENGTH_LONG).show();
            return;
        }
        new AlertDialog.Builder(requireContext())
            .setTitle("Remove saved profile?")
            .setMessage("This removes the profile tab only. It does not delete the shared game file or saved game data.")
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton("Remove", (dialog, which) -> {
                SessionAccountStore.delete(requireContext(), profile.id);
                selectedProfileId = null;
                renderProfiles();
                updateMetrics();
            }).show();
    }

    private void confirmStop(SessionAccountStore.Profile profile) {
        if (!SessionLaunchManager.isProfileRunning(requireContext(), profile)) {
            Toast.makeText(requireContext(), "This profile is already stopped.", Toast.LENGTH_SHORT).show();
            return;
        }
        new AlertDialog.Builder(requireContext())
            .setTitle("Stop this game and free RAM?")
            .setMessage("The game process will close. Data already saved by the game remains in its profile storage, but unsaved live progress may be lost.")
            .setNegativeButton("Keep running", null)
            .setPositiveButton("Stop & free RAM", (dialog, which) -> {
                SessionLaunchManager.stopProfile(requireContext(), profile.id);
                handler.postDelayed(() -> {
                    renderProfiles();
                    updateMetrics();
                }, 700L);
            }).show();
    }

    private void confirmStopAll() {
        int active = SessionLaunchManager.runningCount(requireContext());
        if (active == 0) {
            Toast.makeText(requireContext(), "No game sessions are running.", Toast.LENGTH_SHORT).show();
            return;
        }
        new AlertDialog.Builder(requireContext())
            .setTitle("Stop all running games?")
            .setMessage("This closes every active game process to release memory. Saved profile tabs and files remain. Unsaved live progress may be lost.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Stop all", (dialog, which) -> {
                for (SessionAccountStore.Profile profile :
                    SessionAccountStore.list(requireContext())) {
                    if (SessionLaunchManager.isProfileRunning(requireContext(), profile)) {
                        SessionLaunchManager.stopProfile(requireContext(), profile.id);
                    }
                }
                handler.postDelayed(() -> {
                    renderProfiles();
                    updateMetrics();
                }, 900L);
            }).show();
    }

    private void openLibrary(String profileId) {
        getParentFragmentManager().beginTransaction()
            .replace(R.id.container, GameLibraryFragment.newInstance(profileId, null))
            .addToBackStack("roledeck-game-vault")
            .commit();
    }

    private float appRamMb() {
        ActivityManager manager = (ActivityManager)
            requireContext().getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) return 0f;
        try {
            List<ActivityManager.RunningAppProcessInfo> processes = manager.getRunningAppProcesses();
            java.util.ArrayList<Integer> pids = new java.util.ArrayList<>();
            String appId = requireContext().getPackageName();
            if (processes != null) {
                for (ActivityManager.RunningAppProcessInfo process : processes) {
                    if (process.processName != null &&
                        (process.processName.equals(appId) ||
                         process.processName.startsWith(appId + ":"))) {
                        pids.add(process.pid);
                    }
                }
            }
            if (pids.isEmpty()) return 0f;
            int[] values = new int[pids.size()];
            for (int i = 0; i < pids.size(); i++) values[i] = pids.get(i);
            long total = 0;
            for (android.os.Debug.MemoryInfo memory : manager.getProcessMemoryInfo(values)) {
                total += memory.getTotalPss();
            }
            return total / 1024f;
        } catch (RuntimeException ignored) {
            return 0f;
        }
    }

    private void showMemoryDetails() {
        ActivityManager manager = (ActivityManager)
            requireContext().getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        if (manager != null) manager.getMemoryInfo(info);
        Runtime runtime = Runtime.getRuntime();
        new AlertDialog.Builder(requireContext())
            .setTitle("RoleDeck resource status")
            .setMessage(String.format(Locale.US,
                "Available device RAM: %.0f MB\nTotal device RAM: %.0f MB\nRoleDeck app RAM (all visible processes): %.0f MB\nMain Java heap: %.0f / %.0f MB\nActive games: %d / %d\nMemory mode: %s\n\nSaved profile tabs do not keep a game process alive. Stop a running game to release its runtime memory. Unsaved in-game progress may be lost when stopped.",
                info.availMem / 1048576f, info.totalMem / 1048576f, appRamMb(),
                (runtime.totalMemory() - runtime.freeMemory()) / 1048576f,
                runtime.maxMemory() / 1048576f,
                SessionLaunchManager.runningCount(requireContext()),
                SessionLaunchManager.maxConcurrentSessions(requireContext()),
                SessionLaunchManager.isLowRamModeEnabled(requireContext()) ? "Low RAM priority" : "Balanced"))
            .setPositiveButton(android.R.string.ok, null)
            .show();
    }
}
