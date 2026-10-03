package ma.hbpremium.pointage.autoexit

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import ma.hbpremium.pointage.R
import ma.hbpremium.pointage.data.api.AutoExitMeta
import ma.hbpremium.pointage.data.punch.DeviceClock
import ma.hbpremium.pointage.data.punch.PunchRepository
import ma.hbpremium.pointage.location.LocationService
import java.util.concurrent.atomic.AtomicBoolean
import javax.inject.Inject

/**
 * Foreground service for the grace window (SDD §9.4): samples the position every 150 s
 * until the grace delay ends, then sends an AUTO_GEOFENCE OUT, or does nothing if the
 * employee came back. If the OS kills it, no OUT is sent and the server's safety close
 * takes over (FR-EXT-05).
 */
@AndroidEntryPoint
class GraceSamplerService : Service() {
    @Inject lateinit var monitor: AutoExitMonitor

    @Inject lateinit var punches: PunchRepository

    @Inject lateinit var location: LocationService

    @Inject lateinit var clock: DeviceClock

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int,
    ): Int {
        ServiceCompat.startForeground(
            this,
            NOTIFICATION_ID,
            notification(this),
            if (Build.VERSION.SDK_INT >= 29) ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION else 0,
        )
        if (!running.compareAndSet(false, true)) return START_NOT_STICKY
        val firstOut = intent?.getLongExtra(EXTRA_FIRST_OUT_MONO, -1)?.takeIf { it >= 0 } ?: clock.monotonicMs()
        scope.launch {
            try {
                sample(firstOut)
            } finally {
                running.set(false)
                stopSelf()
            }
        }
        return START_NOT_STICKY
    }

    private suspend fun sample(firstOutMono: Long) {
        val state = monitor.state() ?: return
        val config =
            SamplerConfig(
                lat = state.lat,
                lng = state.lng,
                radiusM = state.radiusM,
                graceMin = state.graceMin,
                confirmationsNeeded = state.confirmations,
                maxAccuracyM = state.maxAccuracyM,
            )
        val sampler = GraceSampler(config, clock::monotonicMs, { location.currentFix() }, { delay(it) })
        val result = sampler.run(firstOutMono)
        Log.i("AutoExit", "grace window ended: $result")
        val outcome = result as? SamplerOutcome.Exited ?: return
        val firstOutWall = clock.wallClock().minusNanos((clock.monotonicMs() - firstOutMono) * 1_000_000)
        val request =
            punches.factory.autoExit(
                firstOutMonoMs = outcome.firstOutMonoMs,
                firstOutDeviceTime = firstOutWall,
                fix = outcome.lastFix,
                siteIdHint = state.siteId,
                meta =
                    AutoExitMeta(
                        firstOutAtMonoMs = outcome.firstOutMonoMs,
                        confirmations = outcome.confirmations,
                        maxAccuracyM = outcome.maxAccuracyM,
                        graceMin = state.graceMin,
                        certain = outcome.certain,
                    ),
            )
        // Online or queued: either way the employee is out, so the watch ends.
        runCatching { punches.submit(request) }
        monitor.stop()
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    companion object {
        const val CHANNEL_ID = "auto_exit"
        private const val NOTIFICATION_ID = 42
        private const val EXTRA_FIRST_OUT_MONO = "first_out_mono"
        private val running = AtomicBoolean(false)

        fun start(
            context: Context,
            firstOutMono: Long,
        ) {
            val intent = Intent(context, GraceSamplerService::class.java).putExtra(EXTRA_FIRST_OUT_MONO, firstOutMono)
            ContextCompat.startForegroundService(context, intent)
        }

        fun createChannel(context: Context) {
            if (Build.VERSION.SDK_INT < 26) return
            val channel =
                NotificationChannel(
                    CHANNEL_ID,
                    context.getString(R.string.auto_exit_channel),
                    NotificationManager.IMPORTANCE_LOW,
                )
            context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }

        private fun notification(context: Context): Notification =
            NotificationCompat
                .Builder(context, CHANNEL_ID)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setContentTitle(context.getString(R.string.auto_exit_notification_title))
                .setContentText(context.getString(R.string.auto_exit_notification_text))
                .setOngoing(true)
                .build()
    }
}
