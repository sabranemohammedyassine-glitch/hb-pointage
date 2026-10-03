package ma.hbpremium.pointage

import android.app.Application
import androidx.hilt.work.HiltWorkerFactory
import androidx.work.Configuration
import dagger.hilt.android.HiltAndroidApp
import ma.hbpremium.pointage.autoexit.GraceSamplerService
import javax.inject.Inject

@HiltAndroidApp
class PointageApp :
    Application(),
    Configuration.Provider {
    @Inject lateinit var workerFactory: HiltWorkerFactory

    // Workers get their dependencies from Hilt (the default initializer is removed).
    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder().setWorkerFactory(workerFactory).build()

    override fun onCreate() {
        super.onCreate()
        GraceSamplerService.createChannel(this)
    }
}
