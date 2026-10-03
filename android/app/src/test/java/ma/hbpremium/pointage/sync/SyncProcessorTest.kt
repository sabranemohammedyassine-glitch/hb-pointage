package ma.hbpremium.pointage.sync

import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.api.PunchRequest
import ma.hbpremium.pointage.data.api.SyncItemResult
import ma.hbpremium.pointage.data.api.SyncRequest
import ma.hbpremium.pointage.data.api.SyncResponse
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import ma.hbpremium.pointage.fakes.FakeClock
import ma.hbpremium.pointage.fakes.FakeDao
import ma.hbpremium.pointage.fakes.FakeStore
import ma.hbpremium.pointage.fakes.accepted
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** DE-AND-05 / SDD §7.4: chronological batch, per-item results, retry on network errors. */
class SyncProcessorTest {
    private val json = Json { ignoreUnknownKeys = true }
    private val dao = FakeDao()
    private val clock = FakeClock(mono = 50_000_000, boot = 3)
    private val sent = mutableListOf<SyncRequest>()
    private var answer: (SyncRequest) -> SyncResponse = { req ->
        SyncResponse(req.items.map { SyncItemResult(it.clientUuid, "ACCEPTED", accepted(it)) })
    }
    private val processor =
        SyncProcessor(dao, FakeStore(), clock, json) {
            sent += it
            answer(it)
        }

    private suspend fun queue(
        uuid: String,
        type: String,
        owner: Long = 12,
    ) {
        val request = PunchRequest(uuid, type, deviceTime = "2026-11-03T08:00:00+01:00", monoMs = 1_000, bootCount = 3)
        dao.insert(
            PendingPunchEntity(0, uuid, owner, type, "MANUAL", request.deviceTime, json.encodeToString(PunchRequest.serializer(), request)),
        )
    }

    @Test
    fun `nothing to send`() = runTest { assertEquals(SyncOutcome.NOTHING, processor.run()) }

    @Test
    fun `sends in order with the phone clocks and empties the queue (T14)`() =
        runTest {
            queue("a", "IN")
            queue("b", "OUT")
            queue("other", "IN", owner = 99) // another employee's punch never leaves
            assertEquals(SyncOutcome.DONE, processor.run())
            val batch = sent.single()
            assertEquals(listOf("a", "b"), batch.items.map { it.clientUuid })
            assertEquals(50_000_000L, batch.syncMonoMs)
            assertEquals(3, batch.syncBootCount)
            assertEquals(listOf("other"), dao.rows.value.map { it.clientUuid })
        }

    @Test
    fun `refused items stay with their reason, duplicates leave`() =
        runTest {
            queue("a", "IN")
            queue("b", "IN")
            answer = {
                SyncResponse(
                    listOf(
                        SyncItemResult("a", "REJECTED", errorCode = "OUT_OF_ZONE"),
                        SyncItemResult("b", "DUPLICATE"),
                    ),
                )
            }
            assertEquals(SyncOutcome.DONE, processor.run())
            val left = dao.rows.value.single()
            assertEquals("a", left.clientUuid)
            assertEquals(PendingPunchEntity.STATE_REFUSED, left.state)
            assertEquals("OUT_OF_ZONE", left.errorCode)
        }

    @Test
    fun `network failure keeps everything for a retry`() =
        runTest {
            queue("a", "IN")
            answer = { throw ApiException(ApiFailure.Network) }
            assertEquals(SyncOutcome.RETRY, processor.run())
            assertEquals(
                1,
                dao.rows.value
                    .single()
                    .attempts,
            )
            assertTrue(dao.rows.value.all { it.state == PendingPunchEntity.STATE_PENDING })
        }
}
