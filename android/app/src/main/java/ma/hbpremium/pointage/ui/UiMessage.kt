package ma.hbpremium.pointage.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import ma.hbpremium.pointage.R
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure

/**
 * Error shown to the user. ViewModels produce these (no Android resources there, so they
 * stay unit-testable); composables turn them into French text (NFR-USA-02).
 */
sealed interface UiError {
    data object InvalidCredentials : UiError

    data object Inactive : UiError

    data object TooManyAttempts : UiError

    data object NoAssignment : UiError

    data object SessionExpired : UiError

    data object Network : UiError

    data class Other(
        val detail: String,
    ) : UiError
}

fun Throwable.toUiError(): UiError {
    val failure = (this as? ApiException)?.failure ?: return UiError.Other(message ?: "")
    return when (failure) {
        ApiFailure.Network -> UiError.Network
        is ApiFailure.Unexpected -> UiError.Other(failure.message)
        is ApiFailure.Http ->
            when (failure.code) {
                "INVALID_CREDENTIALS" -> UiError.InvalidCredentials
                "INACTIVE_EMPLOYEE", "ACCOUNT_INACTIVE" -> UiError.Inactive
                "TOO_MANY_ATTEMPTS" -> UiError.TooManyAttempts
                "NO_ASSIGNMENT" -> UiError.NoAssignment
                "UNAUTHORIZED", "TOKEN_EXPIRED", "INVALID_REFRESH_TOKEN" -> UiError.SessionExpired
                else -> UiError.Other(failure.title.ifBlank { failure.code })
            }
    }
}

@Composable
fun UiError.text(): String =
    when (this) {
        UiError.InvalidCredentials -> stringResource(R.string.error_invalid_credentials)
        UiError.Inactive -> stringResource(R.string.error_inactive)
        UiError.TooManyAttempts -> stringResource(R.string.error_too_many)
        UiError.NoAssignment -> stringResource(R.string.error_no_assignment)
        UiError.SessionExpired -> stringResource(R.string.error_session_expired)
        UiError.Network -> stringResource(R.string.error_network)
        is UiError.Other -> stringResource(R.string.error_generic, detail)
    }
