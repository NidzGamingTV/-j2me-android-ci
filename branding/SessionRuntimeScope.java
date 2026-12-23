package ru.playsoftware.j2meloader.sessions;

import java.util.TimerTask;
import java.util.concurrent.Callable;

/**
 * Explicit, nestable binding of one profile's runtime paths to the current
 * thread. Child threads created while a worker callback is bound inherit the
 * same immutable Session context. Threads borrowed from pre-existing pools
 * must still use wrap(...) explicitly; no global proxy or property is changed.
 */
public final class SessionRuntimeScope {
    private static final InheritableThreadLocal<SessionRuntimeContext> CURRENT =
        new InheritableThreadLocal<>();

    private SessionRuntimeScope() { }

    public static SessionRuntimeContext current() {
        return CURRENT.get();
    }

    public static SessionRuntimeContext requireCurrent() {
        SessionRuntimeContext context = CURRENT.get();
        if (context == null) {
            throw new IllegalStateException("No RoleDeck runtime context is bound to this thread");
        }
        return context;
    }

    public static Scope enter(SessionRuntimeContext context) {
        if (context == null) throw new IllegalArgumentException("runtime context is null");
        SessionRuntimeContext previous = CURRENT.get();
        CURRENT.set(context);
        return new Scope(Thread.currentThread(), previous);
    }

    public static void run(SessionRuntimeContext context, Runnable operation) {
        if (operation == null) throw new IllegalArgumentException("operation is null");
        try (Scope ignored = enter(context)) {
            operation.run();
        }
    }

    public static <T> T call(SessionRuntimeContext context, Callable<T> operation)
            throws Exception {
        if (operation == null) throw new IllegalArgumentException("operation is null");
        try (Scope ignored = enter(context)) {
            return operation.call();
        }
    }

    /** Capture the worker context for an executor, timer or event-queue callback. */
    public static Runnable wrap(SessionRuntimeContext context, Runnable operation) {
        if (context == null) throw new IllegalArgumentException("runtime context is null");
        if (operation == null) throw new IllegalArgumentException("operation is null");
        return () -> run(context, operation);
    }

    /** Capture the worker context for a callable submitted to an executor. */
    public static <T> Callable<T> wrap(SessionRuntimeContext context, Callable<T> operation) {
        if (context == null) throw new IllegalArgumentException("runtime context is null");
        if (operation == null) throw new IllegalArgumentException("operation is null");
        return () -> call(context, operation);
    }

    /**
     * Capture a possibly absent worker context for a long-lived executor
     * thread. A null context preserves the legacy RoleSlot behavior.
     */
    public static Runnable wrapIfBound(SessionRuntimeContext context, Runnable operation) {
        if (operation == null) throw new IllegalArgumentException("operation is null");
        return context == null ? operation : wrap(context, operation);
    }

    /** Bind a TimerTask to the context that scheduled it. */
    public static TimerTask wrapIfBound(SessionRuntimeContext context, TimerTask operation) {
        if (operation == null) throw new IllegalArgumentException("operation is null");
        if (context == null) return operation;
        return new TimerTask() {
            @Override public void run() {
                SessionRuntimeScope.run(context, operation::run);
            }
        };
    }

    public static final class Scope implements AutoCloseable {
        private final Thread owner;
        private final SessionRuntimeContext previous;
        private boolean closed;

        private Scope(Thread owner, SessionRuntimeContext previous) {
            this.owner = owner;
            this.previous = previous;
        }

        @Override
        public void close() {
            if (closed) return;
            if (Thread.currentThread() != owner) {
                throw new IllegalStateException("Runtime scope must be closed on the thread that opened it");
            }
            closed = true;
            if (previous == null) CURRENT.remove();
            else CURRENT.set(previous);
        }
    }
}
