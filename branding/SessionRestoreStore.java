package ru.playsoftware.j2meloader.sessions;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * Crash-safe, cross-process snapshot of live worker tabs.
 *
 * The snapshot lives in app-private files and is protected by an OS file lock,
 * because the Manager and the single :midlet host run in different Android
 * processes. Profile/game/RMS data remains in its existing store.
 */
public final class SessionRestoreStore {
    private static final Object PROCESS_LOCK = new Object();
    private static final String FILE_NAME = "live-workers.json";
    private static final String LOCK_NAME = "live-workers.lock";
    private static final int FORMAT_VERSION = 1;

    public static final class Snapshot {
        public final List<String> profileIds;
        public final String activeProfileId;
        public final boolean suppressNextRestore;

        private Snapshot(List<String> ids, String active, boolean suppress) {
            profileIds = Collections.unmodifiableList(new ArrayList<>(ids));
            activeProfileId = active;
            suppressNextRestore = suppress;
        }

        public boolean isEmpty() { return profileIds.isEmpty(); }
    }

    private interface Mutation {
        void apply(LinkedHashSet<String> ids, JSONObject state) throws Exception;
    }

    private SessionRestoreStore() { }

    public static Snapshot snapshot(Context context) {
        if (context == null) return empty();
        return withLock(context, (ids, state) -> { });
    }

    /** Record a fully initialized worker. Failed startup never reaches this method. */
    public static void markRunning(Context context, String profileId) {
        final String id = requireId(profileId);
        withLock(context, (ids, state) -> {
            ids.add(id);
            state.put("activeProfileId", id);
        });
    }

    public static void setActive(Context context, String profileId) {
        final String id = requireId(profileId);
        withLock(context, (ids, state) -> {
            ids.add(id);
            state.put("activeProfileId", id);
        });
    }

    /**
     * Record a stopped worker without removing its saved tab. The app restores
     * all profiles with valid game assignments on next launch; only deleting
     * the profile removes it from that restore set.
     */
    public static void markStopped(Context context, String profileId) {
        if (context == null || profileId == null) return;
        final String id;
        try { id = requireId(profileId); }
        catch (IllegalArgumentException ignored) { return; }
        withLock(context, (ids, state) -> {
            if (ids.contains(id)) {
                state.put("lastStoppedProfileId", id);
                state.put("lastStoppedAt", System.currentTimeMillis());
            }
        });
    }

    /** Explicit user Stop-all; host Activity destruction uses a preserving shutdown instead. */
    public static void clearAll(Context context) {
        if (context == null) return;
        withLock(context, (ids, state) -> {
            ids.clear();
            state.put("activeProfileId", "");
        });
    }

    /** Prevent auto-restore from stealing focus when Manager was opened from a live game. */
    public static void markManagerNavigation(Context context) {
        if (context == null) return;
        withLock(context, (ids, state) -> state.put("suppressNextRestore", true));
    }

    /** Consume the one-shot Manager-navigation marker across the :main and :midlet processes. */
    public static boolean consumeManagerNavigation(Context context) {
        if (context == null) return false;
        final boolean[] consumed = {false};
        withLock(context, (ids, state) -> {
            consumed[0] = state.optBoolean("suppressNextRestore", false);
            state.put("suppressNextRestore", false);
        });
        return consumed[0];
    }

    private static Snapshot withLock(Context context, Mutation mutation) {
        if (context == null) return empty();
        synchronized (PROCESS_LOCK) {
            File directory = new File(context.getFilesDir(), "roledeck-session");
            if (!directory.isDirectory() && !directory.mkdirs()) return empty();
            File lockFile = new File(directory, LOCK_NAME);
            File snapshotFile = new File(directory, FILE_NAME);
            try (RandomAccessFile lockStream = new RandomAccessFile(lockFile, "rw");
                 FileChannel channel = lockStream.getChannel();
                 FileLock ignored = channel.lock()) {
                JSONObject state = readState(snapshotFile);
                LinkedHashSet<String> ids = readIds(state);
                try {
                    mutation.apply(ids, state);
                } catch (Exception failure) {
                    throw new IllegalStateException("cannot update session restore snapshot", failure);
                }
                // Snapshot reads use the same path, so every successful call commits the latest state.
                writeState(snapshotFile, state, ids);
                String active = state.optString("activeProfileId", "");
                if (!ids.contains(active)) active = ids.isEmpty() ? "" : last(ids);
                return new Snapshot(new ArrayList<>(ids), active.isEmpty() ? null : active,
                    state.optBoolean("suppressNextRestore", false));
            } catch (IOException failure) {
                throw new IllegalStateException("cannot access session restore snapshot", failure);
            }
        }
    }

    private static JSONObject readState(File file) {
        if (!file.isFile()) return new JSONObject();
        try (FileInputStream input = new FileInputStream(file)) {
            long length = file.length();
            if (length <= 0 || length > 256 * 1024) return new JSONObject();
            byte[] bytes = new byte[(int) length];
            int offset = 0;
            while (offset < bytes.length) {
                int count = input.read(bytes, offset, bytes.length - offset);
                if (count < 0) break;
                offset += count;
            }
            if (offset != bytes.length) return new JSONObject();
            JSONObject result = new JSONObject(new String(bytes, StandardCharsets.UTF_8));
            if (result.optInt("version", FORMAT_VERSION) != FORMAT_VERSION) return new JSONObject();
            return result;
        } catch (Exception invalid) {
            // Corrupt metadata must never affect profile rows or user save files.
            return new JSONObject();
        }
    }

    private static LinkedHashSet<String> readIds(JSONObject state) {
        LinkedHashSet<String> ids = new LinkedHashSet<>();
        JSONArray array = state.optJSONArray("profileIds");
        if (array == null) return ids;
        for (int i = 0; i < array.length(); i++) {
            String value = array.optString(i, "");
            if (isValidId(value)) ids.add(value);
        }
        return ids;
    }

    private static void writeState(File target, JSONObject state, Set<String> ids) throws IOException {
        JSONArray array = new JSONArray();
        for (String id : ids) array.put(id);
        try {
            state.put("version", FORMAT_VERSION);
            state.put("profileIds", array);
        } catch (Exception impossible) {
            throw new IOException("cannot serialize session restore snapshot", impossible);
        }
        File temporary = new File(target.getParentFile(), FILE_NAME + ".tmp");
        byte[] bytes = state.toString().getBytes(StandardCharsets.UTF_8);
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            output.write(bytes);
            output.getFD().sync();
        }
        try {
            Files.move(temporary.toPath(), target.toPath(),
                StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException atomicMoveUnavailable) {
            if (target.exists() && !target.delete()) {
                throw new IOException("cannot replace previous session snapshot", atomicMoveUnavailable);
            }
            if (!temporary.renameTo(target)) {
                throw new IOException("cannot commit session snapshot", atomicMoveUnavailable);
            }
        }
    }

    private static String requireId(String value) {
        if (!isValidId(value)) throw new IllegalArgumentException("invalid profile ID");
        return value;
    }

    private static boolean isValidId(String value) {
        return value != null && value.matches("[A-Za-z0-9_-]{1,40}");
    }

    private static String last(Set<String> values) {
        String result = "";
        for (String value : values) result = value;
        return result;
    }

    private static Snapshot empty() {
        return new Snapshot(Collections.emptyList(), null, false);
    }
}
