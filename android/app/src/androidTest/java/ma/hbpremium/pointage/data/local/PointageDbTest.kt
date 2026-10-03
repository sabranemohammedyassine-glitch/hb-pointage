package ma.hbpremium.pointage.data.local

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import net.zetetic.database.sqlcipher.SupportOpenHelperFactory
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/** The offline queue on a real SQLCipher database (DE-SEC-07, FR-SYN-01). */
@RunWith(AndroidJUnit4::class)
class PointageDbTest {
    private lateinit var db: PointageDb

    @Before
    fun open() {
        System.loadLibrary("sqlcipher")
        db =
            Room
                .inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), PointageDb::class.java)
                .openHelperFactory(SupportOpenHelperFactory("test-key".toByteArray()))
                .build()
    }

    @After
    fun close() = db.close()

    private fun row(
        uuid: String,
        owner: Long = 1,
    ) = PendingPunchEntity(clientUuid = uuid, ownerId = owner, type = "IN", source = "MANUAL", deviceTime = "t", payload = "{}")

    @Test
    fun queueKeepsInsertionOrderPerOwnerAndIgnoresDuplicates() =
        runTest {
            val dao = db.pendingPunches()
            dao.insert(row("a"))
            dao.insert(row("b"))
            dao.insert(row("x", owner = 2))
            assertEquals(-1L, dao.insert(row("a")))
            assertEquals(listOf("a", "b"), dao.pending(1, 10).map { it.clientUuid })

            dao.markRefused("a", "OUT_OF_ZONE")
            dao.delete("b")
            assertTrue(dao.pending(1, 10).isEmpty())
            assertEquals(
                "OUT_OF_ZONE",
                dao
                    .observe(1)
                    .first()
                    .single()
                    .errorCode,
            )
        }

    @Test
    fun cacheIsPerOwner() =
        runTest {
            val cache = db.cache()
            cache.put(CacheEntry(1, "today", "{\"a\":1}", 10))
            cache.put(CacheEntry(1, "today", "{\"a\":2}", 20))
            assertEquals("{\"a\":2}", cache.get(1, "today")?.json)
            assertEquals(null, cache.get(2, "today"))
        }
}
