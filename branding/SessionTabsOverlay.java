package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.database.ContentObserver;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import javax.microedition.shell.RoleSessionContext;

/**
 * Stable, accessible in-game tab strip for switching between saved RoleDeck profiles.
 *
 * Status refreshes update existing chips in-place. They do not detach/recreate
 * clickable views while a user may be pressing a profile tab.
 */
public final class SessionTabsOverlay {
    private final Context context;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Map<String, TextView> profileTabs = new LinkedHashMap<>();
    private FrameLayout root;
    private HorizontalScrollView strip;
    private LinearLayout tabs;
    private TextView managerTab;
    private TextView addTab;
    private ContentObserver observer;
    private List<String> displayedProfileIds = Collections.emptyList();

    private final Runnable statusTicker = new Runnable() {
        @Override public void run() {
            if (strip == null) return;
            refresh();
            handler.postDelayed(this, 5000L);
        }
    };

    public SessionTabsOverlay(Context context) {
        this.context = context;
    }

    public void attach(FrameLayout parent) {
        if (parent == null || strip != null) return;
        root = parent;
        strip = new HorizontalScrollView(context);
        strip.setHorizontalScrollBarEnabled(false);
        strip.setFillViewport(false);
        strip.setClipToPadding(false);
        strip.setBackground(background(Color.argb(242, 7, 19, 29), Color.rgb(44, 214, 184)));
        strip.setClickable(true);
        strip.setFocusable(false);
        strip.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
        strip.setElevation(dp(32));
        tabs = new LinearLayout(context);
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setGravity(Gravity.CENTER_VERTICAL);
        tabs.setClipChildren(false);
        tabs.setClipToPadding(false);
        tabs.setPadding(dp(5), dp(3), dp(5), dp(3));
        strip.addView(tabs, new HorizontalScrollView.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT));
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, dp(56), Gravity.TOP);
        params.setMargins(dp(4), dp(3), dp(4), 0);
        root.addView(strip, params);
        strip.bringToFront();
        root.requestLayout();
        root.invalidate();
        observer = new ContentObserver(handler) {
            @Override public void onChange(boolean selfChange) {
                refresh();
            }
        };
        context.getContentResolver().registerContentObserver(
            SessionAccountProvider.contentUri(context), true, observer);
        refresh();
        handler.postDelayed(statusTicker, 5000L);
    }

    public void refresh() {
        if (tabs == null || strip == null) return;
        List<SessionAccountStore.Profile> profiles = SessionAccountStore.list(context);
        List<String> ids = new ArrayList<>(profiles.size());
        for (SessionAccountStore.Profile profile : profiles) {
            ids.add(profile.id);
        }

        // Rebuild only when the actual profile list/order changes. A five-second
        // running-status refresh must never detach a tab during ACTION_DOWN/UP.
        if (!ids.equals(displayedProfileIds) || managerTab == null || addTab == null) {
            rebuildTabs(profiles, ids);
        }
        updateTabStates(profiles);
    }

    private void rebuildTabs(List<SessionAccountStore.Profile> profiles, List<String> ids) {
        final int previousScroll = strip.getScrollX();
        tabs.removeAllViews();
        profileTabs.clear();

        managerTab = chip("Manager", false, Color.rgb(24, 112, 91));
        managerTab.setContentDescription("Return to the RoleDeck Manager menu");
        managerTab.setOnClickListener(v ->
            SessionLaunchManager.requestSessionHub(context, RoleSessionContext.getProfileId()));
        tabs.addView(managerTab);

        for (SessionAccountStore.Profile profile : profiles) {
            final String profileId = profile.id;
            TextView tab = chip(profile.name, false, Color.rgb(22, 47, 63));
            tab.setOnClickListener(v -> {
                String activeProfileId = RoleSessionContext.getProfileId();
                if (!profileId.equals(activeProfileId)) {
                    SessionLaunchManager.openProfile(context, profileId);
                }
            });
            profileTabs.put(profileId, tab);
            tabs.addView(tab);
        }

        addTab = chip("+ Add", false, Color.rgb(25, 105, 93));
        addTab.setContentDescription("Create a new RoleDeck profile");
        addTab.setOnClickListener(v -> SessionLaunchManager.requestNewProfile(context));
        tabs.addView(addTab);

        displayedProfileIds = new ArrayList<>(ids);
        strip.post(() -> {
            if (strip != null) strip.scrollTo(previousScroll, 0);
        });
    }

    private void updateTabStates(List<SessionAccountStore.Profile> profiles) {
        String selectedId = RoleSessionContext.getProfileId();
        for (SessionAccountStore.Profile profile : profiles) {
            TextView tab = profileTabs.get(profile.id);
            if (tab == null) continue;
            boolean selected = profile.id.equals(selectedId);
            boolean running = SessionLaunchManager.isProfileRunning(context, profile);
            tab.setText((running ? "● " : "○ ") + profile.name);
            tab.setSelected(selected);
            tab.setBackground(background(
                selected ? Color.rgb(25, 135, 121) : Color.rgb(22, 47, 63),
                selected ? Color.rgb(44, 214, 184) : Color.rgb(47, 83, 100)));
            tab.setContentDescription(
                "Switch to profile " + profile.name + (selected ? ", current profile" : ""));
        }
    }

    private TextView chip(String value, boolean selected, int color) {
        TextView view = new TextView(context);
        view.setText(value);
        view.setTextColor(Color.WHITE);
        view.setTextSize(12);
        view.setSingleLine(true);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setGravity(Gravity.CENTER);
        view.setMinWidth(dp(88));
        view.setMinHeight(dp(48));
        view.setPadding(dp(11), 0, dp(11), 0);
        view.setFocusable(true);
        view.setClickable(true);
        view.setEnabled(true);
        view.setSoundEffectsEnabled(true);
        view.setBackground(background(
            color, selected ? Color.rgb(44, 214, 184) : Color.rgb(47, 83, 100)));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, dp(48));
        lp.setMargins(dp(3), 0, dp(3), 0);
        view.setLayoutParams(lp);
        return view;
    }

    private GradientDrawable background(int fill, int stroke) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fill);
        drawable.setCornerRadius(dp(9));
        drawable.setStroke(dp(1), stroke);
        return drawable;
    }

    private int dp(float value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    public void detach() {
        handler.removeCallbacks(statusTicker);
        if (observer != null) {
            context.getContentResolver().unregisterContentObserver(observer);
            observer = null;
        }
        if (root != null && strip != null) root.removeView(strip);
        profileTabs.clear();
        displayedProfileIds = Collections.emptyList();
        managerTab = null;
        addTab = null;
        strip = null;
        tabs = null;
        root = null;
    }
}
