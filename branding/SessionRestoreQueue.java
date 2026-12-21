package ru.playsoftware.j2meloader.sessions;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;
import java.io.PrintWriter;
import java.io.StringWriter;

/** Sequential, duplicate-safe restoration queue. Resource denial never discards pending tabs. */
public final class SessionRestoreQueue {
    public enum Result {
        STARTED,
        WAITING_FOR_RESOURCES,
        FAILED,
        COMPLETE
    }

    public interface Starter {
        void start(String profileId) throws Exception;
    }

    private final ArrayDeque<String> pending = new ArrayDeque<>();
    private final LinkedHashSet<String> started = new LinkedHashSet<>();
    private final LinkedHashSet<String> failed = new LinkedHashSet<>();
    private final Map<String, String> failureDetails = new LinkedHashMap<>();

    public SessionRestoreQueue(Iterable<String> profileIds) {
        if (profileIds == null) return;
        LinkedHashSet<String> unique = new LinkedHashSet<>();
        for (String id : profileIds) {
            if (id != null && id.matches("[A-Za-z0-9_-]{1,40}")) unique.add(id);
        }
        pending.addAll(unique);
    }

    public synchronized Result launchNext(boolean resourcesAvailable, Starter starter) {
        if (pending.isEmpty()) return Result.COMPLETE;
        if (!resourcesAvailable) return Result.WAITING_FOR_RESOURCES;
        if (starter == null) throw new IllegalArgumentException("starter is null");

        String id = pending.removeFirst();
        try {
            starter.start(id);
            started.add(id);
            return Result.STARTED;
        } catch (Exception failure) {
            failed.add(id);
            StringWriter trace = new StringWriter();
            failure.printStackTrace(new PrintWriter(trace));
            failureDetails.put(id, trace.toString());
            return Result.FAILED;
        }
    }

    public synchronized boolean hasPending() { return !pending.isEmpty(); }
    public synchronized int pendingCount() { return pending.size(); }

    public synchronized List<String> pendingProfileIds() {
        return Collections.unmodifiableList(new ArrayList<>(pending));
    }

    public synchronized List<String> startedProfileIds() {
        return Collections.unmodifiableList(new ArrayList<>(started));
    }

    public synchronized List<String> failedProfileIds() {
        return Collections.unmodifiableList(new ArrayList<>(failed));
    }

    /** Full original stack trace retained for diagnostics; no exception is silently discarded. */
    public synchronized Map<String, String> failureDetails() {
        return Collections.unmodifiableMap(new LinkedHashMap<>(failureDetails));
    }

    public synchronized String failureDetail(String profileId) {
        return failureDetails.get(profileId);
    }
}
