package ma.hbpremium.pointage.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val BrandBlue = Color(0xFF1565C0)

// Status colours are strong and distinct so they stay readable outdoors (NFR-USA-01).
val StatusPresent = Color(0xFF2E7D32)
val StatusExited = Color(0xFF546E7A)
val StatusNotPunched = Color(0xFFEF6C00)
val StatusAnomaly = Color(0xFFC62828)

@Composable
fun PointageTheme(content: @Composable () -> Unit) {
    val colors =
        if (isSystemInDarkTheme()) {
            darkColorScheme(primary = Color(0xFF90CAF9))
        } else {
            lightColorScheme(primary = BrandBlue, secondary = Color(0xFF00897B))
        }
    MaterialTheme(colorScheme = colors, content = content)
}
