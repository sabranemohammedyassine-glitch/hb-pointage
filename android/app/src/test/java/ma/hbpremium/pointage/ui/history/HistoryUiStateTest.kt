package ma.hbpremium.pointage.ui.history

import ma.hbpremium.pointage.data.api.HistoryPunch
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import org.junit.Assert.assertEquals
import org.junit.Test

/** FR-MOB-05 / DE-AND-08: queued punches are listed with a sync badge. */
class HistoryUiStateTest {
    @Test
    fun `queued punches come first and are not listed twice once synced`() {
        val server =
            listOf(
                HistoryPunch(1, "a", "IN", "MANUAL", "ACCEPTED", "2026-11-03T08:00:00Z", 1, "Rabat"),
                HistoryPunch(
                    2,
                    "b",
                    "OUT",
                    "AUTO_GEOFENCE",
                    "ACCEPTED_WITH_ANOMALY",
                    "2026-11-03T17:00:00Z",
                    1,
                    "Rabat",
                    listOf("AUTO_EXIT_UNCERTAIN"),
                    offline = true,
                ),
            )
        val queued =
            listOf(
                PendingPunchEntity(2, "c", 12, "IN", "MANUAL", "2026-11-04T08:00:00+01:00", "{}"),
                PendingPunchEntity(1, "b", 12, "OUT", "AUTO_GEOFENCE", "2026-11-03T18:00:00+01:00", "{}"),
                PendingPunchEntity(
                    3,
                    "d",
                    12,
                    "IN",
                    "MANUAL",
                    "2026-11-04T09:00:00+01:00",
                    "{}",
                    PendingPunchEntity.STATE_REFUSED,
                    "OUT_OF_ZONE",
                ),
            )
        val items = HistoryUiState(loading = false, server = server, queued = queued).items
        assertEquals(listOf("c", "d", "a", "b"), items.map { it.key })
        assertEquals(listOf("PENDING", "REFUSED", "ACCEPTED", "ACCEPTED_WITH_ANOMALY"), items.map { it.status })
        assertEquals("OUT_OF_ZONE", items[1].refusal)
        assertEquals(true, items[3].offline)
    }
}
