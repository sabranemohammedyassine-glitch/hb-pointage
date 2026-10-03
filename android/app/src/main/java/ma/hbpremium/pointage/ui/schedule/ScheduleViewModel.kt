package ma.hbpremium.pointage.ui.schedule

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ma.hbpremium.pointage.data.api.PlannedDay
import ma.hbpremium.pointage.data.context.ContextRepository
import ma.hbpremium.pointage.ui.UiError
import ma.hbpremium.pointage.ui.toUiError
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.temporal.TemporalAdjusters
import javax.inject.Inject

data class ScheduleUiState(
    val loading: Boolean = true,
    val days: List<PlannedDay> = emptyList(),
    val fromCache: Boolean = false,
    val error: UiError? = null,
)

/** Monday of this week to Sunday of next week. */
fun twoWeeks(today: LocalDate): Pair<LocalDate, LocalDate> {
    val monday = today.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))
    return monday to monday.plusDays(13)
}

/** Current and next week, read-only (FR-MOB-06, DE-AND-08). */
@HiltViewModel
class ScheduleViewModel
    @Inject
    constructor(
        private val context: ContextRepository,
    ) : ViewModel() {
        private val state = MutableStateFlow(ScheduleUiState())
        val uiState: StateFlow<ScheduleUiState> = state.asStateFlow()

        init {
            refresh()
        }

        fun refresh() {
            state.update { it.copy(loading = true, error = null) }
            val (from, to) = twoWeeks(LocalDate.now())
            viewModelScope.launch {
                try {
                    val loaded = context.schedule(from, to)
                    state.update { it.copy(loading = false, days = loaded.value, fromCache = loaded.fromCache) }
                } catch (e: Exception) {
                    state.update { it.copy(loading = false, error = e.toUiError()) }
                }
            }
        }
    }
