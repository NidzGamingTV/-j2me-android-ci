package javax.microedition.lcdui;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class CanvasRenderPolicyTest {
    @Test public void visibleActiveCanvasCanRender() {
        assertTrue(CanvasRenderPolicy.shouldRender(true, true));
    }

    @Test public void hiddenCanvasDoesNotRender() {
        assertFalse(CanvasRenderPolicy.shouldRender(false, true));
    }

    @Test public void backgroundActivityDoesNotRenderCanvas() {
        assertFalse(CanvasRenderPolicy.shouldRender(true, false));
    }

    @Test public void bothVisibilityConditionsAreRequired() {
        assertFalse(CanvasRenderPolicy.shouldRender(false, false));
    }
}
