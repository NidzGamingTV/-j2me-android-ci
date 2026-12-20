package ru.playsoftware.j2meloader.sessions;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import org.junit.Test;

public final class ProfileUiPolicyTest {
    @Test public void defaultPaletteIsStableAndCyclesForNewProfiles() {
        assertEquals(ProfileUiPolicy.DEFAULT_COLOR, ProfileUiPolicy.colorAt(0));
        assertEquals(ProfileUiPolicy.colorAt(0), ProfileUiPolicy.colorAt(
            ProfileUiPolicy.paletteSize()));
        assertNotEquals(ProfileUiPolicy.colorAt(0), ProfileUiPolicy.colorAt(1));
    }

    @Test public void invalidStoredColorFallsBackToDefault() {
        assertEquals(ProfileUiPolicy.DEFAULT_COLOR, ProfileUiPolicy.sanitizeColor(0x12345678));
        assertEquals(ProfileUiPolicy.colorAt(2),
            ProfileUiPolicy.sanitizeColor(ProfileUiPolicy.colorAt(2)));
    }

    @Test public void nextProfileSortOrderAppendsAfterExistingProfiles() {
        assertEquals(0L, ProfileUiPolicy.nextSortOrder(Collections.<Long>emptyList()));
        assertEquals(3000L, ProfileUiPolicy.nextSortOrder(Arrays.asList(0L, 1000L, 2000L)));
        assertEquals(1000L, ProfileUiPolicy.nextSortOrder(Arrays.asList(0L, 0L, 0L)));
    }

    @Test public void dragMovePlacesSourceImmediatelyBeforeTarget() {
        List<String> moved = ProfileUiPolicy.moveBefore(
            Arrays.asList("a", "b", "c", "d"), "a", "c");
        assertEquals(Arrays.asList("b", "a", "c", "d"), moved);
    }

    @Test public void dragMovePreservesOtherRelativeOrder() {
        List<String> moved = ProfileUiPolicy.moveBefore(
            Arrays.asList("a", "b", "c", "d"), "d", "b");
        assertEquals(Arrays.asList("a", "d", "b", "c"), moved);
    }

    @Test public void sameOrMissingDragTargetDoesNotChangeOrder() {
        List<String> before = Arrays.asList("a", "b", "c");
        assertEquals(before, ProfileUiPolicy.moveBefore(before, "b", "b"));
        assertEquals(before, ProfileUiPolicy.moveBefore(before, "x", "b"));
        assertEquals(before, ProfileUiPolicy.moveBefore(before, "b", "x"));
    }

    @Test public void largeProfileDeckHasNoTwoOrTenTabCeiling() {
        List<String> ids = new ArrayList<>();
        List<Long> orders = new ArrayList<>();
        for (int i = 0; i < 512; i++) {
            ids.add("profile-" + i);
            orders.add(i * 1000L);
        }

        List<String> moved = ProfileUiPolicy.moveBefore(ids, "profile-511", "profile-0");
        assertEquals(512, moved.size());
        assertEquals("profile-511", moved.get(0));
        assertEquals(512000L, ProfileUiPolicy.nextSortOrder(orders));
    }

    @Test public void moveButtonsRespectDeckBoundaries() {
        List<String> before = Arrays.asList("a", "b", "c");
        assertEquals(Arrays.asList("b", "a", "c"),
            ProfileUiPolicy.moveBy(before, "a", 1));
        assertEquals(Arrays.asList("a", "c", "b"),
            ProfileUiPolicy.moveBy(before, "b", 1));
        assertEquals(before, ProfileUiPolicy.moveBy(before, "a", -1));
        assertTrue(ProfileUiPolicy.isSameOrder(before,
            ProfileUiPolicy.moveBy(before, "missing", 1)));
    }
}
