package ma.hbpremium.pointage.sync

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import dagger.hilt.android.qualifiers.ApplicationContext
import ma.hbpremium.pointage.data.context.ContextRepository
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

interface SyncScheduler {
    /** Sends the offline queue as soon as the network allows (FR-SYN-02). */
    fun requestSync()
}

@Singleton
class WorkManagerSyncScheduler
    @Inject
    constructor(
        @ApplicationContext private val context: Context,
    ) : SyncScheduler {
        override fun requestSync() {
            val request =
                OneTimeWorkRequestBuilder<SyncWorker>()
                    .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                    .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                    .build()
            // APPEND_OR_REPLACE: a punch queued during a run is picked up by the next one.
            WorkManager.getInstance(context).enqueueUniqueWork(WORK_NAME, ExistingWorkPolicy.APPEND_OR_REPLACE, request)
        }

        private companion object {
            const val WORK_NAME = "punch-sync"
        }
    }

/** Unique, network-constrained sync job with exponential back-off (DE-AND-05). */
@HiltWorker
class SyncWorker
    @AssistedInject
    constructor(
        @Assisted context: Context,
        @Assisted params: WorkerParameters,
        private val processor: SyncProcessor,
        private val contextRepository: ContextRepository,
    ) : CoroutineWorker(context, params) {
        override suspend fun doWork(): Result =
            when (processor.run()) {
                SyncOutcome.RETRY -> Result.retry()
                SyncOutcome.DONE -> {
                    runCatching { contextRepository.refreshContext() }
                    Result.success()
                }
                SyncOutcome.NOTHING, SyncOutcome.STOPPED -> Result.success()
            }
    }
