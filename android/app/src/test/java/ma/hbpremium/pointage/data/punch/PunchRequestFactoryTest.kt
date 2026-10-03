package ma.hbpremium.pointage.data.punch

import ma.hbpremium.pointage.location.Fix
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.OffsetDateTime
import java.time.ZoneOffset

private class FakeClock : DeviceClock {
    override fun wallClock(): OffsetDateTime = OffsetDateTime.of(2026, 10, 5, 8, 42, 3, 0, ZoneOffset.ofHours(1))

    override fun monotonicMs(): Long = 523_344_120

    override fun bootCount(): Int = 17
}

class PunchRequestFactoryTest {
    private var n = 0
    private val factory = PunchRequestFactory(FakeClock()) { "uuid-${++n}" }

    @Test
    fun `builds the SDD 6_3 payload with position and clocks`() {
        val request = factory.build(PunchType.IN, Fix(34.0209, -6.8416, 12.5f, isMock = false), siteIdHint = 1)

        assertEquals("uuid-1", request.clientUuid)
        assertEquals("IN", request.type)
        assertEquals("MANUAL", request.source)
        assertEquals("2026-10-05T08:42:03+01:00", request.deviceTime)
        assertEquals(523_344_120L, request.monoMs)
        assertEquals(17, request.bootCount)
        assertEquals(34.0209, request.lat!!, 1e-9)
        assertEquals(-6.8416, request.lng!!, 1e-9)
        assertEquals(12.5f, request.accuracyM)
        assertFalse(request.mockLocation)
        assertEquals(1L, request.siteIdHint)
    }

    @Test
    fun `without GPS the position is omitted`() {
        val request = factory.build(PunchType.OUT, fix = null, siteIdHint = null)
        assertEquals("OUT", request.type)
        assertNull(request.lat)
        assertNull(request.lng)
        assertNull(request.accuracyM)
    }

    @Test
    fun `mock location is flagged`() {
        val request = factory.build(PunchType.IN, Fix(0.0, 0.0, 5f, isMock = true), null)
        assertTrue(request.mockLocation)
    }

    @Test
    fun `each tap gets a new client uuid`() {
        val a = factory.build(PunchType.IN, null, null)
        val b = factory.build(PunchType.IN, null, null)
        assertNotEquals(a.clientUuid, b.clientUuid)
    }
}
