package ma.hbpremium.pointage.sync

import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.api.PunchRequest
import ma.hbpremium.pointage.data.api.SyncRequest
import ma.hbpremium.pointage.data.api.SyncResponse
import ma.hbpremium.pointage.data.api.apiCall
import ma.hbpremium.pointage.data.api.isRetryable
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.local.PendingPunchDao
import ma.hbpremium.pointage.data.punch.DeviceClock

enum class SyncOutcome { NOTHING, DONE, RETRY, STOPPED }

/**
 * Uploads the offline queue (DE-AND-05, SDD §7.4): oldest first, in batches, with the
 * phone's clocks at send time so the server can date each punch (BR-24). Accepted and
 * duplicate items leave the queue; refused items stay, marked with the reason, so the
 * employee sees them in the history.
 */
class SyncProcessor(
    private val dao: PendingPunchDao,
    private val store: TokenStore,
    private val clock: DeviceClock,
    private val json: Json,
    private val send: suspend (SyncRequest) -> SyncResponse,
) {
    suspend fun run(): SyncOutcome {
        val owner = store.employeeId ?: return SyncOutcome.STOPPED
        var sent = false
        while (true) {
            val rows = dao.pending(owner, BATCH_SIZE)
            if (rows.isEmpty()) return if (sent) SyncOutcome.DONE else SyncOutcome.NOTHING
            val request =
                SyncRequest(
                    items = rows.map { json.decodeFromString(PunchRequest.serializer(), it.payload) },
                    syncMonoMs = clock.monotonicMs(),
                    syncBootCount = clock.bootCount(),
                    syncDeviceTime = clock.wallClock().toString(),
                )
            val response =
                try {
                    apiCall { send(request) }
                } catch (e: ApiException) {
                    val failure = e.failure
                    if (failure.isRetryable) {
                        dao.countAttempt(rows.map { it.clientUuid })
                        return SyncOutcome.RETRY
                    }
                    if (failure is ApiFailure.Http && failure.status == 422) {
                        // The whole batch was malformed: never block the queue on it.
                        rows.forEach { dao.markRefused(it.clientUuid, failure.code) }
                        continue
                    }
                    return SyncOutcome.STOPPED // e.g. the session ended: retried after login
                }
            val answered = response.items.associateBy { it.clientUuid }
            for (row in rows) {
                val item = answered[row.clientUuid] ?: continue
                if (item.result == "REJECTED") {
                    dao.markRefused(row.clientUuid, item.errorCode ?: "REJECTED")
                } else {
                    dao.delete(row.clientUuid)
                }
            }
            sent = true
            if (rows.any { it.clientUuid !in answered }) return SyncOutcome.RETRY
        }
    }

    companion object {
        const val BATCH_SIZE = 100
    }
}
