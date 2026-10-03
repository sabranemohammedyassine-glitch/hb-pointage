package ma.hbpremium.pointage.domain

import ma.hbpremium.pointage.data.api.TodaySite
import ma.hbpremium.pointage.location.Fix
import org.junit.Assert.assertEquals
import org.junit.Test

class GeoTest {
    private val rabat = TodaySite(1, "Rabat", null, 34.020882, -6.841650, 100, "PRINCIPAL")
    private val meknes = TodaySite(2, "Meknès", null, 33.895, -5.5547, 150, "TEMPORARY")

    @Test
    fun `haversine matches the server within a metre`() {
        // tests/integration/test_punch.py: 0.0001° of latitude is about 11.1 m.
        assertEquals(11.1, haversineM(34.020882, -6.841650, 34.020982, -6.841650), 0.5)
    }

    @Test
    fun `inside the nearest site`() {
        val check = preCheck(Fix(33.8951, -5.5547, 10f, false), listOf(rabat, meknes), 100)
        assertEquals(GeoStatus.INSIDE, check.status)
        assertEquals(meknes, check.site)
    }

    @Test
    fun `out of zone, inaccurate, unavailable`() {
        assertEquals(GeoStatus.OUT_OF_ZONE, preCheck(Fix(34.03, -6.84165, 10f, false), listOf(rabat), 100).status)
        assertEquals(GeoStatus.GPS_INACCURATE, preCheck(Fix(34.020882, -6.84165, 150f, false), listOf(rabat), 100).status)
        assertEquals(GeoStatus.GPS_UNAVAILABLE, preCheck(null, listOf(rabat), 100).status)
    }
}
