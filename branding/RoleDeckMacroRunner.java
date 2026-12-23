package ru.playsoftware.j2meloader.sessions;

import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.KeyEvent;
import android.widget.Toast;

import javax.microedition.shell.MicroActivity;

import java.util.List;

/** Plays a bounded sequence only after the user explicitly chooses Play profile macro. */
public final class RoleDeckMacroRunner {
    private RoleDeckMacroRunner() { }

    public static boolean play(MicroActivity activity, String sequence, int delayMs) {
        final List<String> keys;
        final int delay;
        try {
            keys = ProfileOptionsPolicy.parseMacro(sequence);
            delay = ProfileOptionsPolicy.normalizeMacroDelay(delayMs);
        } catch (IllegalArgumentException invalid) {
            Toast.makeText(activity, invalid.getMessage(), Toast.LENGTH_LONG).show();
            return false;
        }
        if (keys.isEmpty()) {
            Toast.makeText(activity, "No macro is configured for this profile.", Toast.LENGTH_SHORT).show();
            return false;
        }

        Handler handler = new Handler(Looper.getMainLooper());
        for (int i = 0; i < keys.size(); i++) {
            final int keyCode = keyCode(keys.get(i));
            handler.postDelayed(() -> {
                if (activity.isFinishing() || activity.isDestroyed()) return;
                long down = SystemClock.uptimeMillis();
                activity.dispatchKeyEvent(new KeyEvent(down, down, KeyEvent.ACTION_DOWN, keyCode, 0));
                long up = SystemClock.uptimeMillis();
                activity.dispatchKeyEvent(new KeyEvent(down, up, KeyEvent.ACTION_UP, keyCode, 0));
            }, (long) i * delay);
        }
        Toast.makeText(activity, "Playing " + keys.size() + " configured key press(es).",
            Toast.LENGTH_SHORT).show();
        return true;
    }

    private static int keyCode(String token) {
        switch (token) {
            case "UP": return KeyEvent.KEYCODE_DPAD_UP;
            case "DOWN": return KeyEvent.KEYCODE_DPAD_DOWN;
            case "LEFT": return KeyEvent.KEYCODE_DPAD_LEFT;
            case "RIGHT": return KeyEvent.KEYCODE_DPAD_RIGHT;
            case "FIRE": return KeyEvent.KEYCODE_DPAD_CENTER;
            case "A": return KeyEvent.KEYCODE_BUTTON_A;
            case "B": return KeyEvent.KEYCODE_BUTTON_B;
            case "SOFT_LEFT": return KeyEvent.KEYCODE_SOFT_LEFT;
            case "SOFT_RIGHT": return KeyEvent.KEYCODE_SOFT_RIGHT;
            default:
                return KeyEvent.KEYCODE_0 + (token.charAt(0) - '0');
        }
    }
}
