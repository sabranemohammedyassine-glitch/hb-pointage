package ma.hbpremium.pointage.autoexit

import kotlinx.coroutines.test.runTest
import ma.hbpremium.pointage.location.Fix
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** SDD §9.4 grace sampler — T06 "temporary GPS exit" and FR-EXT-02…04. */
class GraceSamplerTest {
    private val site = SamplerConfig(lat = 34.0, lng = -6.8, radiusM = 100, graceMin = 10, confirmationsNeeded = 3, maxAccuracyM = 50)
    private val outside = Fix(34.01, -6.8, 15f, isMock = false) // about 1.1 km away
    private val inside = Fix(34.0002, -6.8, 15f, isMock = false)

    private class Script(
        fixes: List<Fix?>,
    ) {
        var now = 5_000_000L
        val reads = fixes.toMutableList()
        val sleeps = mutableListOf<Long>()

        fun sampler(config: SamplerConfig) =
            GraceSampler(
                config,
                monoNow = { now },
                readFix = { if (reads.isEmpty()) null else reads.removeAt(0) },
                sleep = {
                    sleeps += it
                    now += it
                },
            )
    }

    @Test
    fun `coming back inside during the grace window cancels the exit (T06)`() =
        runTest {
            val s = Script(listOf(outside, inside, outside))
            assertEquals(SamplerOutcome.Returned, s.sampler(site).run())
            assertEquals(2, s.sleeps.size)
        }

    @Test
    fun `N accurate readings outside confirm a certain exit dated at the first one`() =
        runTest {
            val s = Script(List(4) { outside })
            val start = s.now
            val out = s.sampler(site).run() as SamplerOutcome.Exited
            assertEquals(start, out.firstOutMonoMs)
            assertEquals(4, out.confirmations)
            assertTrue(out.certain)
            assertEquals(15f, out.maxAccuracyM)
            assertEquals(outside, out.lastFix)
            // Samples every 150 s until the 10 min grace delay has passed.
            assertEquals(listOf(150_000L, 150_000L, 150_000L, 150_000L), s.sleeps)
        }

    @Test
    fun `inaccurate or missing readings make the exit uncertain (FR-EXT-08)`() =
        runTest {
            val blurry = Fix(34.01, -6.8, 200f, isMock = false)
            val out = Script(listOf(blurry, null, outside, blurry)).sampler(site).run() as SamplerOutcome.Exited
            assertEquals(1, out.confirmations)
            assertFalse(out.certain)
        }

    @Test
    fun `an inaccurate fix whose error circle touches the zone counts as back inside`() =
        runTest {
            // 130 m from the centre with 40 m accuracy: 130 <= 100 + 40.
            val edge = Fix(34.00117, -6.8, 40f, isMock = false)
            assertEquals(SamplerOutcome.Returned, Script(listOf(edge)).sampler(site).run())
        }

    @Test
    fun `the grace window counts from the geofence event, not from the service start`() =
        runTest {
            val s = Script(List(4) { outside })
            val firstOut = s.now - 9 * 60_000 // the OS reported the exit 9 minutes ago
            val out = s.sampler(site).run(firstOut) as SamplerOutcome.Exited
            assertEquals(listOf(60_000L), s.sleeps)
            assertEquals(1, out.confirmations)
            assertFalse(out.certain)
        }
}
