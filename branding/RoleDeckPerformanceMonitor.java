package ru.playsoftware.j2meloader.sessions;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.appcompat.app.ActionBar;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.widget.Toolbar;

import java.util.Locale;

import javax.microedition.lcdui.Canvas;
import javax.microedition.shell.RoleSessionContext;

/**
 * Unified RoleDeck game toolbar: MIDlet identity on the left and compact live
 * FPS/process-RAM/thermal telemetry in the same row. No overlay floats above
 * the game's drawable area.
 */
public final class RoleDeckPerformanceMonitor {
    private static volatile boolean enabled;
    private static Activity activity;
    private static Toolbar toolbar;
    private static LinearLayout header;
    private static TextView titleView;
    private static TextView chip;
    private static Handler handler;
    private static final int INTERVAL_MS = 2000;

    private static final Runnable REFRESH = new Runnable() {
        @Override public void run() {
            if (!enabled || chip == null || activity == null) return;

            int lane = RoleSessionContext.getRoleLane();
            SessionRuntimeMonitor.Snapshot snapshot = SessionRuntimeMonitor.capture(activity);
            long pssKb = lane > 0 ? snapshot.lanePssKb(lane) : 0L;
            String ram = pssKb > 0
                ? String.format(Locale.US, "%.0f", pssKb / 1024f)
                : "--";
            int fps = Canvas.getRecentFps();
            String thermal = shortThermal(snapshot.thermalLabel());

            chip.setText(String.format(Locale.US, "%d FPS · %s MB · %s", fps, ram, thermal));
            chip.setContentDescription(String.format(Locale.US,
                "Estimated %d frames per second, this game process uses about %s megabytes of PSS, thermal status %s",
                fps, ram, snapshot.thermalLabel()));
            if (handler != null) handler.postDelayed(this, INTERVAL_MS);
        }
    };

    private RoleDeckPerformanceMonitor() { }

    public static void setEnabled(boolean value) {
        enabled = value;
        if (chip != null) chip.setVisibility(value ? View.VISIBLE : View.GONE);
        if (value) resume();
        else pause();
    }

    public static boolean isEnabled() { return enabled; }

    public static void attach(Activity owner, Toolbar target, String initialTitle) {
        if (owner == null || target == null) return;
        detach();

        activity = owner;
        toolbar = target;
        handler = new Handler(Looper.getMainLooper());

        toolbar.setBackground(toolbarBackground(owner));
        toolbar.setContentInsetsRelative(dp(owner, 10), dp(owner, 8));
        toolbar.setMinimumHeight(dp(owner, 50));
        toolbar.setElevation(dp(owner, 5));
        toolbar.setTitleTextColor(Color.WHITE);

        header = new LinearLayout(owner);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setClipChildren(false);
        header.setClipToPadding(false);

        View accent = new View(owner);
        GradientDrawable accentBackground = new GradientDrawable();
        accentBackground.setColor(Color.rgb(44, 214, 183));
        accentBackground.setCornerRadius(dp(owner, 2));
        accent.setBackground(accentBackground);
        LinearLayout.LayoutParams accentParams = new LinearLayout.LayoutParams(
            dp(owner, 3), dp(owner, 23));
        accentParams.setMarginEnd(dp(owner, 8));
        header.addView(accent, accentParams);

        titleView = new TextView(owner);
        titleView.setText(initialTitle == null || initialTitle.trim().isEmpty()
            ? owner.getTitle() : initialTitle);
        titleView.setTextColor(Color.rgb(244, 250, 255));
        titleView.setTextSize(15.5f);
        titleView.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        titleView.setSingleLine(true);
        titleView.setEllipsize(TextUtils.TruncateAt.END);
        titleView.setGravity(Gravity.CENTER_VERTICAL);
        titleView.setIncludeFontPadding(false);
        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.MATCH_PARENT, 1f);
        titleParams.setMarginEnd(dp(owner, 6));
        header.addView(titleView, titleParams);

        chip = new TextView(owner);
        chip.setTextColor(Color.rgb(224, 255, 247));
        chip.setTextSize(8.5f);
        chip.setTypeface(Typeface.create("sans-serif-monospace", Typeface.BOLD));
        chip.setSingleLine(true);
        chip.setEllipsize(TextUtils.TruncateAt.END);
        chip.setGravity(Gravity.CENTER);
        chip.setPadding(dp(owner, 7), 0, dp(owner, 7), 0);
        chip.setMinWidth(dp(owner, 108));
        chip.setMaxWidth(dp(owner, 146));
        chip.setVisibility(enabled ? View.VISIBLE : View.GONE);
        chip.setBackground(chipBackground(owner));
        LinearLayout.LayoutParams chipParams = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, dp(owner, 30));
        header.addView(chip, chipParams);

        if (owner instanceof AppCompatActivity) {
            ActionBar actionBar = ((AppCompatActivity) owner).getSupportActionBar();
            if (actionBar != null) {
                actionBar.setDisplayShowTitleEnabled(false);
                actionBar.setDisplayShowCustomEnabled(true);
                actionBar.setCustomView(header, new ActionBar.LayoutParams(
                    ActionBar.LayoutParams.MATCH_PARENT,
                    ActionBar.LayoutParams.MATCH_PARENT,
                    Gravity.START | Gravity.CENTER_VERTICAL));
            } else {
                toolbar.addView(header, new Toolbar.LayoutParams(
                    Toolbar.LayoutParams.MATCH_PARENT,
                    Toolbar.LayoutParams.MATCH_PARENT,
                    Gravity.START | Gravity.CENTER_VERTICAL));
            }
        } else {
            toolbar.addView(header, new Toolbar.LayoutParams(
                Toolbar.LayoutParams.MATCH_PARENT,
                Toolbar.LayoutParams.MATCH_PARENT,
                Gravity.START | Gravity.CENTER_VERTICAL));
        }

        if (enabled) resume();
    }

    public static void setTitle(String value) {
        if (titleView != null) {
            titleView.setText(value == null || value.trim().isEmpty() ? "MIDlet" : value);
        }
    }

    public static void onActivityPaused() { pause(); }
    public static void onActivityResumed() { resume(); }

    public static void pause() {
        if (handler != null) handler.removeCallbacks(REFRESH);
    }

    public static void resume() {
        if (!enabled || handler == null || chip == null || activity == null) return;
        handler.removeCallbacks(REFRESH);
        handler.post(REFRESH);
    }

    public static void detach() {
        pause();
        if (activity instanceof AppCompatActivity) {
            ActionBar actionBar = ((AppCompatActivity) activity).getSupportActionBar();
            if (actionBar != null) {
                actionBar.setDisplayShowCustomEnabled(false);
                actionBar.setDisplayShowTitleEnabled(true);
            }
        }
        if (toolbar != null && header != null && header.getParent() == toolbar) {
            toolbar.removeView(header);
        }
        chip = null;
        titleView = null;
        header = null;
        toolbar = null;
        activity = null;
        handler = null;
    }

    private static GradientDrawable toolbarBackground(Activity owner) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(Color.rgb(12, 29, 44));
        drawable.setCornerRadius(dp(owner, 11));
        drawable.setStroke(dp(owner, 1), Color.rgb(44, 103, 119));
        return drawable;
    }

    private static GradientDrawable chipBackground(Activity owner) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(Color.rgb(16, 43, 56));
        drawable.setCornerRadius(dp(owner, 9));
        drawable.setStroke(dp(owner, 1), Color.rgb(44, 168, 148));
        return drawable;
    }

    private static String shortThermal(String value) {
        if ("Normal".equalsIgnoreCase(value)) return "NORM";
        if ("Light".equalsIgnoreCase(value)) return "LIGHT";
        if ("Moderate".equalsIgnoreCase(value)) return "WARM";
        if ("Severe".equalsIgnoreCase(value)
            || "Critical".equalsIgnoreCase(value)
            || "Emergency".equalsIgnoreCase(value)
            || "Shutdown".equalsIgnoreCase(value)) return "HOT";
        return "N/A";
    }

    private static int dp(Activity owner, int value) {
        return Math.round(value * owner.getResources().getDisplayMetrics().density);
    }
}
