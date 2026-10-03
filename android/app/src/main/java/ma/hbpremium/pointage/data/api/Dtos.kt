package ma.hbpremium.pointage.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// Wire types of the Attendance API (SDD §6). Field names follow the JSON contract.

@Serializable
data class MobileLoginRequest(
    val login: String,
    val pin: String,
    @SerialName("device_uid") val deviceUid: String,
    @SerialName("device_model") val deviceModel: String? = null,
)

@Serializable
data class RefreshRequest(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class Me(
    val kind: String,
    val id: Long,
    @SerialName("full_name") val fullName: String,
    @SerialName("company_id") val companyId: Long? = null,
    val roles: List<String> = emptyList(),
    @SerialName("employee_id") val employeeId: Long? = null,
)

@Serializable
data class TokenResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("expires_in") val expiresIn: Int,
    @SerialName("refresh_token") val refreshToken: String? = null,
    val me: Me,
)

@Serializable
data class TodaySite(
    val id: Long,
    val name: String,
    val city: String? = null,
    val lat: Double,
    val lng: Double,
    @SerialName("radius_m") val radiusM: Int,
    @SerialName("assignment_kind") val assignmentKind: String,
)

@Serializable
data class LastPunch(
    val type: String,
    val source: String = "MANUAL",
    @SerialName("event_time") val eventTime: String,
    @SerialName("site_id") val siteId: Long? = null,
    val status: String,
)

/** A resolved schedule day (FR-MOB-02/06). `kind`: WORKING, REST, HOLIDAY, EXCUSED, NONE. */
@Serializable
data class PlannedDay(
    val date: String,
    val kind: String,
    @SerialName("expected_in") val expectedIn: String? = null,
    @SerialName("expected_out") val expectedOut: String? = null,
    @SerialName("break_minutes") val breakMinutes: Int = 0,
    val label: String? = null,
)

/** Rule-set parameters the app applies locally (pre-check, auto-exit). */
@Serializable
data class MobileSettings(
    @SerialName("gps_policy") val gpsPolicy: String = "ACCEPT_WITH_ANOMALY",
    @SerialName("gps_max_accuracy_m") val gpsMaxAccuracyM: Int = 100,
    @SerialName("out_of_zone_policy") val outOfZonePolicy: String = "ACCEPT_WITH_ANOMALY",
    @SerialName("auto_exit_enabled") val autoExitEnabled: Boolean = true,
    @SerialName("auto_exit_grace_min") val autoExitGraceMin: Int = 10,
    @SerialName("auto_exit_confirmations") val autoExitConfirmations: Int = 3,
)

@Serializable
data class OpenDay(
    @SerialName("work_date") val workDate: String,
    val status: String,
    @SerialName("actual_in") val actualIn: String? = null,
    val anomalies: List<String> = emptyList(),
)

@Serializable
data class TodayResponse(
    @SerialName("employee_id") val employeeId: Long,
    @SerialName("full_name") val fullName: String,
    val date: String,
    val timezone: String,
    val sites: List<TodaySite>,
    val status: String,
    @SerialName("last_punch") val lastPunch: LastPunch? = null,
    val schedule: PlannedDay? = null,
    val day: OpenDay? = null,
    val settings: MobileSettings = MobileSettings(),
    @SerialName("consent_at") val consentAt: String? = null,
)

/** How the app concluded an automatic exit (SDD §6.3, §9.4). */
@Serializable
data class AutoExitMeta(
    @SerialName("first_out_at_mono_ms") val firstOutAtMonoMs: Long,
    val confirmations: Int,
    @SerialName("max_accuracy_m") val maxAccuracyM: Float? = null,
    @SerialName("grace_min") val graceMin: Int,
    val certain: Boolean,
    @SerialName("sent_at_mono_ms") val sentAtMonoMs: Long? = null,
)

/** Punch contract, SDD §6.3 (FR-PNT-01). */
@Serializable
data class PunchRequest(
    @SerialName("client_uuid") val clientUuid: String,
    val type: String,
    val source: String = "MANUAL",
    @SerialName("device_time") val deviceTime: String,
    @SerialName("mono_ms") val monoMs: Long,
    @SerialName("boot_count") val bootCount: Int? = null,
    val lat: Double? = null,
    val lng: Double? = null,
    @SerialName("accuracy_m") val accuracyM: Float? = null,
    @SerialName("mock_location") val mockLocation: Boolean = false,
    @SerialName("site_id_hint") val siteIdHint: Long? = null,
    @SerialName("auto_exit_meta") val autoExitMeta: AutoExitMeta? = null,
)

@Serializable
data class SiteRef(
    val id: Long,
    val name: String,
)

@Serializable
data class DaySummary(
    @SerialName("work_date") val workDate: String,
    val status: String,
    @SerialName("expected_in") val expectedIn: String? = null,
    @SerialName("expected_out") val expectedOut: String? = null,
)

@Serializable
data class PunchResponse(
    @SerialName("punch_id") val punchId: Long,
    val result: String,
    val duplicate: Boolean = false,
    val type: String,
    val source: String = "MANUAL",
    @SerialName("event_time") val eventTime: String,
    val offline: Boolean = false,
    val site: SiteRef? = null,
    @SerialName("distance_m") val distanceM: Double? = null,
    val anomalies: List<String> = emptyList(),
    val day: DaySummary? = null,
)

/** Offline queue upload (FR-SYN-02…05). */
@Serializable
data class SyncRequest(
    val items: List<PunchRequest>,
    @SerialName("sync_mono_ms") val syncMonoMs: Long,
    @SerialName("sync_boot_count") val syncBootCount: Int? = null,
    @SerialName("sync_device_time") val syncDeviceTime: String? = null,
)

@Serializable
data class SyncItemResult(
    @SerialName("client_uuid") val clientUuid: String,
    val result: String,
    val punch: PunchResponse? = null,
    @SerialName("error_code") val errorCode: String? = null,
    val error: String? = null,
)

@Serializable
data class SyncResponse(
    val items: List<SyncItemResult>,
)

/** A recent punch (FR-MOB-05). */
@Serializable
data class HistoryPunch(
    val id: Long,
    @SerialName("client_uuid") val clientUuid: String,
    val type: String,
    val source: String,
    val status: String,
    @SerialName("event_time") val eventTime: String,
    @SerialName("site_id") val siteId: Long? = null,
    @SerialName("site_name") val siteName: String? = null,
    val anomalies: List<String> = emptyList(),
    val offline: Boolean = false,
)

@Serializable
data class ContextDay(
    val schedule: PlannedDay,
    val sites: List<TodaySite>,
)

/** Geofences and schedules for the offline pre-check (FR-SYN-06). */
@Serializable
data class ContextCache(
    @SerialName("generated_at") val generatedAt: String,
    val timezone: String,
    val settings: MobileSettings,
    val days: List<ContextDay>,
)

@Serializable
data class ConsentResponse(
    @SerialName("consent_at") val consentAt: String,
)

/** RFC 7807 error body (SDD §6.1). */
@Serializable
data class Problem(
    val title: String = "",
    val status: Int = 0,
    val code: String = "",
)
