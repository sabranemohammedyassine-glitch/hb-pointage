package ma.hbpremium.pointage.data.punch

import android.content.Context
import android.os.SystemClock
import android.provider.Settings
import dagger.hilt.android.qualifiers.ApplicationContext
import java.time.OffsetDateTime
import javax.inject.Inject

/**
 * Clocks captured with each punch. The server trusts only its own time (CON-5); the
 * monotonic reading and boot count let it date offline punches later (BR-24).
 */
interface DeviceClock {
    fun wallClock(): OffsetDateTime

    /** Milliseconds since boot, unaffected by clock changes (`elapsedRealtime`). */
    fun monotonicMs(): Long

    fun bootCount(): Int?
}

class AndroidDeviceClock
    @Inject
    constructor(
        @ApplicationContext private val context: Context,
    ) : DeviceClock {
        override fun wallClock(): OffsetDateTime = OffsetDateTime.now()

        override fun monotonicMs(): Long = SystemClock.elapsedRealtime()

        override fun bootCount(): Int? =
            runCatching { Settings.Global.getInt(context.contentResolver, Settings.Global.BOOT_COUNT) }.getOrNull()
    }
