package ma.hbpremium.pointage.data.auth

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import dagger.hilt.android.qualifiers.ApplicationContext
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/** Persisted session: tokens and the employee name shown on the home screen. */
interface TokenStore {
    var accessToken: String?
    var refreshToken: String?
    var employeeName: String?

    /** Employee of the session: offline punches are only ever sent for their owner. */
    var employeeId: Long?

    /** Stable per-install identifier sent at login (DE-AND-01). */
    val deviceUid: String

    fun clearSession()
}

/**
 * Tokens encrypted at rest with a key held in the Android Keystore (NFR-SEC-06, DE-SEC-07).
 */
@Singleton
class EncryptedTokenStore
    @Inject
    constructor(
        @ApplicationContext context: Context,
    ) : TokenStore {
        @Suppress("DEPRECATION") // Still the simplest Keystore-backed store for API 26+.
        private val prefs: SharedPreferences =
            EncryptedSharedPreferences.create(
                context,
                "session",
                MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
            )

        override var accessToken: String?
            get() = prefs.getString(KEY_ACCESS, null)
            set(value) = prefs.edit { putString(KEY_ACCESS, value) }

        override var refreshToken: String?
            get() = prefs.getString(KEY_REFRESH, null)
            set(value) = prefs.edit { putString(KEY_REFRESH, value) }

        override var employeeName: String?
            get() = prefs.getString(KEY_NAME, null)
            set(value) = prefs.edit { putString(KEY_NAME, value) }

        override var employeeId: Long?
            get() = prefs.getLong(KEY_EMPLOYEE, -1).takeIf { it >= 0 }
            set(value) = prefs.edit { if (value == null) remove(KEY_EMPLOYEE) else putLong(KEY_EMPLOYEE, value) }

        override val deviceUid: String
            get() =
                prefs.getString(KEY_DEVICE, null) ?: UUID.randomUUID().toString().also {
                    prefs.edit { putString(KEY_DEVICE, it) }
                }

        override fun clearSession() {
            prefs.edit {
                remove(KEY_ACCESS)
                remove(KEY_REFRESH)
                remove(KEY_NAME)
                remove(KEY_EMPLOYEE)
            }
        }

        private companion object {
            const val KEY_ACCESS = "access_token"
            const val KEY_REFRESH = "refresh_token"
            const val KEY_NAME = "employee_name"
            const val KEY_DEVICE = "device_uid"
            const val KEY_EMPLOYEE = "employee_id"
        }
    }
