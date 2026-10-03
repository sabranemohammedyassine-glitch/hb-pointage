package ma.hbpremium.pointage.fakes

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.api.ConsentResponse
import ma.hbpremium.pointage.data.api.ContextCache
import ma.hbpremium.pointage.data.api.HistoryPunch
import ma.hbpremium.pointage.data.api.MobileLoginRequest
import ma.hbpremium.pointage.data.api.PlannedDay
import ma.hbpremium.pointage.data.api.PointageApi
import ma.hbpremium.pointage.data.api.PunchRequest
import ma.hbpremium.pointage.data.api.PunchResponse
import ma.hbpremium.pointage.data.api.RefreshRequest
import ma.hbpremium.pointage.data.api.SyncRequest
import ma.hbpremium.pointage.data.api.SyncResponse
import ma.hbpremium.pointage.data.api.TodayResponse
import ma.hbpremium.pointage.data.api.TokenResponse
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.local.PendingPunchDao
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import ma.hbpremium.pointage.data.punch.DeviceClock
import ma.hbpremium.pointage.sync.SyncScheduler
import java.time.OffsetDateTime
import java.time.ZoneOffset

class FakeClock(
    var mono: Long = 1_000_000,
    var boot: Int = 7,
) : DeviceClock {
    override fun wallClock(): OffsetDateTime = OffsetDateTime.of(2026, 11, 3, 9, 0, 0, 0, ZoneOffset.ofHours(1))

    override fun monotonicMs(): Long = mono

    override fun bootCount(): Int = boot
}

class FakeStore(
    override var employeeId: Long? = 12,
) : TokenStore {
    override var accessToken: String? = "a"
    override var refreshToken: String? = "r"
    override var employeeName: String? = "Hassan"
    override val deviceUid: String = "device"

    override fun clearSession() {
        employeeId = null
    }
}

class FakeScheduler : SyncScheduler {
    var requests = 0

    override fun requestSync() {
        requests++
    }
}

/** In-memory queue with the DAO's semantics. */
class FakeDao : PendingPunchDao {
    val rows = MutableStateFlow<List<PendingPunchEntity>>(emptyList())
    private var seq = 0L

    override suspend fun insert(row: PendingPunchEntity): Long {
        if (rows.value.any { it.clientUuid == row.clientUuid }) return -1
        val stored = row.copy(seq = ++seq)
        rows.value = rows.value + stored
        return stored.seq
    }

    override suspend fun pending(
        owner: Long,
        limit: Int,
    ) = rows.value
        .filter { it.ownerId == owner && it.state == PendingPunchEntity.STATE_PENDING }
        .sortedBy { it.seq }
        .take(limit)

    override fun observe(owner: Long): Flow<List<PendingPunchEntity>> =
        rows.map { list -> list.filter { it.ownerId == owner }.sortedByDescending { it.seq } }

    override suspend fun delete(clientUuid: String) {
        rows.value = rows.value.filterNot { it.clientUuid == clientUuid }
    }

    override suspend fun markRefused(
        clientUuid: String,
        code: String,
    ) {
        rows.value =
            rows.value.map {
                if (it.clientUuid == clientUuid) it.copy(state = PendingPunchEntity.STATE_REFUSED, errorCode = code) else it
            }
    }

    override suspend fun countAttempt(clientUuids: List<String>) {
        rows.value = rows.value.map { if (it.clientUuid in clientUuids) it.copy(attempts = it.attempts + 1) else it }
    }

    override suspend fun clearRefused(owner: Long) {
        rows.value = rows.value.filterNot { it.ownerId == owner && it.state == PendingPunchEntity.STATE_REFUSED }
    }
}

fun accepted(
    request: PunchRequest,
    anomalies: List<String> = emptyList(),
) = PunchResponse(
    punchId = 1,
    result = if (anomalies.isEmpty()) "ACCEPTED" else "ACCEPTED_WITH_ANOMALY",
    type = request.type,
    source = request.source,
    eventTime = "2026-11-03T08:00:00Z",
    anomalies = anomalies,
)

fun httpError(
    status: Int,
    code: String,
) = ApiException(ApiFailure.Http(status, code, code))

/** Only the punch endpoints are scripted; the others are not used by these tests. */
class FakeApi : PointageApi {
    val punches = mutableListOf<PunchRequest>()
    var punchAnswer: (PunchRequest) -> PunchResponse = { accepted(it) }

    override suspend fun punch(body: PunchRequest): PunchResponse {
        punches += body
        return punchAnswer(body)
    }

    override suspend fun sync(body: SyncRequest): SyncResponse = error("not used")

    override suspend fun login(body: MobileLoginRequest): TokenResponse = error("not used")

    override suspend fun refresh(body: RefreshRequest): TokenResponse = error("not used")

    override suspend fun logout(body: RefreshRequest) = error("not used")

    override suspend fun today(): TodayResponse = error("not used")

    override suspend fun schedule(
        from: String,
        to: String,
    ): List<PlannedDay> = error("not used")

    override suspend fun history(days: Int): List<HistoryPunch> = error("not used")

    override suspend fun contextCache(days: Int): ContextCache = error("not used")

    override suspend fun consent(): ConsentResponse = error("not used")
}
