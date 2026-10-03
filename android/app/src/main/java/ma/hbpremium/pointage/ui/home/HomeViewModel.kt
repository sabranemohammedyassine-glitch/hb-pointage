package ma.hbpremium.pointage.ui.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ma.hbpremium.pointage.autoexit.AutoExitController
import ma.hbpremium.pointage.data.api.TodayResponse
import ma.hbpremium.pointage.data.auth.AuthRepository
import ma.hbpremium.pointage.data.context.ContextRepository
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import ma.hbpremium.pointage.data.punch.PunchOutcome
import ma.hbpremium.pointage.data.punch.PunchRepository
import ma.hbpremium.pointage.data.punch.PunchType
import ma.hbpremium.pointage.domain.GeoStatus
import ma.hbpremium.pointage.domain.PreCheck
import ma.hbpremium.pointage.domain.preCheck
import ma.hbpremium.pointage.location.Fix
import ma.hbpremium.pointage.location.LocationService
import ma.hbpremium.pointage.ui.UiError
import ma.hbpremium.pointage.ui.toUiError
import javax.inject.Inject

enum class PunchPhase { IDLE, LOCATING, SENDING }

/** An IN the local pre-check expects the server to refuse (FR-PNT-02): ask first. */
data class PreCheckWarning(
    val type: PunchType,
    val fix: Fix?,
    val check: PreCheck,
)

data class HomeUiState(
    val loading: Boolean = true,
    val today: TodayResponse? = null,
    val phase: PunchPhase = PunchPhase.IDLE,
    val error: UiError? = null,
    /** Last punch outcome, shown once in a snackbar (FR-MOB-08). */
    val result: PunchOutcome? = null,
    /** Today comes from the phone's cache: the network is down. */
    val offline: Boolean = false,
    /** Punches waiting in the offline queue, oldest last. */
    val queued: List<PendingPunchEntity> = emptyList(),
    val autoExitArmed: Boolean = false,
    val warning: PreCheckWarning? = null,
) {
    private val pending: List<PendingPunchEntity>
        get() = queued.filter { it.state == PendingPunchEntity.STATE_PENDING }

    val pendingCount: Int get() = pending.size

    /** Server status, overridden by the newest punch still waiting to be sent (SDD §7.4). */
    val status: String
        get() =
            when (pending.firstOrNull()?.type) {
                "IN" -> "PRESENT"
                "OUT" -> "EXITED"
                else -> today?.status ?: "NOT_PUNCHED"
            }

    // FR-MOB-04: actions follow the current status.
    val canPunchIn: Boolean get() = phase == PunchPhase.IDLE && today != null && status != "PRESENT"
    val canPunchOut: Boolean get() = phase == PunchPhase.IDLE && today != null && status != "NOT_PUNCHED" && status != "EXITED"
}

/** Home: today's site, schedule and status, Punch In/Out (FR-MOB-02…04, FR-PNT-01/02). */
@HiltViewModel
class HomeViewModel
    @Inject
    constructor(
        private val punches: PunchRepository,
        private val context: ContextRepository,
        private val location: LocationService,
        private val auth: AuthRepository,
        private val autoExit: AutoExitController,
    ) : ViewModel() {
        private val state = MutableStateFlow(HomeUiState())
        val uiState: StateFlow<HomeUiState> = state.asStateFlow()

        init {
            refresh()
            viewModelScope.launch { context.refreshContext() }
            viewModelScope.launch {
                punches.queued().collect { rows ->
                    val before = state.value.pendingCount
                    state.update { it.copy(queued = rows) }
                    // The queue emptied: the server now knows the real status.
                    if (before > 0 && state.value.pendingCount == 0) refresh()
                }
            }
            viewModelScope.launch { autoExit.armed.collect { armed -> state.update { it.copy(autoExitArmed = armed) } } }
        }

        fun refresh() {
            state.update { it.copy(loading = true, error = null) }
            viewModelScope.launch {
                try {
                    val loaded = context.today()
                    state.update { it.copy(loading = false, today = loaded.value, offline = loaded.fromCache) }
                    if (!loaded.fromCache) autoExit.update(loaded.value)
                } catch (e: Exception) {
                    state.update { it.copy(loading = false, error = e.toUiError()) }
                }
            }
        }

        /** [locationGranted] false still sends the punch; the server applies its GPS policy. */
        fun punch(
            type: PunchType,
            locationGranted: Boolean,
        ) {
            if (state.value.phase != PunchPhase.IDLE) return
            state.update { it.copy(phase = PunchPhase.LOCATING, error = null, result = null) }
            viewModelScope.launch {
                val fix = if (locationGranted) location.currentFix() else null
                val today = state.value.today
                val check = today?.let { preCheck(fix, it.sites, it.settings.gpsMaxAccuracyM) }
                if (type == PunchType.IN && check != null && wouldBeRefused(check, today)) {
                    state.update { it.copy(phase = PunchPhase.IDLE, warning = PreCheckWarning(type, fix, check)) }
                    return@launch
                }
                send(type, fix, check)
            }
        }

        fun confirmWarning() {
            val warning = state.value.warning ?: return
            state.update { it.copy(warning = null, phase = PunchPhase.SENDING) }
            viewModelScope.launch { send(warning.type, warning.fix, warning.check) }
        }

        fun dismissWarning() = state.update { it.copy(warning = null) }

        private suspend fun send(
            type: PunchType,
            fix: Fix?,
            check: PreCheck?,
        ) {
            state.update { it.copy(phase = PunchPhase.SENDING) }
            try {
                val hint =
                    check?.site?.id ?: state.value.today
                        ?.sites
                        ?.firstOrNull()
                        ?.id
                val outcome = punches.punch(type, fix, hint)
                state.update { it.copy(phase = PunchPhase.IDLE, result = outcome) }
                if (outcome is PunchOutcome.Queued) {
                    if (type == PunchType.OUT) autoExit.stop()
                } else {
                    refresh()
                }
            } catch (e: Exception) {
                state.update { it.copy(phase = PunchPhase.IDLE, error = e.toUiError()) }
            }
        }

        fun resultShown() = state.update { it.copy(result = null) }

        fun logout() {
            viewModelScope.launch {
                autoExit.stop()
                auth.logout()
            }
        }

        companion object {
            /** The server would refuse this IN under the company's policies (SDD §9.6). */
            fun wouldBeRefused(
                check: PreCheck,
                today: TodayResponse,
            ): Boolean =
                when (check.status) {
                    GeoStatus.INSIDE -> false
                    GeoStatus.OUT_OF_ZONE -> today.settings.outOfZonePolicy == "BLOCK"
                    GeoStatus.GPS_UNAVAILABLE, GeoStatus.GPS_INACCURATE -> today.settings.gpsPolicy == "REFUSE"
                }
        }
    }
