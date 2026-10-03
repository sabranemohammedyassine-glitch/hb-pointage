package ma.hbpremium.pointage.ui.home

import ma.hbpremium.pointage.data.api.TodayResponse
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** FR-MOB-04: Punch In/Out are enabled according to the current status. */
class HomeUiStateTest {
    private fun state(
        status: String,
        phase: PunchPhase = PunchPhase.IDLE,
    ) = HomeUiState(
        loading = false,
        phase = phase,
        today = TodayResponse(1, "Hassan El Amrani", "2026-10-05", "Africa/Casablanca", emptyList(), status),
    )

    @Test
    fun `not punched allows only punch in`() {
        val s = state("NOT_PUNCHED")
        assertTrue(s.canPunchIn)
        assertFalse(s.canPunchOut)
    }

    @Test
    fun `present allows only punch out`() {
        val s = state("PRESENT")
        assertFalse(s.canPunchIn)
        assertTrue(s.canPunchOut)
    }

    @Test
    fun `exited allows a new punch in (multi-pair day)`() {
        val s = state("EXITED")
        assertTrue(s.canPunchIn)
        assertFalse(s.canPunchOut)
    }

    @Test
    fun `nothing is enabled while a punch is in progress or before today is loaded`() {
        val busy = state("NOT_PUNCHED", PunchPhase.SENDING)
        assertFalse(busy.canPunchIn)
        assertFalse(HomeUiState(loading = true).canPunchIn)
    }

    @Test
    fun `a punch waiting for sync decides the status shown (SDD 7_4)`() {
        val queuedIn = PendingPunchEntity(1, "u", 12, "IN", "MANUAL", "2026-11-03T08:00:00+01:00", "{}")
        val s = state("NOT_PUNCHED").copy(queued = listOf(queuedIn))
        assertEquals("PRESENT", s.status)
        assertEquals(1, s.pendingCount)
        assertTrue(s.canPunchOut)
        val refused = queuedIn.copy(state = PendingPunchEntity.STATE_REFUSED)
        assertEquals("NOT_PUNCHED", state("NOT_PUNCHED").copy(queued = listOf(refused)).status)
    }
}
