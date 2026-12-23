package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;

import javax.microedition.shell.RoleSessionContext;

/**
 * Minimal in-game route back to the external RoleDeck Manager.
 *
 * The Manager owns the only Multi-Role Deck. An individual game screen does
 * not render another Profile picker or an Add Profile control.
 */
public final class SessionTabsOverlay {
    private final Context context;
    private FrameLayout root;
    private TextView managerButton;

    public SessionTabsOverlay(Context context) {
        this.context = context;
    }

    public void attach(FrameLayout parent) {
        if (parent == null || managerButton != null) return;
        root = parent;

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
            "Open Manager. All saved game Profiles and Multi-Role controls are managed there.");
        managerButton.setBackground(background(
            Color.rgb(15, 25, 42), Color.rgb(44, 214, 184)));
        managerButton.setElevation(dp(18));
        managerButton.setOnClickListener(view ->
            SessionLaunchManager.requestSessionHub(
                context, RoleSessionContext.getProfileId()));

        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT, dp(34),
            Gravity.TOP | Gravity.START);
        params.setMargins(dp(5), dp(4), dp(5), 0);
        root.addView(managerButton, params);
        managerButton.bringToFront();
        root.requestLayout();
        root.invalidate();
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
        if (root != null && managerButton != null) {
            root.removeView(managerButton);
        }
        managerButton = null;
        root = null;
    }
}
