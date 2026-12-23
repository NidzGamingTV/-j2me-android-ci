package javax.microedition.lcdui;

/** Pure visibility gate shared by RoleDeck's Activity and J2ME Canvas renderer. */
public final class CanvasRenderPolicy {
    private CanvasRenderPolicy() { }

    public static boolean shouldRender(boolean displayableVisible,
                                       boolean activityRenderingEnabled) {
        return displayableVisible && activityRenderingEnabled;
    }
}
