package ma.hbpremium.pointage.data.local

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

/**
 * A punch waiting to be sent (FR-SYN-01). `payload` is the full SDD §6.3 request as JSON,
 * so every FR-PNT-01 field is kept as captured. Rows are sent in `seq` order, which is
 * the order they were taken (FR-SYN-02).
 */
@Entity(tableName = "pending_punch", indices = [Index("ownerId"), Index(value = ["clientUuid"], unique = true)])
data class PendingPunchEntity(
    @PrimaryKey(autoGenerate = true) val seq: Long = 0,
    val clientUuid: String,
    val ownerId: Long,
    val type: String,
    val source: String,
    /** Device wall time of the punch (ISO-8601), shown in the history. */
    val deviceTime: String,
    val payload: String,
    /** PENDING until the server answers; REFUSED keeps the reason for the employee. */
    val state: String = STATE_PENDING,
    val errorCode: String? = null,
    val attempts: Int = 0,
) {
    companion object {
        const val STATE_PENDING = "PENDING"
        const val STATE_REFUSED = "REFUSED"
    }
}

/** Last server answers kept for offline use: today, context cache, history (FR-SYN-06). */
@Entity(tableName = "cache_entry", primaryKeys = ["ownerId", "key"])
data class CacheEntry(
    val ownerId: Long,
    val key: String,
    val json: String,
    val fetchedAtMs: Long,
)
