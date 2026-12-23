package ru.playsoftware.j2meloader.sessions;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class SessionWorkerAdmissionPolicyTest {
    private static final long MB = 1024L * 1024L;
    private static final long GB = 1024L * MB;

    @Test
    public void permitsAnotherWorkerWhenMemoryAndThermalBudgetAllowIt() {
        SessionWorkerAdmissionPolicy.Decision decision =
            SessionWorkerAdmissionPolicy.evaluate(
                8L * GB, 5L * GB, false, false, 8, 1, 220L * 1024L, 0);
        assertTrue(decision.allowed());
        assertEquals(SessionWorkerAdmissionPolicy.Reason.ALLOWED, decision.reason());
        assertTrue(decision.activeLimit() > 1);
    }

    @Test
    public void severeThermalPressureBlocksOnlyNewWorkerAdmission() {
        SessionWorkerAdmissionPolicy.Decision decision =
            SessionWorkerAdmissionPolicy.evaluate(
                8L * GB, 5L * GB, false, false, 8, 2, 220L * 1024L, 3);
        assertFalse(decision.allowed());
        assertEquals(SessionWorkerAdmissionPolicy.Reason.THERMAL_PRESSURE, decision.reason());
        assertEquals(2, decision.activeLimit());
    }

    @Test
    public void memoryPressureBlocksNewWorkerButRetainsExistingCount() {
        SessionWorkerAdmissionPolicy.Decision decision =
            SessionWorkerAdmissionPolicy.evaluate(
                4L * GB, 200L * MB, true, true, 8, 2, 300L * 1024L, 0);
        assertFalse(decision.allowed());
        assertEquals(SessionWorkerAdmissionPolicy.Reason.MEMORY_PRESSURE, decision.reason());
        assertEquals(2, decision.activeLimit());
    }

    @Test
    public void maximumLiveWorkerCapDoesNotLimitSavedSessionRecords() {
        SessionWorkerAdmissionPolicy.Decision decision =
            SessionWorkerAdmissionPolicy.evaluate(
                16L * GB, 12L * GB, false, false, 4, 4, 200L * 1024L, 0);
        assertFalse(decision.allowed());
        assertEquals(SessionWorkerAdmissionPolicy.Reason.MAX_WORKERS_REACHED, decision.reason());
    }

    @Test
    public void unknownMemoryDoesNotPretendExistingWorkersHaveStopped() {
        SessionWorkerAdmissionPolicy.Decision decision =
            SessionWorkerAdmissionPolicy.evaluate(
                0L, -1L, false, false, 8, 3, 220L * 1024L, 0);
        assertFalse(decision.allowed());
        assertEquals(3, decision.activeLimit());
    }
}
