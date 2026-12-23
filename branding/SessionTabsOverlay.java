package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.database.ContentObserver;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

import javax.microedition.shell.RoleSessionContext;

/**
 * Compact NRO-style profile rail for quick lane switching.
 *
 * Full Profile creation, setup, ordering and removal remain in the external
 * Manager. All saved Profiles remain in the external Manager. The live game
 * shows profile-name tabs and one Manager return button, not a second
 * Profile-management panel.
 */
public final class SessionTabsOverlay {
    private final Context context;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final List<String> displayedProfileIds = new ArrayList<>();

    private FrameLayout root;
    private TextView managerButton;
    private HorizontalScrollView strip;
    private LinearLayout tabs;
    private ContentObserver profileObserver;

    public SessionTabsOverlay(Context context) {
        this.context = context;
    }

    public void attach(FrameLayout parent) {
        if (parent == null || root != null) return;
        root = parent;

        strip = new HorizontalScrollView(context);
        strip.setHorizontalScrollBarEnabled(false);
        strip.setFillViewport(false);
        strip.setClipToPadding(false);
        strip.setPadding(dp(2), 0, dp(4), 0);
        FrameLayout.LayoutParams stripParams = new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, dp(34), Gravity.TOP);
        // Keep the quick-switch rail beside, not underneath, the pinned Manager button.
        stripParams.setMargins(dp(98), dp(4), dp(4), 0);
        root.addView(strip, stripParams);

        tabs = new LinearLayout(context);
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setGravity(Gravity.CENTER_VERTICAL);
        tabs.setPadding(0, 0, dp(4), 0);
        strip.addView(tabs, new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT,
            FrameLayout.LayoutParams.MATCH_PARENT));
        strip.setElevation(dp(18));
        strip.bringToFront();

        managerButton = new TextView(context);
        managerButton.setText("MANAGER");
        managerButton.setTextColor(Color.WHITE);
        managerButton.setTextSize(10);
        managerButton.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        managerButton.setGravity(Gravity.CENTER);
        managerButton.setSingleLine(true);
        managerButton.setMinWidth(dp(88));
        managerButton.setMinHeight(dp(32));
        managerButton.setPadding(dp(12), dp(5), dp(12), dp(5));
        managerButton.setFocusable(true);
        managerButton.setClickable(true);
        managerButton.setEnabled(true);
        managerButton.setSoundEffectsEnabled(true);
        managerButton.setContentDescription(
            "Open Manager. Create, arrange and manage saved Profiles in the Multi-Role Deck.");
        managerButton.setBackground(background(
            Color.rgb(15, 25, 42), Color.rgb(44, 214, 184)));
        managerButton.setElevation(dp(22));
        managerButton.setOnClickListener(view -> SessionLaunchManager.requestSessionHub(
            context, RoleSessionContext.getProfileId()));

        FrameLayout.LayoutParams managerParams = new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT, dp(34),
            Gravity.TOP | Gravity.START);
        managerParams.setMargins(dp(5), dp(4), dp(5), 0);
        root.addView(managerButton, managerParams);
        managerButton.bringToFront();

        profileObserver = new ContentObserver(mainHandler) {
            @Override public void onChange(boolean selfChange) {
                refresh();
            }
        };
        context.getContentResolver().registerContentObserver(
            SessionAccountProvider.contentUri(context), true, profileObserver);

        refresh();
        root.requestLayout();
        root.invalidate();
    }

    /**
     * Refresh in place when the saved Profile IDs have not changed. This avoids
     * detaching clickable tabs while a profile status/name update is delivered.
     */
    public void refresh() {
        if (root == null || strip == null || tabs == null) return;

        List<SessionAccountStore.Profile> profiles = SessionAccountStore.list(context);
        List<String> ids = new ArrayList<>(profiles.size());
        for (SessionAccountStore.Profile profile : profiles) {
            if (profile != null && profile.id != null) ids.add(profile.id);
        }

        if (ids.equals(displayedProfileIds)) {
            updateTabStates(profiles);
            return;
        }
        rebuildTabs(profiles, ids);
    }

    private void rebuildTabs(List<SessionAccountStore.Profile> profiles, List<String> ids) {
        tabs.removeAllViews();
        displayedProfileIds.clear();
        displayedProfileIds.addAll(ids);

        for (SessionAccountStore.Profile profile : profiles) {
            if (profile == null || profile.id == null) continue;

            TextView view = new TextView(context);
            view.setTextColor(Color.WHITE);
            view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            view.setTextSize(11);
            view.setGravity(Gravity.CENTER);
            view.setSingleLine(true);
            view.setEllipsize(TextUtils.TruncateAt.END);
            view.setMaxWidth(dp(136));
            view.setPadding(dp(9), dp(2), dp(9), dp(2));
            view.setClickable(true);
            view.setFocusable(true);
            view.setEnabled(true);
            view.setMinHeight(dp(28));
            view.setMinWidth(dp(60));
            view.setSoundEffectsEnabled(true);
            view.setTag(profile.id);
            TextView tab = view;
            tab.setText(profile.name);
            tab.setOnClickListener(clicked -> {
                if (!profile.id.equals(RoleSessionContext.getProfileId())) {
                    SessionLaunchManager.openProfile(context, profile.id);
                }
            });

            LinearLayout.LayoutParams tabParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, dp(28));
            tabParams.setMargins(dp(2), dp(1), dp(2), dp(1));
            tabs.addView(view, tabParams);
        }
        updateTabStates(profiles);
    }

    private void updateTabStates(List<SessionAccountStore.Profile> profiles) {
        String activeProfileId = RoleSessionContext.getProfileId();
        int count = Math.min(tabs.getChildCount(), profiles.size());
        for (int i = 0; i < count; i++) {
            SessionAccountStore.Profile profile = profiles.get(i);
            if (profile == null || profile.id == null) continue;

            TextView tab = (TextView) tabs.getChildAt(i);
            tab.setText(profile.name);
            boolean active = profile.id.equals(activeProfileId);
            tab.setBackground(background(
                active ? Color.rgb(12, 145, 89) : Color.rgb(23, 37, 59),
                active ? Color.rgb(82, 239, 192) : Color.rgb(65, 142, 133)));
            tab.setElevation(active ? dp(18) : dp(4));
            tab.setContentDescription(profile.name +
                (active ? ", active profile" : ", switch to this profile"));
            if (active) keepSelectedTabVisible(tab);
        }
    }

    private void keepSelectedTabVisible(View tab) {
        if (strip == null || tab == null) return;
        strip.post(() -> {
            if (strip == null || tab.getParent() != tabs) return;
            int tabLeft = tab.getLeft();
            int tabRight = tab.getRight();
            int visibleLeft = strip.getScrollX();
            int visibleRight = visibleLeft + strip.getWidth();
            if (tabLeft < visibleLeft) {
                strip.scrollTo(Math.max(0, tabLeft - dp(4)), 0);
            } else if (tabRight > visibleRight) {
                strip.scrollTo(Math.max(0, tabRight - strip.getWidth() + dp(4)), 0);
            }
        });
    }

    private GradientDrawable background(int fill, int stroke) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fill);
        drawable.setCornerRadius(dp(8));
        drawable.setStroke(dp(1), stroke);
        return drawable;
    }

    private int dp(float value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    public void detach() {
        if (profileObserver != null) {
            context.getContentResolver().unregisterContentObserver(profileObserver);
            profileObserver = null;
        }
        if (root != null) {
            if (strip != null) root.removeView(strip);
            if (managerButton != null) root.removeView(managerButton);
        }
        displayedProfileIds.clear();
        tabs = null;
        strip = null;
        managerButton = null;
        root = null;
    }
}
