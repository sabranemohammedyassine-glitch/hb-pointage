package ma.hbpremium.pointage.domain

import ma.hbpremium.pointage.data.api.TodaySite
import ma.hbpremium.pointage.location.Fix
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

private const val EARTH_RADIUS_M = 6_371_000.0

/** Same formula as the server's `engine.geo.haversine_m`. */
fun haversineM(
    lat1: Double,
    lng1: Double,
    lat2: Double,
    lng2: Double,
): Double {
    val p1 = Math.toRadians(lat1)
    val p2 = Math.toRadians(lat2)
    val dPhi = Math.toRadians(lat2 - lat1)
    val dLambda = Math.toRadians(lng2 - lng1)
    val a = sin(dPhi / 2) * sin(dPhi / 2) + cos(p1) * cos(p2) * sin(dLambda / 2) * sin(dLambda / 2)
    return 2 * EARTH_RADIUS_M * asin(sqrt(a))
}

enum class GeoStatus { INSIDE, OUT_OF_ZONE, GPS_UNAVAILABLE, GPS_INACCURATE }

data class PreCheck(
    val status: GeoStatus,
    val site: TodaySite?,
    val distanceM: Double?,
)

/**
 * Local geofence pre-check before sending (FR-PNT-02). The server re-checks every punch
 * (FR-PNT-03); this only lets the employee know before tapping through.
 */
fun preCheck(
    fix: Fix?,
    sites: List<TodaySite>,
    maxAccuracyM: Int,
): PreCheck {
    if (sites.isEmpty()) return PreCheck(GeoStatus.OUT_OF_ZONE, null, null)
    if (fix == null) return PreCheck(GeoStatus.GPS_UNAVAILABLE, sites.first(), null)
    val nearest =
        sites
            .map { it to haversineM(it.lat, it.lng, fix.lat, fix.lng) }
            .minBy { (site, d) -> if (d <= site.radiusM) -1.0 else d }
    val (site, distance) = nearest
    val status =
        when {
            fix.accuracyM == null || fix.accuracyM > maxAccuracyM -> GeoStatus.GPS_INACCURATE
            distance <= site.radiusM -> GeoStatus.INSIDE
            else -> GeoStatus.OUT_OF_ZONE
        }
    return PreCheck(status, site, distance)
}

/** Grace-window re-entry test (SDD §9.4): inside once the fix's error circle touches the zone. */
fun isBackInside(
    fix: Fix,
    lat: Double,
    lng: Double,
    radiusM: Int,
): Boolean {
    val slack = min((fix.accuracyM ?: 0f).toDouble(), 50.0)
    return haversineM(lat, lng, fix.lat, fix.lng) <= radiusM + slack
}
