package test.worker;

import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Form;
import javax.microedition.midlet.MIDlet;
import javax.microedition.midlet.MIDletStateChangeException;
import javax.microedition.media.Manager;
import javax.microedition.media.Player;
import javax.microedition.media.PlayerListener;
import javax.microedition.m3g.Graphics3D;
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
    public static volatile int midiReadyCount;
    public static volatile int midiStartCallbacks;
    public static volatile String midiFailure;
    public static volatile int m3gReadyCount;
    public static volatile String m3gFailure;
    private Player midiPlayer;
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
        try {
            Graphics3D.getInstance();
            java.util.Hashtable properties = Graphics3D.getProperties();
            if (properties == null || properties.isEmpty()) {
                throw new IllegalStateException("M3G properties were not initialized");
            }
            m3gReadyCount++;
        } catch (Throwable failure) {
            m3gFailure = failure.toString();
        }
        try {
            midiPlayer = Manager.createPlayer(Manager.MIDI_DEVICE_LOCATOR);
            midiPlayer.addPlayerListener(new PlayerListener() {
                @Override public void playerUpdate(
                        Player player, String event, Object eventData) {
                    if (PlayerListener.STARTED.equals(event)) midiStartCallbacks++;
                    if (PlayerListener.ERROR.equals(event)) midiFailure = String.valueOf(eventData);
                }
            });
            midiPlayer.realize();
            midiPlayer.prefetch();
            midiPlayer.start();
            midiReadyCount++;
        } catch (Exception failure) {
            midiFailure = failure.toString();
        }
        Display.getDisplay(this).setCurrent(form);
    }

    @Override
    protected void pauseApp() { pauseCount++; }

    @Override
    protected void destroyApp(boolean unconditional) throws MIDletStateChangeException {
        destroyCount++;
        if (midiPlayer != null) {
            midiPlayer.close();
            midiPlayer = null;
        }
        form = null;
    }
}
