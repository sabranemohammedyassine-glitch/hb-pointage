package ma.hbpremium.pointage.data.punch

import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.api.AutoExitMeta
import ma.hbpremium.pointage.data.api.PunchRequest
import ma.hbpremium.pointage.fakes.FakeApi
import ma.hbpremium.pointage.fakes.FakeClock
import ma.hbpremium.pointage.fakes.FakeDao
import ma.hbpremium.pointage.fakes.FakeScheduler
import ma.hbpremium.pointage.fakes.FakeStore
import ma.hbpremium.pointage.fakes.httpError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** DE-AND-04: online first, offline queue on network failure (FR-SYN-01, FR-MOB-08). */
class PunchRepositoryTest {
    private val api = FakeApi()
    private val dao = FakeDao()
    private val clock = FakeClock()
    private val scheduler = FakeScheduler()
    private val json = Json { ignoreUnknownKeys = true }
    private val repo = DefaultPunchRepository(api, clock, dao, FakeStore(), json, scheduler)

    @Test
    fun `online punch is accepted`() =
        runTest {
            val outcome = repo.punch(PunchType.IN, null, 1)
            assertTrue(outcome is PunchOutcome.Accepted)
            assertTrue(dao.rows.value.isEmpty())
        }

    @Test
    fun `network failure queues the punch with every field and asks for a sync`() =
        runTest {
            api.punchAnswer = { throw ApiException(ApiFailure.Network) }
            val outcome = repo.punch(PunchType.IN, null, 1) as PunchOutcome.Queued
            val row = dao.rows.value.single()
            assertEquals(outcome.request.clientUuid, row.clientUuid)
            assertEquals(12L, row.ownerId)
            assertEquals(outcome.request, json.decodeFromString(PunchRequest.serializer(), row.payload))
            assertEquals(1, scheduler.requests)
        }

    @Test
    fun `server errors are queued too, refusals are not`() =
        runTest {
            api.punchAnswer = { throw httpError(503, "UNAVAILABLE") }
            assertTrue(repo.punch(PunchType.IN, null, 1) is PunchOutcome.Queued)
            dao.rows.value = emptyList()
            api.punchAnswer = { throw httpError(422, "OUT_OF_ZONE") }
            val refused = repo.punch(PunchType.IN, null, 1) as PunchOutcome.Refused
            assertEquals("OUT_OF_ZONE", refused.code)
            assertTrue(dao.rows.value.isEmpty())
        }

    @Test
    fun `while older punches wait, a new one joins the queue to keep the order`() =
        runTest {
            api.punchAnswer = { throw ApiException(ApiFailure.Network) }
            repo.punch(PunchType.IN, null, 1)
            api.punchAnswer = {
                ma.hbpremium.pointage.fakes
                    .accepted(it)
            }
            assertTrue(repo.punch(PunchType.OUT, null, 1) is PunchOutcome.Queued)
            assertEquals(listOf("IN", "OUT"), dao.rows.value.map { it.type })
            assertEquals(listOf("IN"), api.punches.map { it.type }) // the OUT never went online
        }

    @Test
    fun `an online automatic exit carries the send time of its monotonic clock`() =
        runTest {
            clock.mono = 9_000_000
            val meta = AutoExitMeta(firstOutAtMonoMs = 8_400_000, confirmations = 3, graceMin = 10, certain = true)
            val request = repo.factory.autoExit(8_400_000, clock.wallClock(), null, 1, meta)
            repo.submit(request)
            val sent = api.punches.single()
            assertEquals("AUTO_GEOFENCE", sent.source)
            assertEquals(8_400_000L, sent.monoMs)
            assertEquals(9_000_000L, sent.autoExitMeta?.sentAtMonoMs)
        }
}
