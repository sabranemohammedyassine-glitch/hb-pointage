package ma.hbpremium.pointage.autoexit

import android.Manifest
import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.util.Log
import androidx.core.content.ContextCompat
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import com.google.android.gms.location.Geofence
import com.google.android.gms.location.GeofencingRequest
import com.google.android.gms.location.LocationServices
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.tasks.await
import ma.hbpremium.pointage.data.api.TodayResponse
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.prefs.AppPrefs
import ma.hbpremium.pointage.data.prefs.AutoExitState
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

/** What the screens need from the auto-exit monitor (a seam for ViewModel tests). */
interface AutoExitController {
    val armed: Flow<Boolean>

    suspend fun update(today: TodayResponse)

    suspend fun stop()

    fun backgroundLocationGranted(): Boolean
}

/**
 * Watches the site geofence while the employee is PRESENT (DE-AND-06, FR-EXT-01).
 *
 * Armed from the home screen's status; disarmed on an OUT or a logout. Only a geofence
 * EXIT starts location reads (the grace sampler), so the position is never tracked while
 * the employee stays on site (DE-SEC-08).
 */
@Singleton
class AutoExitMonitor
    @Inject
    constructor(
        @ApplicationContext private val context: Context,
        private val prefs: AppPrefs,
        private val store: TokenStore,
    ) : AutoExitController {
        private val geofencing by lazy { LocationServices.getGeofencingClient(context) }

        override val armed: Flow<Boolean> = prefs.autoExit.map { it != null }

        override suspend fun update(today: TodayResponse) {
            val owner = store.employeeId
            val settings = today.settings
            val site = today.sites.firstOrNull { it.id == today.lastPunch?.siteId } ?: today.sites.firstOrNull()
            // An IN accepted out of zone would trigger an immediate false exit.
            val inAcceptedOutside = today.day?.anomalies?.contains("OUT_OF_ZONE") == true
            if (owner == null ||
                site == null ||
                today.status != "PRESENT" ||
                !settings.autoExitEnabled ||
                inAcceptedOutside ||
                !backgroundLocationGranted()
            ) {
                stop()
                return
            }
            val state =
                AutoExitState(
                    ownerId = owner,
                    siteId = site.id,
                    lat = site.lat,
                    lng = site.lng,
                    radiusM = site.radiusM,
                    graceMin = settings.autoExitGraceMin,
                    confirmations = settings.autoExitConfirmations,
                    maxAccuracyM = settings.gpsMaxAccuracyM,
                )
            if (prefs.autoExit.first() != state) prefs.setAutoExit(state)
            // Registered every time: the OS drops geofences on some events (app update, …),
            // and adding the same request ID again only replaces it.
            register(state, initialExit = false)
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                BACKSTOP_WORK,
                ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<AutoExitCheckWorker>(15, TimeUnit.MINUTES).build(),
            )
        }

        /**
         * Registers the geofence again (after a reboot, or from the backstop worker). With
         * [initialExit] the OS reports an EXIT at once if the phone is already outside, which
         * starts the grace sampler just as a live EXIT would (DE-AND-07).
         */
        suspend fun rearm(initialExit: Boolean): Boolean {
            val state = prefs.autoExit.first() ?: return false
            if (state.ownerId != store.employeeId || !backgroundLocationGranted()) {
                stop()
                return false
            }
            register(state, initialExit)
            return true
        }

        override suspend fun stop() {
            runCatching { geofencing.removeGeofences(pendingIntent()).await() }
            prefs.setAutoExit(null)
            WorkManager.getInstance(context).cancelUniqueWork(BACKSTOP_WORK)
        }

        suspend fun state(): AutoExitState? = prefs.autoExit.first()

        @SuppressLint("MissingPermission") // checked by backgroundLocationGranted()
        private suspend fun register(
            state: AutoExitState,
            initialExit: Boolean,
        ) {
            val fence =
                Geofence
                    .Builder()
                    .setRequestId("site-${state.siteId}")
                    .setCircularRegion(state.lat, state.lng, state.radiusM.toFloat())
                    .setExpirationDuration(Geofence.NEVER_EXPIRE)
                    .setTransitionTypes(Geofence.GEOFENCE_TRANSITION_EXIT)
                    .build()
            val request =
                GeofencingRequest
                    .Builder()
                    .setInitialTrigger(if (initialExit) GeofencingRequest.INITIAL_TRIGGER_EXIT else 0)
                    .addGeofence(fence)
                    .build()
            runCatching { geofencing.addGeofences(request, pendingIntent()).await() }
                .onSuccess { Log.i(TAG, "geofence site ${state.siteId} registered (initialExit=$initialExit)") }
                .onFailure { Log.w(TAG, "geofence registration failed", it) }
        }

        private fun pendingIntent(): PendingIntent =
            PendingIntent.getBroadcast(
                context,
                0,
                Intent(context, GeofenceBroadcastReceiver::class.java),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE,
            )

        override fun backgroundLocationGranted(): Boolean {
            fun granted(permission: String) = ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED
            val fine = granted(Manifest.permission.ACCESS_FINE_LOCATION)
            return fine && (Build.VERSION.SDK_INT < 29 || granted(Manifest.permission.ACCESS_BACKGROUND_LOCATION))
        }

        private companion object {
            const val BACKSTOP_WORK = "auto-exit-check"
            const val TAG = "AutoExit"
        }
    }

/** Access from receivers, which are not Hilt entry points here. */
@EntryPoint
@InstallIn(SingletonComponent::class)
interface AutoExitEntryPoint {
    fun monitor(): AutoExitMonitor
}
