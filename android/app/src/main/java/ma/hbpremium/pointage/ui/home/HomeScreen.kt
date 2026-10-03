package ma.hbpremium.pointage.ui.home

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import ma.hbpremium.pointage.R
import ma.hbpremium.pointage.data.api.PlannedDay
import ma.hbpremium.pointage.data.api.TodayResponse
import ma.hbpremium.pointage.data.punch.PunchOutcome
import ma.hbpremium.pointage.data.punch.PunchType
import ma.hbpremium.pointage.domain.GeoStatus
import ma.hbpremium.pointage.ui.common.anomalyLabel
import ma.hbpremium.pointage.ui.common.localTime
import ma.hbpremium.pointage.ui.common.punchTypeLabel
import ma.hbpremium.pointage.ui.common.refusalLabel
import ma.hbpremium.pointage.ui.common.sourceLabel
import ma.hbpremium.pointage.ui.text
import ma.hbpremium.pointage.ui.theme.StatusAnomaly
import ma.hbpremium.pointage.ui.theme.StatusExited
import ma.hbpremium.pointage.ui.theme.StatusNotPunched
import ma.hbpremium.pointage.ui.theme.StatusPresent
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(viewModel: HomeViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val snackbar = remember { SnackbarHostState() }
    var pending by rememberSaveable { mutableStateOf<PunchType?>(null) }
    var showRationale by rememberSaveable { mutableStateOf(false) }

    fun granted() =
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) ==
            PackageManager.PERMISSION_GRANTED

    val permissionLauncher =
        rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
            val ok = result.values.any { it }
            pending?.let { viewModel.punch(it, locationGranted = ok) }
            pending = null
        }

    fun onPunch(type: PunchType) {
        if (granted()) {
            viewModel.punch(type, locationGranted = true)
        } else {
            pending = type
            showRationale = true // FR-MOB-07: explain before the system prompt
        }
    }

    val resultText = state.result?.let { outcomeText(it, state.today?.timezone) }
    LaunchedEffect(resultText) {
        if (resultText != null) {
            snackbar.showSnackbar(resultText)
            viewModel.resultShown()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.app_name)) },
                actions = {
                    IconButton(onClick = viewModel::refresh) {
                        Icon(Icons.Default.Refresh, contentDescription = stringResource(R.string.refresh))
                    }
                    IconButton(onClick = viewModel::logout) {
                        Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = stringResource(R.string.logout))
                    }
                },
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Column(
            modifier =
                Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(16.dp)
                    .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            val today = state.today
            if (today == null && state.loading) {
                CircularProgressIndicator(modifier = Modifier.align(Alignment.CenterHorizontally))
            }
            if (today != null) {
                Text(
                    stringResource(R.string.home_hello, today.fullName),
                    style = MaterialTheme.typography.headlineSmall,
                )
                if (state.offline) {
                    Text(stringResource(R.string.home_offline), color = MaterialTheme.colorScheme.error)
                }
                StatusBanner(state.status)
                if (state.pendingCount > 0) {
                    Text(pluralStringResource(R.plurals.home_pending_sync, state.pendingCount, state.pendingCount))
                }
                if (state.autoExitArmed) {
                    Text(stringResource(R.string.home_auto_exit_on), style = MaterialTheme.typography.bodyMedium)
                }
                today.day?.anomalies?.takeIf { it.isNotEmpty() }?.let { codes ->
                    Text(
                        stringResource(R.string.home_day_anomalies, codes.map { anomalyLabel(it) }.joinToString(", ")),
                        color = StatusAnomaly,
                    )
                }
                today.schedule?.let { ScheduleCard(it, today.timezone) }
                SiteCard(today)
            }
            state.error?.let { Text(it.text(), color = MaterialTheme.colorScheme.error) }

            // NFR-USA-01: one tap from the home screen, large buttons.
            PunchButton(
                label = stringResource(R.string.punch_in),
                enabled = state.canPunchIn,
                busy = state.phase != PunchPhase.IDLE,
                color = StatusPresent,
                onClick = { onPunch(PunchType.IN) },
            )
            PunchButton(
                label = stringResource(R.string.punch_out),
                enabled = state.canPunchOut,
                busy = state.phase != PunchPhase.IDLE,
                color = StatusExited,
                onClick = { onPunch(PunchType.OUT) },
            )
            when (state.phase) {
                PunchPhase.LOCATING -> Text(stringResource(R.string.punch_locating))
                PunchPhase.SENDING -> Text(stringResource(R.string.punch_sending))
                PunchPhase.IDLE -> Unit
            }
        }
    }

    state.warning?.let { warning ->
        val message =
            when (warning.check.status) {
                GeoStatus.OUT_OF_ZONE ->
                    stringResource(
                        R.string.precheck_out_of_zone,
                        warning.check.distanceM?.roundToInt() ?: 0,
                        warning.check.site
                            ?.name
                            .orEmpty(),
                    )
                GeoStatus.GPS_INACCURATE -> stringResource(R.string.precheck_gps_inaccurate)
                else -> stringResource(R.string.precheck_gps_unavailable)
            }
        AlertDialog(
            onDismissRequest = viewModel::dismissWarning,
            title = { Text(stringResource(R.string.precheck_title)) },
            text = { Text(message) },
            confirmButton = {
                TextButton(onClick = viewModel::confirmWarning) { Text(stringResource(R.string.precheck_send_anyway)) }
            },
            dismissButton = {
                TextButton(onClick = viewModel::dismissWarning) { Text(stringResource(R.string.cancel)) }
            },
        )
    }

    if (showRationale) {
        AlertDialog(
            onDismissRequest = { showRationale = false },
            title = { Text(stringResource(R.string.permission_title)) },
            text = { Text(stringResource(R.string.permission_rationale)) },
            confirmButton = {
                TextButton(onClick = {
                    showRationale = false
                    permissionLauncher.launch(
                        arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION),
                    )
                }) { Text(stringResource(R.string.permission_grant)) }
            },
        )
    }
}

@Composable
private fun StatusBanner(status: String) {
    val (label, color) =
        when (status) {
            "PRESENT" -> R.string.status_PRESENT to StatusPresent
            "EXITED" -> R.string.status_EXITED to StatusExited
            "ANOMALY" -> R.string.status_ANOMALY to StatusAnomaly
            else -> R.string.status_NOT_PUNCHED to StatusNotPunched
        }
    Surface(color = color, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth()) {
        Text(
            stringResource(label),
            color = Color.White,
            fontSize = 24.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(16.dp),
        )
    }
}

@Composable
private fun ScheduleCard(
    day: PlannedDay,
    zone: String,
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(stringResource(R.string.home_schedule), style = MaterialTheme.typography.labelLarge)
            Text(plannedDayText(day, zone), style = MaterialTheme.typography.titleMedium)
        }
    }
}

/** "08:30 – 16:30 (pause 30 min)", "Repos", "Jour férié : …" (FR-MOB-02/06). */
@Composable
fun plannedDayText(
    day: PlannedDay,
    zone: String?,
): String =
    when (day.kind) {
        "WORKING" -> {
            val hours = stringResource(R.string.schedule_hours, localTime(day.expectedIn, zone), localTime(day.expectedOut, zone))
            if (day.breakMinutes > 0) stringResource(R.string.schedule_with_break, hours, day.breakMinutes) else hours
        }
        "HOLIDAY" -> stringResource(R.string.schedule_holiday, day.label.orEmpty())
        "EXCUSED" -> stringResource(R.string.schedule_excused)
        "REST" -> stringResource(R.string.schedule_rest)
        else -> stringResource(R.string.schedule_none)
    }

@Composable
private fun SiteCard(today: TodayResponse) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(stringResource(R.string.home_today, today.date), style = MaterialTheme.typography.labelLarge)
            if (today.sites.isEmpty()) {
                Text(stringResource(R.string.home_no_site), color = MaterialTheme.colorScheme.error)
            }
            today.sites.forEach { site ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(site.name, style = MaterialTheme.typography.titleMedium)
                }
                site.city?.let { Text(it) }
                Text(stringResource(R.string.home_radius, site.radiusM))
                if (site.assignmentKind == "TEMPORARY") Text(stringResource(R.string.home_temporary))
            }
            today.lastPunch?.let {
                Text(stringResource(R.string.home_last_punch, punchTypeLabel(it.type), localTime(it.eventTime, today.timezone)))
                if (it.source != "MANUAL") Text(sourceLabel(it.source), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
private fun PunchButton(
    label: String,
    enabled: Boolean,
    busy: Boolean,
    color: Color,
    onClick: () -> Unit,
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        colors = ButtonDefaults.buttonColors(containerColor = color),
        modifier = Modifier.fillMaxWidth().height(72.dp),
    ) {
        if (busy && enabled) {
            CircularProgressIndicator(modifier = Modifier.size(28.dp), color = Color.White)
        } else {
            Text(label, fontSize = 20.sp)
        }
    }
}

@Composable
private fun outcomeText(
    outcome: PunchOutcome,
    zone: String?,
): String =
    when (outcome) {
        is PunchOutcome.Queued -> stringResource(R.string.punch_queued, punchTypeLabel(outcome.request.type))
        is PunchOutcome.Refused -> refusalLabel(outcome.code)
        is PunchOutcome.Accepted -> {
            val result = outcome.response
            val type = punchTypeLabel(result.type)
            when {
                result.duplicate -> stringResource(R.string.punch_duplicate)
                result.anomalies.isNotEmpty() ->
                    stringResource(R.string.punch_accepted_anomaly, type, result.anomalies.map { anomalyLabel(it) }.joinToString(", "))
                else -> {
                    val distance =
                        result.distanceM?.let { stringResource(R.string.distance_m, it.roundToInt()) }
                            ?: stringResource(R.string.distance_unknown)
                    stringResource(R.string.punch_accepted, type, localTime(result.eventTime, zone), result.site?.name.orEmpty(), distance)
                }
            }
        }
    }
