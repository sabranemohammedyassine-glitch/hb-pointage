package ma.hbpremium.pointage.data.auth

import kotlinx.coroutines.runBlocking
import okhttp3.Authenticator
import okhttp3.Interceptor
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import javax.inject.Inject
import javax.inject.Provider
import javax.inject.Singleton

/** Adds the access token to every API call. */
class BearerInterceptor
    @Inject
    constructor(
        private val store: TokenStore,
    ) : Interceptor {
        override fun intercept(chain: Interceptor.Chain): Response {
            val token = store.accessToken
            val request =
                if (token == null) {
                    chain.request()
                } else {
                    chain
                        .request()
                        .newBuilder()
                        .header("Authorization", "Bearer $token")
                        .build()
                }
            return chain.proceed(request)
        }
    }

/**
 * On 401, refreshes the access token once (rotating the refresh token) and retries.
 * Concurrent 401s share one refresh.
 */
@Singleton
class TokenAuthenticator
    @Inject
    constructor(
        private val store: TokenStore,
        // Provider breaks the DI cycle: repository → auth client → … → authenticator.
        private val auth: Provider<AuthRepository>,
    ) : Authenticator {
        private val lock = Any()

        override fun authenticate(
            route: Route?,
            response: Response,
        ): Request? {
            if (response.priorResponse != null) return null // already retried once
            val sent = response.request.header("Authorization")?.removePrefix("Bearer ")
            val token =
                synchronized(lock) {
                    val current = store.accessToken
                    if (current != null && current != sent) {
                        current // another request refreshed meanwhile
                    } else {
                        runBlocking { auth.get().refreshAccessToken() }
                    }
                } ?: return null
            return response.request
                .newBuilder()
                .header("Authorization", "Bearer $token")
                .build()
        }
    }
