package ma.hbpremium.pointage.autoexit

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.SystemClock
import android.util.Log
import com.google.android.gms.location.Geofence
import com.google.android.gms.location.GeofencingEvent
import dagger.hilt.android.EntryPointAccessors
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

/** Geofence EXIT → grace sampler (SDD §7.3). The event also exempts the service start. */
class GeofenceBroadcastReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent,
    ) {
        val event = GeofencingEvent.fromIntent(intent) ?: return
        if (event.hasError()) {
            Log.w("AutoExit", "geofence event error ${event.errorCode}")
            return
        }
        if (event.geofenceTransition != Geofence.GEOFENCE_TRANSITION_EXIT) return
        Log.i("AutoExit", "geofence EXIT")
        // The exit time is that of the reading that triggered it, not of this broadcast.
        val firstOutMono =
            event.triggeringLocation?.elapsedRealtimeNanos?.div(1_000_000)
                ?: SystemClock.elapsedRealtime()
        GraceSamplerService.start(context, firstOutMono)
    }
}

/** Geofences do not survive a reboot: re-register the watched site (DE-AND-06). */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent,
    ) {
        if (intent.action != Intent.ACTION_BOOT_COMPLETED) return
        val monitor = EntryPointAccessors.fromApplication(context, AutoExitEntryPoint::class.java).monitor()
        val pending = goAsync()
        CoroutineScope(Dispatchers.Default).launch {
            try {
                monitor.rearm(initialExit = true)
            } finally {
                pending.finish()
            }
        }
    }
}
