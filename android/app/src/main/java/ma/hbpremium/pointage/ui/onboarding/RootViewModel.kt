package ma.hbpremium.pointage.ui.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.context.ContextRepository
import ma.hbpremium.pointage.data.prefs.AppPrefs
import ma.hbpremium.pointage.sync.SyncScheduler
import javax.inject.Inject

/** First-launch gates before the main screens (NFR-LEG-03, DE-AND-09). */
enum class Gate { CONSENT, PERMISSIONS, MAIN }

@HiltViewModel
class RootViewModel
    @Inject
    constructor(
        private val prefs: AppPrefs,
        private val context: ContextRepository,
        store: TokenStore,
        sync: SyncScheduler,
    ) : ViewModel() {
        private val owner = store.employeeId ?: -1

        val gate: StateFlow<Gate?> =
            combine(prefs.consentAt(owner), prefs.permissionsDone) { consent, permissions ->
                when {
                    consent == null -> Gate.CONSENT
                    !permissions -> Gate.PERMISSIONS
                    else -> Gate.MAIN
                }
            }.stateIn(viewModelScope, SharingStarted.Eagerly, null)

        init {
            sync.requestSync() // punches queued before the app was closed
            sendConsentIfNeeded()
        }

        fun acceptConsent() {
            viewModelScope.launch {
                prefs.acceptConsent(owner, System.currentTimeMillis())
                sendConsentIfNeeded()
            }
        }

        fun permissionsDone() {
            viewModelScope.launch { prefs.setPermissionsDone() }
        }

        /** The consent is recorded locally first; the server copy is retried at each start. */
        private fun sendConsentIfNeeded() {
            viewModelScope.launch {
                if (prefs.consentAt(owner).first() == null || prefs.consentSent(owner)) return@launch
                runCatching { context.sendConsent() }.onSuccess { prefs.markConsentSent(owner) }
            }
        }
    }
