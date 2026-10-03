package ma.hbpremium.pointage.ui.common

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import ma.hbpremium.pointage.R
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

const val DEFAULT_ZONE = "Africa/Casablanca"
private val HHMM = DateTimeFormatter.ofPattern("HH:mm")
private val DAY = DateTimeFormatter.ofPattern("EEE d MMM", Locale.FRENCH)

/** "08:30" in the company time zone, or the raw value if it cannot be parsed. */
fun localTime(
    iso: String?,
    zone: String?,
): String {
    if (iso == null) return "—"
    return runCatching {
        OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.of(zone ?: DEFAULT_ZONE)).format(HHMM)
    }.getOrDefault(iso)
}

fun localDay(
    iso: String,
    zone: String?,
): String =
    runCatching {
        OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.of(zone ?: DEFAULT_ZONE)).format(DAY)
    }.getOrElse { runCatching { LocalDate.parse(iso).format(DAY) }.getOrDefault(iso) }

@Composable
fun punchTypeLabel(type: String): String = stringResource(if (type == "IN") R.string.punch_type_IN else R.string.punch_type_OUT)

/** FR-EXT-07: automatic punches are labelled differently from manual ones. */
@Composable
fun sourceLabel(source: String): String =
    when (source) {
        "AUTO_GEOFENCE" -> stringResource(R.string.source_AUTO_GEOFENCE)
        "AUTO_SAFETY_CLOSE" -> stringResource(R.string.source_AUTO_SAFETY_CLOSE)
        "HR_CORRECTION" -> stringResource(R.string.source_HR_CORRECTION)
        else -> stringResource(R.string.source_MANUAL)
    }

@Composable
fun anomalyLabel(code: String): String =
    when (code) {
        "OUT_OF_ZONE" -> stringResource(R.string.anomaly_OUT_OF_ZONE)
        "GPS_UNAVAILABLE" -> stringResource(R.string.anomaly_GPS_UNAVAILABLE)
        "GPS_INACCURATE" -> stringResource(R.string.anomaly_GPS_INACCURATE)
        "MOCK_LOCATION" -> stringResource(R.string.anomaly_MOCK_LOCATION)
        "CLOCK_DRIFT" -> stringResource(R.string.anomaly_CLOCK_DRIFT)
        "OFFLINE_LATE_SYNC" -> stringResource(R.string.anomaly_OFFLINE_LATE_SYNC)
        "AUTO_EXIT_UNCERTAIN" -> stringResource(R.string.anomaly_AUTO_EXIT_UNCERTAIN)
        "UNCLOSED" -> stringResource(R.string.anomaly_UNCLOSED)
        "MISSING_IN" -> stringResource(R.string.anomaly_MISSING_IN)
        "MISSING_OUT" -> stringResource(R.string.anomaly_MISSING_OUT)
        "INCOHERENT_SEQUENCE" -> stringResource(R.string.anomaly_INCOHERENT_SEQUENCE)
        "NO_SCHEDULE" -> stringResource(R.string.anomaly_NO_SCHEDULE)
        else -> code
    }

/** Reason of a refused punch (FR-MOB-08). */
@Composable
fun refusalLabel(code: String): String =
    when (code) {
        "OUT_OF_ZONE" -> stringResource(R.string.refused_OUT_OF_ZONE)
        "GPS_UNAVAILABLE" -> stringResource(R.string.refused_GPS_UNAVAILABLE)
        "GPS_INACCURATE" -> stringResource(R.string.refused_GPS_INACCURATE)
        "NO_ASSIGNMENT" -> stringResource(R.string.error_no_assignment)
        else -> stringResource(R.string.refused_other, code)
    }
