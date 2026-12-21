package ru.playsoftware.j2meloader.sessions;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Receives explicit, package-scoped Manager stop requests in the shared :midlet process. */
public final class SessionWorkerCommandReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        SessionWorkerLauncher.handleStopBroadcast(context, intent);
    }
}
