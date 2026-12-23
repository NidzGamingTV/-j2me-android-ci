package javax.microedition.shell;

import java.util.Properties;

/**
 * Worker-owned Java system-property snapshot and overlay.
 *
 * A new instance is created from the process defaults inside each worker's
 * child ClassLoader. Writes never mutate java.lang.System's process-wide map.
 */
public final class SessionSystemProperties {
    private final Properties initialProperties;
    private Properties values;

    public SessionSystemProperties(Properties initial) {
        initialProperties = copy(initial);
        values = copy(initialProperties);
    }

    public synchronized String getProperty(String key) {
        return values.getProperty(key);
    }

    public synchronized String getProperty(String key, String defaultValue) {
        return values.getProperty(key, defaultValue);
    }

    public synchronized String setProperty(String key, String value) {
        if (key == null || value == null) throw new NullPointerException();
        Object previous = values.setProperty(key, value);
        return previous == null ? null : (String) previous;
    }

    public synchronized String clearProperty(String key) {
        if (key == null) throw new NullPointerException();
        Object previous = values.remove(key);
        return previous == null ? null : (String) previous;
    }

    /** Returns the live worker-owned map, matching System.getProperties(). */
    public synchronized Properties getProperties() {
        return values;
    }

    /** A null replacement resets this worker to its initial platform snapshot. */
    public synchronized void setProperties(Properties replacement) {
        values = replacement == null ? copy(initialProperties) : replacement;
    }

    private static Properties copy(Properties source) {
        Properties result = new Properties();
        if (source != null) {
            result.putAll(source);
            for (String name : source.stringPropertyNames()) {
                String value = source.getProperty(name);
                if (value != null) result.setProperty(name, value);
            }
        }
        return result;
    }
}
