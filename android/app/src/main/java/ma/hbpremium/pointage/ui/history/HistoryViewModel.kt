package ma.hbpremium.pointage.ui.history

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ma.hbpremium.pointage.data.api.HistoryPunch
import ma.hbpremium.pointage.data.context.ContextRepository
import ma.hbpremium.pointage.data.local.PendingPunchEntity
import ma.hbpremium.pointage.data.punch.PunchRepository
import ma.hbpremium.pointage.ui.UiError
import ma.hbpremium.pointage.ui.toUiError
import javax.inject.Inject

/** One line of the history: a server punch or a punch still on the phone. */
data class HistoryItem(
    val key: String,
    val type: String,
    val time: String,
    val siteName: String?,
    val source: String,
    /** ACCEPTED, ACCEPTED_WITH_ANOMALY, PENDING (not sent yet) or REFUSED. */
    val status: String,
    val anomalies: List<String> = emptyList(),
    val offline: Boolean = false,
    val refusal: String? = null,
)

data class HistoryUiState(
    val loading: Boolean = true,
    val server: List<HistoryPunch> = emptyList(),
    val queued: List<PendingPunchEntity> = emptyList(),
    val fromCache: Boolean = false,
    val error: UiError? = null,
) {
    /** Queued punches first (they are the newest), then the server's, newest first. */
    val items: List<HistoryItem>
        get() {
            val sent = server.map { it.clientUuid }.toSet()
            val local =
                queued.filter { it.clientUuid !in sent }.map {
                    HistoryItem(
                        key = it.clientUuid,
                        type = it.type,
                        time = it.deviceTime,
                        siteName = null,
                        source = it.source,
                        status = if (it.state == PendingPunchEntity.STATE_REFUSED) "REFUSED" else "PENDING",
                        refusal = it.errorCode,
                    )
                }
            return local +
                server.map {
                    HistoryItem(
                        key = it.clientUuid,
                        type = it.type,
                        time = it.eventTime,
                        siteName = it.siteName,
                        source = it.source,
                        status = it.status,
                        anomalies = it.anomalies,
                        offline = it.offline,
                    )
                }
        }
}

/** Last 7 days of punches with source and validation status (FR-MOB-05, DE-AND-08). */
@HiltViewModel
class HistoryViewModel
    @Inject
    constructor(
        private val context: ContextRepository,
        punches: PunchRepository,
    ) : ViewModel() {
        private val state = MutableStateFlow(HistoryUiState())
        val uiState: StateFlow<HistoryUiState> = state.asStateFlow()

        init {
            refresh()
            viewModelScope.launch { punches.queued().collect { rows -> state.update { it.copy(queued = rows) } } }
        }

        fun refresh() {
            state.update { it.copy(loading = true, error = null) }
            viewModelScope.launch {
                try {
                    val loaded = context.history()
                    state.update { it.copy(loading = false, server = loaded.value, fromCache = loaded.fromCache) }
                } catch (e: Exception) {
                    state.update { it.copy(loading = false, error = e.toUiError()) }
                }
            }
        }
    }
