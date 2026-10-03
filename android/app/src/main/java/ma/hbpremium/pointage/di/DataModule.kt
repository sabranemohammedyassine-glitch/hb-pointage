package ma.hbpremium.pointage.di

import android.content.Context
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.autoexit.AutoExitController
import ma.hbpremium.pointage.autoexit.AutoExitMonitor
import ma.hbpremium.pointage.data.api.PointageApi
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.context.ContextRepository
import ma.hbpremium.pointage.data.context.DefaultContextRepository
import ma.hbpremium.pointage.data.context.NowMs
import ma.hbpremium.pointage.data.local.CacheDao
import ma.hbpremium.pointage.data.local.PendingPunchDao
import ma.hbpremium.pointage.data.local.PointageDb
import ma.hbpremium.pointage.data.punch.DeviceClock
import ma.hbpremium.pointage.sync.SyncProcessor
import ma.hbpremium.pointage.sync.SyncScheduler
import ma.hbpremium.pointage.sync.WorkManagerSyncScheduler
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DataModule {
    @Provides
    @Singleton
    fun database(
        @ApplicationContext context: Context,
    ): PointageDb = PointageDb.open(context)

    @Provides
    fun pendingPunchDao(db: PointageDb): PendingPunchDao = db.pendingPunches()

    @Provides
    fun cacheDao(db: PointageDb): CacheDao = db.cache()

    @Provides
    fun nowMs(): NowMs = NowMs { System.currentTimeMillis() }

    @Provides
    fun syncProcessor(
        dao: PendingPunchDao,
        store: TokenStore,
        clock: DeviceClock,
        json: Json,
        api: PointageApi,
    ): SyncProcessor = SyncProcessor(dao, store, clock, json) { api.sync(it) }
}

@Module
@InstallIn(SingletonComponent::class)
abstract class DataBindings {
    @Binds
    abstract fun contextRepository(impl: DefaultContextRepository): ContextRepository

    @Binds
    abstract fun syncScheduler(impl: WorkManagerSyncScheduler): SyncScheduler

    @Binds
    abstract fun autoExit(impl: AutoExitMonitor): AutoExitController
}
