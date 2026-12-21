package javax.microedition.shell;

import ru.playsoftware.j2meloader.sessions.SessionWorkerBridge;

/** Child-loaded factory: one instance is created by each profile ClassLoader. */
public final class RoleDeckMidletWorkerFactory implements SessionWorkerBridge.Factory {
    public RoleDeckMidletWorkerFactory() { }

    @Override
    public SessionWorkerBridge.Worker create(
            SessionWorkerBridge.LaunchSpec spec, SessionWorkerBridge.Host host) {
        return new RoleDeckMidletWorker(spec, host);
    }
}
