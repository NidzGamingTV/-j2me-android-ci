package javax.microedition.shell;

import android.util.Log;

import androidx.annotation.Keep;

import java.util.HashMap;
import java.util.Map;
import java.util.Properties;

import javax.microedition.lcdui.Display;

/** {@link java.lang.System} delegate for converted MIDlet bytecode. */
@Keep
public final class MidletSystem {
    private static final String TAG = MidletSystem.class.getName();
    private static final Map<String, String> LEGACY_PROPERTIES = new HashMap<>();
    private static volatile SessionSystemProperties workerProperties;

    private MidletSystem() { }

    private static boolean isWorkerMode() {
        return SessionWorkerLifecycle.isWorkerMode();
    }

    private static SessionSystemProperties workerProperties() {
        SessionSystemProperties current = workerProperties;
        if (current != null) return current;
        synchronized (MidletSystem.class) {
            current = workerProperties;
            if (current == null) {
                current = new SessionSystemProperties(System.getProperties());
                workerProperties = current;
            }
            return current;
        }
    }

    public static String getProperty(String key) {
        if ("com.nokia.pointer.number".equals(key) && Display.isMultiTouchSupported()) {
            return Display.getDisplay(null).getPointerNumber();
        }
        String value;
        if (isWorkerMode()) {
            value = workerProperties().getProperty(key);
        } else if (LEGACY_PROPERTIES.containsKey(key)) {
            value = LEGACY_PROPERTIES.get(key);
        } else {
            value = System.getProperty(key);
        }
        Log.d(TAG, "System.getProperty: " + key + "=" + value);
        return value;
    }

    public static String getProperty(String key, String defaultValue) {
        String value = getProperty(key);
        return value == null ? defaultValue : value;
    }

    /** Same signature and return contract as java.lang.System.setProperty(). */
    public static String setProperty(String key, String value) {
        if (isWorkerMode()) return workerProperties().setProperty(key, value);
        String previous = System.setProperty(key, value);
        LEGACY_PROPERTIES.put(key, value);
        return previous;
    }

    /** Same signature and return contract as java.lang.System.clearProperty(). */
    public static String clearProperty(String key) {
        if (isWorkerMode()) return workerProperties().clearProperty(key);
        String previous = System.clearProperty(key);
        LEGACY_PROPERTIES.remove(key);
        return previous;
    }

    public static Properties getProperties() {
        return isWorkerMode() ? workerProperties().getProperties() : System.getProperties();
    }

    public static void setProperties(Properties properties) {
        if (isWorkerMode()) {
            workerProperties().setProperties(properties);
        } else {
            LEGACY_PROPERTIES.clear();
            System.setProperties(properties);
        }
    }

    /** Host-only MIDlet arguments retain the old local-map behavior. */
    public static void setMidletProperty(String key, String value) {
        if (isWorkerMode()) workerProperties().setProperty(key, value);
        else LEGACY_PROPERTIES.put(key, value);
    }
}
