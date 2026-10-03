package ma.hbpremium.pointage.autoexit

import ma.hbpremium.pointage.domain.isBackInside
import ma.hbpremium.pointage.location.Fix
import kotlin.math.max
import kotlin.math.min

/** The monitored site and the rule-set parameters of the grace window (FR-EXT-02/03). */
data class SamplerConfig(
    val lat: Double,
    val lng: Double,
    val radiusM: Int,
    val graceMin: Int,
    val confirmationsNeeded: Int,
    val maxAccuracyM: Int,
    val intervalMs: Long = DEFAULT_INTERVAL_MS,
) {
    companion object {
        const val DEFAULT_INTERVAL_MS = 150_000L
    }
}

sealed interface SamplerOutcome {
    /** The employee came back inside the zone: no exit (T06). */
    data object Returned : SamplerOutcome

    /** Exit concluded; its time is the first out-of-zone reading (FR-EXT-04). */
    data class Exited(
        val firstOutMonoMs: Long,
        val confirmations: Int,
        val maxAccuracyM: Float?,
        val certain: Boolean,
        /** Latest reading outside the zone, sent with the OUT. */
        val lastFix: Fix?,
    ) : SamplerOutcome
}

/**
 * Grace sampler (SDD §9.4). Pure logic: the clock, the location source and the delay are
 * injected, so the T06 scenarios run as plain unit tests.
 */
class GraceSampler(
    private val config: SamplerConfig,
    private val monoNow: () -> Long,
    private val readFix: suspend () -> Fix?,
    private val sleep: suspend (Long) -> Unit,
) {
    /** [firstOutMonoMs]: when the geofence reported the exit (defaults to now). */
    suspend fun run(firstOutMonoMs: Long = monoNow()): SamplerOutcome {
        val graceMs = config.graceMin * 60_000L
        var confirmations = 0
        var worstAccuracy: Float? = null
        var lastFix: Fix? = null
        while (true) {
            val elapsed = monoNow() - firstOutMonoMs
            if (elapsed >= graceMs) break
            sleep(min(config.intervalMs, graceMs - elapsed))
            val fix = readFix() ?: continue
            if (isBackInside(fix, config.lat, config.lng, config.radiusM)) return SamplerOutcome.Returned
            lastFix = fix
            val accuracy = fix.accuracyM
            if (accuracy != null && accuracy <= config.maxAccuracyM) {
                confirmations++
                worstAccuracy = max(worstAccuracy ?: 0f, accuracy)
            }
        }
        return SamplerOutcome.Exited(
            firstOutMonoMs = firstOutMonoMs,
            confirmations = confirmations,
            maxAccuracyM = worstAccuracy,
            certain = confirmations >= config.confirmationsNeeded,
            lastFix = lastFix,
        )
    }
}
