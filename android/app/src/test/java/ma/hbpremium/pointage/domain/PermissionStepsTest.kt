package ma.hbpremium.pointage.domain

import org.junit.Assert.assertEquals
import org.junit.Test

/** DE-AND-09: rationale → fine → background (Android 10+) → notifications (13+). */
class PermissionStepsTest {
    private val none = PermissionState(false, false, false, sdkInt = 34, autoExitEnabled = true)

    @Test
    fun `steps come in order`() {
        assertEquals(PermissionStep.FINE_LOCATION, nextPermissionStep(none))
        assertEquals(PermissionStep.BACKGROUND_LOCATION, nextPermissionStep(none.copy(fineGranted = true)))
        assertEquals(
            PermissionStep.NOTIFICATIONS,
            nextPermissionStep(none.copy(fineGranted = true, backgroundGranted = true)),
        )
        assertEquals(
            PermissionStep.DONE,
            nextPermissionStep(none.copy(fineGranted = true, backgroundGranted = true, notificationsGranted = true)),
        )
    }

    @Test
    fun `no background location without auto-exit or before Android 10`() {
        val fine = none.copy(fineGranted = true, notificationsGranted = true)
        assertEquals(PermissionStep.DONE, nextPermissionStep(fine.copy(autoExitEnabled = false)))
        assertEquals(PermissionStep.DONE, nextPermissionStep(fine.copy(sdkInt = 28)))
    }

    @Test
    fun `skipped steps are not asked again`() {
        val s = none.copy(skipped = setOf(PermissionStep.FINE_LOCATION, PermissionStep.NOTIFICATIONS))
        assertEquals(PermissionStep.DONE, nextPermissionStep(s))
    }
}
