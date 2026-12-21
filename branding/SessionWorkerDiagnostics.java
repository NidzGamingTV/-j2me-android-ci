package ru.playsoftware.j2meloader.sessions;

import android.content.Context;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.Map;

/** Small app-private diagnostics log for worker startup failures. */
public final class SessionWorkerDiagnostics {
    private static final String FILE_NAME = "roledeck-worker-diagnostics.txt";
    private static final int MAX_BYTES = 256 * 1024;
    private static final Object LOCK = new Object();

    private SessionWorkerDiagnostics() { }

    public static void append(Context context, String profileId, String details) {
        if (context == null || details == null || details.trim().isEmpty()) return;
        synchronized (LOCK) {
            try {
                File directory = context.getFilesDir();
                if (directory == null) return;
                File file = new File(directory, FILE_NAME);
                String stamp = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS",
                    Locale.US).format(new Date());
                String block = "\n=== " + stamp + " | profile=" + safe(profileId)
                    + " ===\n" + details + "\n";
                byte[] bytes = block.getBytes(StandardCharsets.UTF_8);
                try (FileOutputStream out = new FileOutputStream(file, true)) {
                    out.write(bytes);
                    out.flush();
                }
                trim(file);
            } catch (Exception ignored) {
                // Diagnostics must never become another cause of a worker launch failure.
            }
        }
    }

    public static void appendFailures(Context context, Map<String, String> failures) {
        if (failures == null) return;
        for (Map.Entry<String, String> entry : failures.entrySet()) {
            append(context, entry.getKey(), entry.getValue());
        }
    }

    public static String read(Context context) {
        if (context == null) return "";
        synchronized (LOCK) {
            File directory = context.getFilesDir();
            if (directory == null) return "";
            File file = new File(directory, FILE_NAME);
            if (!file.isFile()) return "";
            StringBuilder text = new StringBuilder();
            try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                    new FileInputStream(file), StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    text.append(line).append('\n');
                }
            } catch (Exception ignored) {
                return "";
            }
            return text.toString();
        }
    }

    private static void trim(File file) {
        if (!file.isFile() || file.length() <= MAX_BYTES) return;
        try (FileInputStream in = new FileInputStream(file)) {
            long skip = file.length() - (MAX_BYTES / 2);
            while (skip > 0) {
                long count = in.skip(skip);
                if (count <= 0) break;
                skip -= count;
            }
            byte[] tail = new byte[(int) Math.min(file.length(), MAX_BYTES / 2)];
            int size = 0;
            while (size < tail.length) {
                int count = in.read(tail, size, tail.length - size);
                if (count < 0) break;
                size += count;
            }
            try (FileOutputStream out = new FileOutputStream(file, false)) {
                out.write(tail, 0, size);
            }
        } catch (Exception ignored) {
            // Keep the current log if trimming fails.
        }
    }

    private static String safe(String value) {
        return value == null ? "unknown" : value.replace('\n', '_').replace('\r', '_');
    }
}
