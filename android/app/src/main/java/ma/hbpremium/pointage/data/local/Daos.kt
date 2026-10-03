package ma.hbpremium.pointage.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface PendingPunchDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insert(row: PendingPunchEntity): Long

    @Query("SELECT * FROM pending_punch WHERE ownerId = :owner AND state = 'PENDING' ORDER BY seq LIMIT :limit")
    suspend fun pending(
        owner: Long,
        limit: Int,
    ): List<PendingPunchEntity>

    @Query("SELECT * FROM pending_punch WHERE ownerId = :owner ORDER BY seq DESC")
    fun observe(owner: Long): Flow<List<PendingPunchEntity>>

    @Query("DELETE FROM pending_punch WHERE clientUuid = :clientUuid")
    suspend fun delete(clientUuid: String)

    @Query("UPDATE pending_punch SET state = 'REFUSED', errorCode = :code WHERE clientUuid = :clientUuid")
    suspend fun markRefused(
        clientUuid: String,
        code: String,
    )

    @Query("UPDATE pending_punch SET attempts = attempts + 1 WHERE clientUuid IN (:clientUuids)")
    suspend fun countAttempt(clientUuids: List<String>)

    @Query("DELETE FROM pending_punch WHERE ownerId = :owner AND state = 'REFUSED'")
    suspend fun clearRefused(owner: Long)
}

@Dao
interface CacheDao {
    @Upsert
    suspend fun put(entry: CacheEntry)

    @Query("SELECT * FROM cache_entry WHERE ownerId = :owner AND `key` = :key")
    suspend fun get(
        owner: Long,
        key: String,
    ): CacheEntry?
}
