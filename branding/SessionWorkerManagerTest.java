package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class SessionWorkerManagerTest {
    private static class FakeWorker implements SessionWorker {
        final String id;
        final SessionRuntimeContext context;
        boolean renderEnabled;
        boolean hostVisible = true;
        boolean failActivation;
        int hostVisibilityCalls;
        int backgroundTicks;
        int stopCalls;

        FakeWorker(String id) {
            this.id = id;
            this.context = SessionRuntimeContextTest.context(id);
        }

        private void assertScoped() {
            if (SessionRuntimeScope.requireCurrent() != context) {
                throw new AssertionError("callback ran outside its worker runtime context");
            }
        }

        @Override public String profileId() { return id; }
        @Override public SessionRuntimeContext runtimeContext() { return context; }
        @Override public Object renderSurface() {
            assertScoped();
            return id + "-surface";
        }

        @Override public void setRenderEnabled(boolean enabled) {
            assertScoped();
            if (enabled && failActivation) throw new IllegalStateException("renderer failed");
            renderEnabled = enabled;
        }

        @Override public void onHostVisibilityChanged(boolean visible) {
            assertScoped();
            hostVisible = visible;
            hostVisibilityCalls++;
        }

        @Override public boolean supportsBackgroundUpdates() {
            assertScoped();
            return true;
        }

        @Override public void onBackgroundUpdate(long now) {
            assertScoped();
            backgroundTicks++;
        }

        @Override public void stop() {
            assertScoped();
            stopCalls++;
        }
    }

    @Test public void addingAnotherWorkerDoesNotDisturbTheActiveWorker() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");

        manager.register(a);
        manager.select(a.id);
        manager.register(b);

        assertTrue(a.renderEnabled);
        assertFalse(b.renderEnabled);
        assertEquals(2, manager.workerCount());
        assertEquals("profile-a", manager.activeProfileId());
        assertEquals(0, a.stopCalls);
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void tabSwitchChangesOnlyRenderFocusAndKeepsBothWorkersRegistered() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");
        manager.register(a);
        manager.register(b);

        manager.select(a.id);
        assertTrue(manager.select(b.id));

        assertFalse(a.renderEnabled);
        assertTrue(b.renderEnabled);
        assertEquals(2, manager.workerCount());
        assertEquals(0, a.stopCalls);
        assertEquals(0, b.stopCalls);
        assertEquals(0, a.hostVisibilityCalls);
        assertEquals(0, b.hostVisibilityCalls);
        assertEquals(SessionWorkerManager.State.INACTIVE, manager.stateOf(a.id));
        assertEquals(SessionWorkerManager.State.ACTIVE, manager.stateOf(b.id));
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void inactiveWorkerReceivesBoundedTickInsideItsOwnContext() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");
        manager.register(a);
        manager.register(b);
        manager.select(a.id);

        assertEquals(1, manager.runBackgroundUpdateTick(1234L));

        assertEquals(0, a.backgroundTicks);
        assertEquals(1, b.backgroundTicks);
        assertFalse(b.renderEnabled);
        assertEquals(2, manager.workerCount());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void hostPauseAndResumeReachEveryWorkerWithoutStoppingThem() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");
        manager.register(a);
        manager.register(b);
        manager.select(a.id);

        manager.onHostPaused();
        assertFalse(a.renderEnabled);
        assertFalse(a.hostVisible);
        assertFalse(b.hostVisible);
        assertEquals(1, a.hostVisibilityCalls);
        assertEquals(1, b.hostVisibilityCalls);
        assertEquals(0, a.stopCalls);
        assertEquals(0, b.stopCalls);
        assertEquals("profile-a", manager.activeProfileId());

        manager.onHostResumed();
        assertTrue(a.renderEnabled);
        assertTrue(a.hostVisible);
        assertTrue(b.hostVisible);
        assertEquals(2, a.hostVisibilityCalls);
        assertEquals(2, b.hostVisibilityCalls);
        assertEquals(0, a.stopCalls);
        assertEquals(0, b.stopCalls);
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void explicitStopRemovesOnlyTheRequestedWorker() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");
        manager.register(a);
        manager.register(b);
        manager.select(a.id);

        assertTrue(manager.stop(b.id));

        assertEquals(1, manager.workerCount());
        assertSame(a, manager.worker(a.id));
        assertNull(manager.worker(b.id));
        assertEquals(0, a.stopCalls);
        assertEquals(1, b.stopCalls);
        assertTrue(a.renderEnabled);
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void terminatedWorkerCanBeForgottenWithoutCallingStopAgain() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");
        manager.register(a);
        manager.register(b);
        manager.select(a.id);

        assertTrue(manager.forgetTerminatedWorker(a.id));
        assertFalse(manager.forgetTerminatedWorker(a.id));
        assertEquals(1, manager.workerCount());
        assertNull(manager.worker(a.id));
        assertSame(b, manager.worker(b.id));
        assertNull(manager.activeProfileId());
        assertEquals(0, a.stopCalls);
        assertEquals(0, b.stopCalls);
    }

    @Test public void duplicateProfileIdCannotReplaceALiveWorker() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        manager.register(a);

        assertThrows(IllegalStateException.class,
            () -> manager.register(new FakeWorker("profile-a")));
        assertSame(a, manager.worker(a.id));
    }

    @Test public void mismatchedRuntimeContextIsRejected() {
        SessionWorker worker = new FakeWorker("profile-a") {
            @Override public SessionRuntimeContext runtimeContext() {
                return SessionRuntimeContextTest.context("profile-b");
            }
        };
        SessionWorkerManager manager = new SessionWorkerManager();

        assertThrows(IllegalArgumentException.class, () -> manager.register(worker));
        assertEquals(0, manager.workerCount());
    }

    @Test public void failedActivationRestoresPreviouslyActiveWorker() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        FakeWorker b = new FakeWorker("profile-b");
        manager.register(a);
        manager.register(b);
        manager.select(a.id);
        b.failActivation = true;

        assertThrows(IllegalStateException.class, () -> manager.select(b.id));

        assertEquals("profile-a", manager.activeProfileId());
        assertTrue(a.renderEnabled);
        assertFalse(b.renderEnabled);
        assertEquals(SessionWorkerManager.State.FAILED, manager.stateOf(b.id));
        assertEquals(2, manager.workerCount());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void renderSurfaceGetterRunsInsideTheSelectedWorkerScope() {
        SessionWorkerManager manager = new SessionWorkerManager();
        FakeWorker a = new FakeWorker("profile-a");
        manager.register(a);

        assertEquals("profile-a-surface", manager.renderSurface(a.id));
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void profileIdsSnapshotDoesNotCallWorkerRenderMethods() {
        SessionWorkerManager manager = new SessionWorkerManager();
        manager.register(new FakeWorker("profile-a"));
        manager.register(new FakeWorker("profile-b"));

        assertEquals(java.util.Arrays.asList("profile-a", "profile-b"), manager.profileIds());
        assertNull(SessionRuntimeScope.current());
    }

    @Test public void snapshotReadsEachSurfaceInsideItsWorkerContext() {
        SessionWorkerManager manager = new SessionWorkerManager();
        manager.register(new FakeWorker("profile-a"));
        manager.register(new FakeWorker("profile-b"));

        java.util.List<SessionWorkerManager.Snapshot> snapshot = manager.snapshot();

        assertEquals(2, snapshot.size());
        assertEquals("profile-a-surface", snapshot.get(0).renderSurface);
        assertEquals("profile-b-surface", snapshot.get(1).renderSurface);
        assertNull(SessionRuntimeScope.current());
    }
}
