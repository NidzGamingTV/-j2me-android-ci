package test.worker;

import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Form;
import javax.microedition.midlet.MIDlet;
import javax.microedition.midlet.MIDletStateChangeException;
import javax.microedition.rms.RecordStore;
import javax.microedition.rms.RecordStoreException;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

/**
 * Tiny real MIDlet embedded in the Android instrumentation APK and loaded
 * from a separate converted.dex test fixture by each worker ClassLoader.
 */
public final class RoleDeckWorkerTestMidlet extends MIDlet {
    public static volatile int startCount;
    public static volatile int pauseCount;
    public static volatile int destroyCount;
    public static volatile String rmsMarker;
    public static volatile String rmsFailure;
    private Form form;

    public RoleDeckWorkerTestMidlet() { }

    @Override
    protected void startApp() throws MIDletStateChangeException {
        startCount++;
        form = new Form("RoleDeck worker " + startCount);
        form.append("This MIDlet is running in its own worker ClassLoader.");
        try {
            rmsMarker = UUID.randomUUID().toString();
            RecordStore store = RecordStore.openRecordStore("RoleDeckWorkerStore", true);
            byte[] record = rmsMarker.getBytes(StandardCharsets.UTF_8);
            store.addRecord(record, 0, record.length);
            store.closeRecordStore();
        } catch (RecordStoreException failure) {
            rmsFailure = failure.toString();
        }
        Display.getDisplay(this).setCurrent(form);
    }

    @Override
    protected void pauseApp() { pauseCount++; }

    @Override
    protected void destroyApp(boolean unconditional) throws MIDletStateChangeException {
        destroyCount++;
        form = null;
    }
}
