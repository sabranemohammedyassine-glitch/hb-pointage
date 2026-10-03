package ma.hbpremium.pointage.domain

/** Order of the permission requests (DE-AND-09, FR-MOB-07). */
enum class PermissionStep { FINE_LOCATION, BACKGROUND_LOCATION, NOTIFICATIONS, DONE }

data class PermissionState(
    val fineGranted: Boolean,
    val backgroundGranted: Boolean,
    val notificationsGranted: Boolean,
    val sdkInt: Int,
    val autoExitEnabled: Boolean,
    /** Steps the employee chose to skip for now. */
    val skipped: Set<PermissionStep> = emptySet(),
)

/**
 * Next permission to ask for: precise location first; background location only when the
 * rule set enables auto-exit (Android 10+); notifications on Android 13+, for the
 * "departure monitoring" notice.
 */
fun nextPermissionStep(s: PermissionState): PermissionStep {
    fun wanted(step: PermissionStep) = step !in s.skipped
    return when {
        !s.fineGranted && wanted(PermissionStep.FINE_LOCATION) -> PermissionStep.FINE_LOCATION
        s.fineGranted &&
            s.autoExitEnabled &&
            s.sdkInt >= 29 &&
            !s.backgroundGranted &&
            wanted(PermissionStep.BACKGROUND_LOCATION) -> PermissionStep.BACKGROUND_LOCATION
        s.sdkInt >= 33 && !s.notificationsGranted && wanted(PermissionStep.NOTIFICATIONS) ->
            PermissionStep.NOTIFICATIONS
        else -> PermissionStep.DONE
    }
}
