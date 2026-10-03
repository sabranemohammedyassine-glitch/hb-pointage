package ma.hbpremium.pointage.data.local

import android.content.Context
import android.util.Base64
import androidx.core.content.edit
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import net.zetetic.database.sqlcipher.SupportOpenHelperFactory
import java.security.SecureRandom

@Database(entities = [PendingPunchEntity::class, CacheEntry::class], version = 1, exportSchema = false)
abstract class PointageDb : RoomDatabase() {
    abstract fun pendingPunches(): PendingPunchDao

    abstract fun cache(): CacheDao

    companion object {
        private const val NAME = "pointage.db"

        /** SQLCipher database; its passphrase is wrapped by a Keystore key (DE-SEC-07). */
        fun open(context: Context): PointageDb {
            System.loadLibrary("sqlcipher")
            val factory = SupportOpenHelperFactory(passphrase(context))
            return Room
                .databaseBuilder(context, PointageDb::class.java, NAME)
                .openHelperFactory(factory)
                .build()
        }

        /** A random 32-byte passphrase, created once and kept in Keystore-encrypted prefs. */
        private fun passphrase(context: Context): ByteArray {
            @Suppress("DEPRECATION")
            val prefs =
                EncryptedSharedPreferences.create(
                    context,
                    "db_key",
                    MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
                    EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                    EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
                )
            prefs.getString("passphrase", null)?.let { return Base64.decode(it, Base64.NO_WRAP) }
            val key = ByteArray(32).also { SecureRandom().nextBytes(it) }
            prefs.edit(commit = true) { putString("passphrase", Base64.encodeToString(key, Base64.NO_WRAP)) }
            return key
        }
    }
}
