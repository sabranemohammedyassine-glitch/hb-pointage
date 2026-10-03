package ma.hbpremium.pointage.data.auth

import android.os.Build
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.api.MobileLoginRequest
import ma.hbpremium.pointage.data.api.PointageApi
import ma.hbpremium.pointage.data.api.RefreshRequest
import ma.hbpremium.pointage.data.api.apiCall
import javax.inject.Inject
import javax.inject.Named
import javax.inject.Singleton

data class Session(
    val employeeName: String,
)

/** Login, token refresh and logout for the employee app (FR-AUT-02, FR-MOB-01). */
interface AuthRepository {
    val session: StateFlow<Session?>

    /** Throws [ApiException] on failure. */
    suspend fun login(
        login: String,
        pin: String,
    )

    suspend fun logout()

    /** Called by the HTTP layer on 401; returns the new access token or null (signed out). */
    suspend fun refreshAccessToken(): String?
}

@Singleton
class DefaultAuthRepository
    @Inject
    constructor(
        // Plain client without the authenticator, so a refresh can never recurse.
        @Named("auth") private val authApi: PointageApi,
        private val store: TokenStore,
    ) : AuthRepository {
        private val sessionState =
            MutableStateFlow(
                store.refreshToken?.let { Session(store.employeeName.orEmpty()) },
            )
        override val session: StateFlow<Session?> = sessionState.asStateFlow()

        override suspend fun login(
            login: String,
            pin: String,
        ) {
            val tokens =
                apiCall {
                    authApi.login(
                        MobileLoginRequest(
                            login = login.trim(),
                            pin = pin,
                            deviceUid = store.deviceUid,
                            deviceModel = "${Build.MANUFACTURER} ${Build.MODEL}",
                        ),
                    )
                }
            store.accessToken = tokens.accessToken
            store.refreshToken = tokens.refreshToken
            store.employeeName = tokens.me.fullName
            store.employeeId = tokens.me.employeeId ?: tokens.me.id
            sessionState.value = Session(tokens.me.fullName)
        }

        override suspend fun logout() {
            store.refreshToken?.let { token ->
                runCatching { apiCall { authApi.logout(RefreshRequest(token)) } }
            }
            signOutLocally()
        }

        override suspend fun refreshAccessToken(): String? {
            val refresh = store.refreshToken ?: return null
            return try {
                val tokens = apiCall { authApi.refresh(RefreshRequest(refresh)) }
                store.accessToken = tokens.accessToken
                store.refreshToken = tokens.refreshToken
                tokens.accessToken
            } catch (e: ApiException) {
                // Keep the session on network errors; end it when the server rejects it.
                if (e.failure is ApiFailure.Http) signOutLocally()
                null
            }
        }

        private fun signOutLocally() {
            store.clearSession()
            sessionState.value = null
        }
    }
