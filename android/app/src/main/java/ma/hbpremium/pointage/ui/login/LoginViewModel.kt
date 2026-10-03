package ma.hbpremium.pointage.ui.login

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ma.hbpremium.pointage.data.auth.AuthRepository
import ma.hbpremium.pointage.ui.UiError
import ma.hbpremium.pointage.ui.toUiError
import javax.inject.Inject

data class LoginUiState(
    val login: String = "",
    val pin: String = "",
    val busy: Boolean = false,
    val error: UiError? = null,
) {
    val canSubmit: Boolean get() = login.isNotBlank() && pin.length >= 4 && !busy
}

/** FR-AUT-02 / FR-MOB-01. Navigation follows AuthRepository.session, not this state. */
@HiltViewModel
class LoginViewModel
    @Inject
    constructor(
        private val auth: AuthRepository,
    ) : ViewModel() {
        private val state = MutableStateFlow(LoginUiState())
        val uiState: StateFlow<LoginUiState> = state.asStateFlow()

        fun onLoginChange(value: String) = state.update { it.copy(login = value, error = null) }

        fun onPinChange(value: String) = state.update { it.copy(pin = value.filter(Char::isDigit).take(12), error = null) }

        fun submit() {
            val current = state.value
            if (!current.canSubmit) return
            state.update { it.copy(busy = true, error = null) }
            viewModelScope.launch {
                try {
                    auth.login(current.login, current.pin)
                    state.update { LoginUiState() } // clears the PIN from memory
                } catch (e: Exception) {
                    state.update { it.copy(busy = false, pin = "", error = e.toUiError()) }
                }
            }
        }
    }
