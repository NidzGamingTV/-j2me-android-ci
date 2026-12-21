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
import javax.microedition.shell.MicroActivity;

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
        // Compact NRO-style deck: a low-profile navy rail with one green active tab.
        strip.setBackground(background(Color.rgb(15, 25, 42), Color.rgb(37, 55, 80)));
        strip.setClickable(true);
        strip.setFocusable(false);
        strip.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
        strip.setElevation(dp(18));
        tabs = new LinearLayout(context);
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setGravity(Gravity.CENTER_VERTICAL);
        tabs.setClipChildren(false);
        tabs.setClipToPadding(false);
        tabs.setPadding(dp(4), dp(2), dp(4), dp(2));
        strip.addView(tabs, new HorizontalScrollView.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT));
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, dp(34), Gravity.TOP);
        params.setMargins(dp(3), dp(2), dp(3), 0);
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
    }

    public void refresh() {
        if (tabs == null || strip == null) return;
        List<SessionAccountStore.Profile> profiles = SessionAccountStore.list(context);
        List<String> ids = new ArrayList<>(profiles.size());
        for (SessionAccountStore.Profile profile : profiles) {
            ids.add(profile.id);
        }

        // ContentObserver updates rebuild only when profile IDs/order actually change.
        // Existing chips stay attached for ordinary selection-state refreshes.
        if (!ids.equals(displayedProfileIds) || managerTab == null || addTab == null) {
            rebuildTabs(profiles, ids);
        }
        updateTabStates(profiles);
    }

    private void rebuildTabs(List<SessionAccountStore.Profile> profiles, List<String> ids) {
        final int previousScroll = strip.getScrollX();
        tabs.removeAllViews();
        profileTabs.clear();

        managerTab = chip("Manager", false, Color.rgb(62, 79, 101));
        managerTab.setContentDescription("Return to the RoleDeck Manager menu");
        managerTab.setOnClickListener(v ->
            SessionLaunchManager.requestSessionHub(context, selectedProfileId()));
        tabs.addView(managerTab);

        for (SessionAccountStore.Profile profile : profiles) {
            final String profileId = profile.id;
            TextView tab = chip(profile.name, false, Color.rgb(22, 47, 63));
            tab.setOnClickListener(v -> {
                // In worker-host mode this is a render-focus selection only.
                // Do not route through the legacy RoleSlot task switcher.
                if (context instanceof MicroActivity) {
                    SessionWorkerHostController controller =
                        ((MicroActivity) context).getWorkerHostController();
                    if (controller != null) {
                        ((MicroActivity) context).openRoleDeckProfile(profileId);
                        return;
                    }
                }
                String activeProfileId = RoleSessionContext.getProfileId();
                if (!profileId.equals(activeProfileId)) {
                    SessionLaunchManager.openProfile(context, profileId);
                }
            });
            profileTabs.put(profileId, tab);
            tabs.addView(tab);
        }

        addTab = chip("+ Add", false, Color.rgb(23, 37, 59));
        addTab.setContentDescription("Create a new RoleDeck profile");
        addTab.setOnClickListener(v -> SessionLaunchManager.requestNewProfile(context));
        tabs.addView(addTab);

        displayedProfileIds = new ArrayList<>(ids);
        strip.post(() -> {
            if (strip != null) strip.scrollTo(previousScroll, 0);
        });
    }

    private void updateTabStates(List<SessionAccountStore.Profile> profiles) {
        String selectedId = selectedProfileId();
        for (SessionAccountStore.Profile profile : profiles) {
            TextView tab = profileTabs.get(profile.id);
            if (tab == null) continue;
            boolean selected = profile.id.equals(selectedId);
            tab.setText(profile.name);
            tab.setSelected(selected);
            tab.setTextColor(selected ? Color.WHITE : Color.rgb(177, 190, 209));
            tab.setBackground(background(
                selected ? Color.rgb(12, 145, 89) : Color.rgb(23, 37, 59),
                selected ? Color.rgb(61, 211, 139) : Color.rgb(39, 59, 86)));
            tab.setContentDescription(
                "Switch to profile " + profile.name + (selected ? ", current profile" : ""));
            if (selected) keepSelectedTabVisible(tab);
        }
    }

    private String selectedProfileId() {
        if (context instanceof MicroActivity) {
            SessionWorkerHostController controller =
                ((MicroActivity) context).getWorkerHostController();
            if (controller != null && controller.activeProfileId() != null) {
                return controller.activeProfileId();
            }
        }
        return RoleSessionContext.getProfileId();
    }

    /** Keep the active profile tab in view when the deck contains more tabs than fit. */
    private void keepSelectedTabVisible(TextView tab) {
        if (tab == null || strip == null) return;
        tab.post(() -> {
            if (strip == null) return;
            int scrollX = strip.getScrollX();
            int viewportRight = scrollX + strip.getWidth();
            int tabLeft = tab.getLeft();
            int tabRight = tab.getRight();
            if (tabLeft < scrollX) {
                strip.scrollTo(Math.max(0, tabLeft - dp(4)), 0);
            } else if (tabRight > viewportRight) {
                strip.scrollTo(Math.max(0, tabRight - strip.getWidth() + dp(4)), 0);
            }
        });
    }

    private TextView chip(String value, boolean selected, int color) {
        TextView view = new TextView(context);
        view.setText(value);
        view.setTextColor(Color.WHITE);
        view.setTextSize(11);
        view.setSingleLine(true);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setGravity(Gravity.CENTER);
        view.setMinWidth(dp(60));
        view.setMinHeight(dp(28));
        view.setPadding(dp(9), 0, dp(9), 0);
        view.setFocusable(true);
        view.setClickable(true);
        view.setEnabled(true);
        view.setSoundEffectsEnabled(true);
        view.setBackground(background(
            color, selected ? Color.rgb(44, 214, 184) : Color.rgb(47, 83, 100)));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, dp(28));
        lp.setMargins(dp(2), 0, dp(2), 0);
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
