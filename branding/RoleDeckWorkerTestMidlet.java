package test.worker;

import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Form;
import javax.microedition.midlet.MIDlet;
import javax.microedition.midlet.MIDletStateChangeException;

/**
 * Tiny real MIDlet embedded in the Android instrumentation APK and loaded
 * from a separate converted.dex test fixture by each worker ClassLoader.
 */
public final class RoleDeckWorkerTestMidlet extends MIDlet {
    public static volatile int startCount;
    private Form form;

    public RoleDeckWorkerTestMidlet() { }

    @Override
    protected void startApp() throws MIDletStateChangeException {
        startCount++;
        form = new Form("RoleDeck worker " + startCount);
        form.append("This MIDlet is running in its own worker ClassLoader.");
        Display.getDisplay(this).setCurrent(form);
    }

    @Override
    protected void pauseApp() { }

    @Override
    protected void destroyApp(boolean unconditional) throws MIDletStateChangeException {
        form = null;
    }
}
