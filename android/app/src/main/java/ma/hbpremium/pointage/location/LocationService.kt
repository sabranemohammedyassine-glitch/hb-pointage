package ma.hbpremium.pointage.location

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.os.Build
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject
import javax.inject.Singleton

/** A single GPS reading (FR-PNT-01). */
data class Fix(
    val lat: Double,
    val lng: Double,
    val accuracyM: Float?,
    val isMock: Boolean,
)

interface LocationService {
    /** One high-accuracy fix, or null if unavailable within the timeout (DE-AND-03). */
    suspend fun currentFix(timeoutMs: Long = FIX_TIMEOUT_MS): Fix?

    companion object {
        const val FIX_TIMEOUT_MS = 20_000L
    }
}

@Singleton
class FusedLocationService
    @Inject
    constructor(
        @ApplicationContext private val context: Context,
    ) : LocationService {
        private val client = LocationServices.getFusedLocationProviderClient(context)

        @SuppressLint("MissingPermission") // The UI requests the permission before punching.
        override suspend fun currentFix(timeoutMs: Long): Fix? {
            val cancel = CancellationTokenSource()
            val request =
                CurrentLocationRequest
                    .Builder()
                    .setPriority(Priority.PRIORITY_HIGH_ACCURACY)
                    .setMaxUpdateAgeMillis(0) // a fresh fix, never a cached one
                    .setDurationMillis(timeoutMs)
                    .build()
            val location =
                withTimeoutOrNull(timeoutMs) {
                    runCatching { client.getCurrentLocation(request, cancel.token).await() }.getOrNull()
                }
            if (location == null) cancel.cancel()
            return location?.toFix()
        }
    }

private fun Location.toFix() =
    Fix(
        lat = latitude,
        lng = longitude,
        accuracyM = if (hasAccuracy()) accuracy else null,
        isMock = isMockLocation(),
    )

@Suppress("DEPRECATION")
private fun Location.isMockLocation(): Boolean = if (Build.VERSION.SDK_INT >= 31) isMock else isFromMockProvider
