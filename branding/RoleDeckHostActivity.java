package ru.playsoftware.j2meloader.sessions;

import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;

import android.os.Bundle;

import androidx.annotation.Nullable;

import java.io.File;
import java.io.IOException;

import javax.microedition.shell.MicroActivity;

import ru.playsoftware.j2meloader.MainActivity;
import ru.playsoftware.j2meloader.config.Config;
import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge.LaunchSpec;

/**
 * Default-process RoleDeck host Activity.
 *
 * Legacy MicroActivity remains in the isolated :midlet process. This separate
 * manifest component has no process override and inherits the application's
 * default process. It owns the worker controller but does not start MIDlets.
 */
public final class RoleDeckHostActivity extends MicroActivity {
    private static final String EXTRA_PROFILE_ID = "roledeck.host.profile_id";
    private static final String EXTRA_GAME_DIRECTORY = "roledeck.host.game_directory";
    private static final String EXTRA_MIDLET_CLASS = "roledeck.host.midlet_class";
    private static final String EXTRA_PREPARE_ONLY = "roledeck.host.prepare_only";

    private static final String FACTORY_CLASS =
        "javax.microedition.shell.RoleDeckMidletWorkerFactory";
    private static final int INK = Color.rgb(15, 23, 42);
    private static final int ACCENT = Color.rgb(45, 212, 191);
    private static final int MUTED = Color.rgb(148, 163, 184);

    private SessionWorkerHostController controller;
    private TextView statusView;

    public static Intent createHostIntent(Context context) {
        Intent intent = new Intent(context, RoleDeckHostActivity.class);
        intent.putExtra(MicroActivity.EXTRA_ROLEDECK_HOST_MODE, true);
        return intent;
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
        processExplicitPrepareRequest(hostIntent);
    }

    private void renderHostLanding() {
        if (binding == null || binding.displayableContainer == null) {
            throw new IllegalStateException("RoleDeck worker host layout is unavailable");
        }
        binding.displayableContainer.removeAllViews();

        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(24), dp(24), dp(24), dp(24));
        panel.setBackgroundColor(INK);

        TextView title = new TextView(this);
        title.setText("ROLEDECK SESSION HOST");
        title.setTextColor(Color.WHITE);
        title.setTextSize(20);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);

        statusView = new TextView(this);
        statusView.setText(
            "Shared-process host initialized.\n"
            + "Live worker launch remains disabled until Android ART and "
            + "two-game acceptance tests pass.");
        statusView.setTextColor(MUTED);
        statusView.setTextSize(14);
        statusView.setGravity(Gravity.CENTER);
        statusView.setPadding(0, dp(14), 0, dp(20));

        TextView back = new TextView(this);
        back.setText("RETURN TO SESSION MANAGER");
        back.setTextColor(INK);
        back.setTextSize(11);
        back.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        back.setGravity(Gravity.CENTER);
        back.setPadding(dp(18), dp(13), dp(18), dp(13));
        android.graphics.drawable.GradientDrawable background =
            new android.graphics.drawable.GradientDrawable();
        background.setColor(ACCENT);
        background.setCornerRadius(dp(12));
        back.setBackground(background);
        back.setOnClickListener(v -> returnToManager());

        panel.addView(title, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        panel.addView(statusView, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        panel.addView(back, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        binding.displayableContainer.addView(panel,
            new android.widget.FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        if (getSupportActionBar() != null) {
            getSupportActionBar().setTitle("RoleDeck Session Host");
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
        String selectedMain = mainClassName.trim();

        SessionWorkerProfilePaths paths = SessionWorkerProfilePaths.resolve(
            profileId, new File(Config.getEmulatorDir()), convertedGameDirectory);
        File optimizedDirectory = paths.optimizedDirectory(getCodeCacheDir());

        return paths.launchSpec(
            FACTORY_CLASS,
            selectedMain,
            optimizedDirectory,
            getApplicationInfo().nativeLibraryDir);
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

    private void returnToManager() {
        Intent intent = new Intent(this, MainActivity.class);
        intent.addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(intent);
    }

    @Override
    public void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        processExplicitPrepareRequest(intent);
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
