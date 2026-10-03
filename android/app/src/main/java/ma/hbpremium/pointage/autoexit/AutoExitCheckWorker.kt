package ma.hbpremium.pointage.autoexit

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

/**
 * Periodic backstop while PRESENT (DE-AND-07): re-registers the geofence with an initial
 * EXIT trigger, so a missed or lost EXIT event still starts the grace sampler.
 */
@HiltWorker
class AutoExitCheckWorker
    @AssistedInject
    constructor(
        @Assisted context: Context,
        @Assisted params: WorkerParameters,
        private val monitor: AutoExitMonitor,
    ) : CoroutineWorker(context, params) {
        override suspend fun doWork(): Result {
            monitor.rearm(initialExit = true)
            return Result.success()
        }
    }
