package ma.hbpremium.pointage.data.context

import kotlinx.serialization.KSerializer
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ContextCache
import ma.hbpremium.pointage.data.api.HistoryPunch
import ma.hbpremium.pointage.data.api.PlannedDay
import ma.hbpremium.pointage.data.api.PointageApi
import ma.hbpremium.pointage.data.api.TodayResponse
import ma.hbpremium.pointage.data.api.apiCall
import ma.hbpremium.pointage.data.api.isRetryable
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.local.CacheDao
import ma.hbpremium.pointage.data.local.CacheEntry
import java.time.LocalDate
import javax.inject.Inject
import javax.inject.Singleton

/** A server answer, or the last one kept on the phone when the network is down. */
data class Loaded<T>(
    val value: T,
    val fetchedAtMs: Long,
    val fromCache: Boolean,
)

interface ContextRepository {
    suspend fun today(): Loaded<TodayResponse>

    suspend fun schedule(
        from: LocalDate,
        to: LocalDate,
    ): Loaded<List<PlannedDay>>

    suspend fun history(): Loaded<List<HistoryPunch>>

    /** Refreshes the 7-day offline context (FR-SYN-06); null when offline. */
    suspend fun refreshContext(): ContextCache?

    suspend fun cachedContext(): ContextCache?

    /** Records the privacy-notice consent on the server (NFR-LEG-03). */
    suspend fun sendConsent()
}

/**
 * Screens read through here: a fresh answer is cached per employee; without network the
 * cached one is returned instead (FR-SYN-06). Other errors are thrown as ApiException.
 */
@Singleton
class DefaultContextRepository
    @Inject
    constructor(
        private val api: PointageApi,
        private val cache: CacheDao,
        private val store: TokenStore,
        private val json: Json,
        private val now: NowMs,
    ) : ContextRepository {
        private suspend fun <T> load(
            key: String,
            serializer: KSerializer<T>,
            fetch: suspend () -> T,
        ): Loaded<T> {
            val owner = store.employeeId ?: -1
            return try {
                val value = apiCall { fetch() }
                val at = now()
                cache.put(CacheEntry(owner, key, json.encodeToString(serializer, value), at))
                Loaded(value, at, fromCache = false)
            } catch (e: ApiException) {
                if (!e.failure.isRetryable) throw e
                val entry = cache.get(owner, key) ?: throw e
                Loaded(json.decodeFromString(serializer, entry.json), entry.fetchedAtMs, fromCache = true)
            }
        }

        override suspend fun today() = load(KEY_TODAY, TodayResponse.serializer()) { api.today() }

        override suspend fun schedule(
            from: LocalDate,
            to: LocalDate,
        ): Loaded<List<PlannedDay>> =
            try {
                load("schedule:$from", ListSerializer(PlannedDay.serializer())) {
                    api.schedule(from.toString(), to.toString())
                }
            } catch (e: ApiException) {
                // Never loaded for this week: fall back to the 7-day context cache.
                val context = cachedContext() ?: throw e
                val days = context.days.map { it.schedule }.filter { LocalDate.parse(it.date) in from..to }
                if (days.isEmpty()) throw e
                Loaded(days, 0, fromCache = true)
            }

        override suspend fun history() = load(KEY_HISTORY, ListSerializer(HistoryPunch.serializer())) { api.history(7) }

        override suspend fun refreshContext(): ContextCache? =
            runCatching { load(KEY_CONTEXT, ContextCache.serializer()) { api.contextCache(7) } }
                .getOrNull()
                ?.takeUnless { it.fromCache }
                ?.value

        override suspend fun cachedContext(): ContextCache? {
            val entry = cache.get(store.employeeId ?: -1, KEY_CONTEXT) ?: return null
            return json.decodeFromString(ContextCache.serializer(), entry.json)
        }

        override suspend fun sendConsent() {
            apiCall { api.consent() }
        }

        private companion object {
            const val KEY_TODAY = "today"
            const val KEY_HISTORY = "history"
            const val KEY_CONTEXT = "context"
        }
    }

/** Wall clock in ms, injectable for tests. */
fun interface NowMs {
    operator fun invoke(): Long
}
