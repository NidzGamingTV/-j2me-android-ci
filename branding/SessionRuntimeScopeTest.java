package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertThrows;

import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.After;
import org.junit.Test;

public final class SessionRuntimeScopeTest {
    @After public void clearThreadBinding() {
        SessionRuntimeContext current = SessionRuntimeScope.current();
        if (current != null) {
            throw new AssertionError("runtime context leaked from test: " + current.profileId());
        }
    }

    @Test public void enterAndCloseRestoresPreviousContext() {
        SessionRuntimeContext a = SessionRuntimeContextTest.context("profile-a");
        SessionRuntimeContext b = SessionRuntimeContextTest.context("profile-b");

        try (SessionRuntimeScope.Scope ignoredA = SessionRuntimeScope.enter(a)) {
            assertEquals("profile-a", SessionRuntimeScope.requireCurrent().profileId());
            try (SessionRuntimeScope.Scope ignoredB = SessionRuntimeScope.enter(b)) {
                assertEquals("profile-b", SessionRuntimeScope.requireCurrent().profileId());
            }
            assertEquals("profile-a", SessionRuntimeScope.requireCurrent().profileId());
        }
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void runnableAndCallableWrappersBindAndRestoreContext() throws Exception {
        SessionRuntimeContext context = SessionRuntimeContextTest.context("profile-a");
        AtomicReference<String> observed = new AtomicReference<>();

        Runnable runnable = SessionRuntimeScope.wrap(context,
            () -> observed.set(SessionRuntimeScope.requireCurrent().profileId()));
        runnable.run();
        assertEquals("profile-a", observed.get());
        assertNull(SessionRuntimeScope.current());

        Callable<String> callable = SessionRuntimeScope.wrap(context,
            () -> SessionRuntimeScope.requireCurrent().profileId());
        assertEquals("profile-a", callable.call());
        assertNull(SessionRuntimeScope.current());
    }


    @Test public void newlyCreatedGameThreadsInheritTheirCreatingSessionContext() throws Exception {
        SessionRuntimeContext a = SessionRuntimeContextTest.context("profile-a");
        SessionRuntimeContext b = SessionRuntimeContextTest.context("profile-b");
        AtomicReference<String> aValue = new AtomicReference<>();
        AtomicReference<String> bValue = new AtomicReference<>();

        try (SessionRuntimeScope.Scope ignored = SessionRuntimeScope.enter(a)) {
            Thread gameThreadA = new Thread(() ->
                aValue.set(SessionRuntimeScope.requireCurrent().profileId()));
            gameThreadA.start();
            gameThreadA.join();
        }
        try (SessionRuntimeScope.Scope ignored = SessionRuntimeScope.enter(b)) {
            Thread gameThreadB = new Thread(() ->
                bValue.set(SessionRuntimeScope.requireCurrent().profileId()));
            gameThreadB.start();
            gameThreadB.join();
        }

        assertEquals("profile-a", aValue.get());
        assertEquals("profile-b", bValue.get());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void childThreadCannotChangeItsParentThreadScope() throws Exception {
        SessionRuntimeContext a = SessionRuntimeContextTest.context("profile-a");
        try (SessionRuntimeScope.Scope ignored = SessionRuntimeScope.enter(a)) {
            AtomicReference<String> childValue = new AtomicReference<>();
            Thread child = new Thread(() -> {
                childValue.set(SessionRuntimeScope.requireCurrent().profileId());
                try (SessionRuntimeScope.Scope nested =
                        SessionRuntimeScope.enter(SessionRuntimeContextTest.context("profile-b"))) {
                    assertEquals("profile-b", SessionRuntimeScope.requireCurrent().profileId());
                }
                assertEquals("profile-a", SessionRuntimeScope.requireCurrent().profileId());
            });
            child.start();
            child.join();
            assertEquals("profile-a", childValue.get());
            assertEquals("profile-a", SessionRuntimeScope.requireCurrent().profileId());
        }
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void wrappedCallbackBindsContextOnItsExecutionThreadOnly() throws Exception {
        SessionRuntimeContext a = SessionRuntimeContextTest.context("profile-a");
        AtomicReference<String> workerThreadValue = new AtomicReference<>();
        Runnable callback = SessionRuntimeScope.wrap(a,
            () -> workerThreadValue.set(SessionRuntimeScope.requireCurrent().profileId()));
        Thread thread = new Thread(callback);
        thread.start();
        thread.join();

        assertEquals("profile-a", workerThreadValue.get());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void contextIsRestoredWhenCallbackThrows() {
        SessionRuntimeContext context = SessionRuntimeContextTest.context("profile-a");

        assertThrows(IllegalStateException.class, () ->
            SessionRuntimeScope.run(context, () -> {
                assertEquals("profile-a", SessionRuntimeScope.requireCurrent().profileId());
                throw new IllegalStateException("expected");
            }));
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void runnableWrapperWithoutContextPreservesLegacyCallback() {
        Runnable original = () -> { };
        assertSame(original, SessionRuntimeScope.wrapIfBound(null, original));
    }

    @Test public void runnableWrapperIfBoundCapturesTheSuppliedWorkerContext() {
        SessionRuntimeContext context = SessionRuntimeContextTest.context("profile-a");
        AtomicReference<String> observed = new AtomicReference<>();
        Runnable callback = SessionRuntimeScope.wrapIfBound(context,
            () -> observed.set(SessionRuntimeScope.requireCurrent().profileId()));

        callback.run();

        assertEquals("profile-a", observed.get());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void timerTaskWrapperBindsAndRestoresContext() {
        SessionRuntimeContext context = SessionRuntimeContextTest.context("profile-a");
        AtomicReference<String> observed = new AtomicReference<>();
        java.util.TimerTask callback = new java.util.TimerTask() {
            @Override public void run() {
                observed.set(SessionRuntimeScope.requireCurrent().profileId());
            }
        };

        java.util.TimerTask wrapped = SessionRuntimeScope.wrapIfBound(context, callback);
        wrapped.run();

        assertEquals("profile-a", observed.get());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void timerTaskWrapperWithoutContextPreservesLegacyTask() {
        java.util.TimerTask original = new java.util.TimerTask() {
            @Override public void run() { }
        };
        assertSame(original, SessionRuntimeScope.wrapIfBound(null, original));
    }

    @Test public void scopeCannotBeClosedFromAnotherThread() throws Exception {
        SessionRuntimeScope.Scope scope = SessionRuntimeScope.enter(
            SessionRuntimeContextTest.context("profile-a"));
        AtomicReference<Throwable> result = new AtomicReference<>();
        Thread thread = new Thread(() -> {
            try {
                scope.close();
            } catch (Throwable error) {
                result.set(error);
            }
        });
        thread.start();
        thread.join();

        assertEquals(IllegalStateException.class, result.get().getClass());
        scope.close();
        assertNull(SessionRuntimeScope.current());
    }
}
