package ma.hbpremium.pointage.data.punch

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.api.AutoExitMeta
import ma.hbpremium.pointage.data.api.PointageApi
import ma.hbpremium.pointage.data.api.PunchRequest
import ma.hbpremium.pointage.data.api.PunchResponse
import ma.hbpremium.pointage.data.api.apiCall
import ma.hbpremium.pointage.data.api.isRetryable
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.local.PendingPunchDao
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import ma.hbpremium.pointage.location.Fix
import ma.hbpremium.pointage.sync.SyncScheduler
import java.time.OffsetDateTime
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

enum class PunchType { IN, OUT }

/**
 * Builds the SDD §6.3 punch payload (FR-PNT-01). Pure, so it is unit-tested directly.
 * A fresh client UUID per tap makes server-side retries idempotent (FR-PNT-09).
 */
class PunchRequestFactory(
    private val clock: DeviceClock,
    private val newUuid: () -> String = { UUID.randomUUID().toString() },
) {
    fun build(
        type: PunchType,
        fix: Fix?,
        siteIdHint: Long?,
    ) = PunchRequest(
        clientUuid = newUuid(),
        type = type.name,
        source = "MANUAL",
        deviceTime = clock.wallClock().toString(),
        monoMs = clock.monotonicMs(),
        bootCount = clock.bootCount(),
        lat = fix?.lat,
        lng = fix?.lng,
        accuracyM = fix?.accuracyM,
        mockLocation = fix?.isMock ?: false,
        siteIdHint = siteIdHint,
    )

    /**
     * Automatic OUT (FR-EXT-04): dated at the first out-of-zone reading, so its monotonic
     * time and device time are those of that reading, not of the confirmation.
     */
    fun autoExit(
        firstOutMonoMs: Long,
        firstOutDeviceTime: OffsetDateTime,
        fix: Fix?,
        siteIdHint: Long?,
        meta: AutoExitMeta,
    ) = build(PunchType.OUT, fix, siteIdHint).copy(
        source = "AUTO_GEOFENCE",
        monoMs = firstOutMonoMs,
        deviceTime = firstOutDeviceTime.toString(),
        autoExitMeta = meta,
    )
}

/** What happened to a punch, shown to the employee (FR-MOB-08). */
sealed interface PunchOutcome {
    data class Accepted(
        val response: PunchResponse,
    ) : PunchOutcome

    /** No network: stored encrypted and sent later (FR-SYN-01). */
    data class Queued(
        val request: PunchRequest,
    ) : PunchOutcome

    /** The server refused it (422), e.g. OUT_OF_ZONE under the BLOCK policy. */
    data class Refused(
        val code: String,
        val title: String,
    ) : PunchOutcome
}

interface PunchRepository {
    /** Manual punch from the home screen. Throws ApiException for non-punch errors (401…). */
    suspend fun punch(
        type: PunchType,
        fix: Fix?,
        siteIdHint: Long?,
    ): PunchOutcome

    /** Sends a prepared request (e.g. an automatic exit), online first. */
    suspend fun submit(request: PunchRequest): PunchOutcome

    /** Punches of the signed-in employee still in the local queue, newest first. */
    fun queued(): Flow<List<PendingPunchEntity>>

    val factory: PunchRequestFactory
}

/**
 * Online first, offline queue as fallback (DE-AND-04). While older punches are still
 * queued, a new one joins the queue behind them so the server receives them in order
 * (FR-SYN-02).
 */
@Singleton
class DefaultPunchRepository
    @Inject
    constructor(
        private val api: PointageApi,
        private val clock: DeviceClock,
        private val dao: PendingPunchDao,
        private val store: TokenStore,
        private val json: Json,
        private val sync: SyncScheduler,
    ) : PunchRepository {
        override val factory = PunchRequestFactory(clock)

        override suspend fun punch(
            type: PunchType,
            fix: Fix?,
            siteIdHint: Long?,
        ): PunchOutcome = submit(factory.build(type, fix, siteIdHint))

        override suspend fun submit(request: PunchRequest): PunchOutcome {
            val owner =
                store.employeeId
                    ?: throw ApiException(ApiFailure.Http(401, "UNAUTHORIZED", "Not signed in"))
            if (dao.pending(owner, 1).isNotEmpty()) return enqueue(owner, request)
            // An online automatic exit tells the server how long ago its first reading was.
            val online = request.copy(autoExitMeta = request.autoExitMeta?.copy(sentAtMonoMs = clock.monotonicMs()))
            return try {
                PunchOutcome.Accepted(apiCall { api.punch(online) })
            } catch (e: ApiException) {
                val failure = e.failure
                when {
                    failure.isRetryable -> enqueue(owner, request)
                    failure is ApiFailure.Http && failure.status == 422 -> PunchOutcome.Refused(failure.code, failure.title)
                    else -> throw e
                }
            }
        }

        private suspend fun enqueue(
            owner: Long,
            request: PunchRequest,
        ): PunchOutcome {
            dao.insert(
                PendingPunchEntity(
                    clientUuid = request.clientUuid,
                    ownerId = owner,
                    type = request.type,
                    source = request.source,
                    deviceTime = request.deviceTime,
                    payload = json.encodeToString(PunchRequest.serializer(), request),
                ),
            )
            sync.requestSync()
            return PunchOutcome.Queued(request)
        }

        override fun queued(): Flow<List<PendingPunchEntity>> = store.employeeId?.let { dao.observe(it) } ?: flowOf(emptyList())
    }
