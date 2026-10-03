package ma.hbpremium.pointage.data.prefs

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import javax.inject.Inject
import javax.inject.Singleton

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "app")

/** Site watched by the auto-exit monitor while the employee is PRESENT (DE-AND-06). */
@Serializable
data class AutoExitState(
    val ownerId: Long,
    val siteId: Long,
    val lat: Double,
    val lng: Double,
    val radiusM: Int,
    val graceMin: Int,
    val confirmations: Int,
    val maxAccuracyM: Int,
)

/** Small per-install settings (DataStore): consent, onboarding and auto-exit state. */
@Singleton
class AppPrefs
    @Inject
    constructor(
        @ApplicationContext private val context: Context,
    ) {
        private val json = Json { ignoreUnknownKeys = true }
        private val store get() = context.dataStore

        private fun consentKey(owner: Long) = longPreferencesKey("consent_at_$owner")

        private fun consentSentKey(owner: Long) = booleanPreferencesKey("consent_sent_$owner")

        private val permissionsDoneKey = booleanPreferencesKey("permissions_done")
        private val autoExitKey = stringPreferencesKey("auto_exit")

        fun consentAt(owner: Long): Flow<Long?> = store.data.map { it[consentKey(owner)] }

        suspend fun acceptConsent(
            owner: Long,
            atMs: Long,
        ) = store.edit { it[consentKey(owner)] = atMs }

        suspend fun consentSent(owner: Long): Boolean = store.data.first()[consentSentKey(owner)] ?: false

        suspend fun markConsentSent(owner: Long) = store.edit { it[consentSentKey(owner)] = true }

        val permissionsDone: Flow<Boolean> = store.data.map { it[permissionsDoneKey] ?: false }

        suspend fun setPermissionsDone() = store.edit { it[permissionsDoneKey] = true }

        val autoExit: Flow<AutoExitState?> =
            store.data.map { prefs ->
                prefs[autoExitKey]?.let { runCatching { json.decodeFromString(AutoExitState.serializer(), it) }.getOrNull() }
            }

        suspend fun setAutoExit(state: AutoExitState?) =
            store.edit {
                if (state == null) {
                    it.remove(autoExitKey)
                } else {
                    it[autoExitKey] = json.encodeToString(AutoExitState.serializer(), state)
                }
            }
    }
