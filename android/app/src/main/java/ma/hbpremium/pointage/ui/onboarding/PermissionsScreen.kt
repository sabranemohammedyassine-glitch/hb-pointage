package ma.hbpremium.pointage.ui.onboarding

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import ma.hbpremium.pointage.R
import ma.hbpremium.pointage.domain.PermissionState
import ma.hbpremium.pointage.domain.PermissionStep
import ma.hbpremium.pointage.domain.nextPermissionStep

private fun Context.granted(permission: String) = ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED

/**
 * Permission flow (DE-AND-09, FR-MOB-07): rationale, then precise location, background
 * location (auto-exit), notifications. Each step can be postponed.
 */
@Composable
fun PermissionsScreen(
    autoExitEnabled: Boolean = true,
    onDone: () -> Unit,
) {
    val context = LocalContext.current
    var skipped by remember { mutableStateOf(emptySet<PermissionStep>()) }
    var answers by remember { mutableIntStateOf(0) } // re-reads the grants after each answer

    val step =
        remember(skipped, answers) {
            nextPermissionStep(
                PermissionState(
                    fineGranted = context.granted(Manifest.permission.ACCESS_FINE_LOCATION),
                    backgroundGranted =
                        Build.VERSION.SDK_INT < 29 || context.granted(Manifest.permission.ACCESS_BACKGROUND_LOCATION),
                    notificationsGranted =
                        Build.VERSION.SDK_INT < 33 || context.granted(Manifest.permission.POST_NOTIFICATIONS),
                    sdkInt = Build.VERSION.SDK_INT,
                    autoExitEnabled = autoExitEnabled,
                    skipped = skipped,
                ),
            )
        }
    val launcher =
        rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
            if (result.values.none { it }) skipped = skipped + step
            answers++
        }
    LaunchedEffect(step) { if (step == PermissionStep.DONE) onDone() }
    if (step == PermissionStep.DONE) return

    val (title, text, permissions) =
        when (step) {
            PermissionStep.FINE_LOCATION ->
                Triple(
                    R.string.permission_title,
                    R.string.permission_rationale,
                    arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION),
                )
            PermissionStep.BACKGROUND_LOCATION ->
                Triple(
                    R.string.permission_background_title,
                    R.string.permission_background_rationale,
                    arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION),
                )
            else ->
                Triple(
                    R.string.permission_notifications_title,
                    R.string.permission_notifications_rationale,
                    if (Build.VERSION.SDK_INT >= 33) arrayOf(Manifest.permission.POST_NOTIFICATIONS) else emptyArray(),
                )
        }
    Scaffold { padding ->
        Column(
            modifier = Modifier.fillMaxSize().padding(padding).padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(stringResource(title), style = MaterialTheme.typography.headlineSmall)
            Text(stringResource(text))
            Button(onClick = { launcher.launch(permissions) }, modifier = Modifier.fillMaxWidth().height(56.dp)) {
                Text(stringResource(R.string.permission_grant))
            }
            TextButton(onClick = { skipped = skipped + step }, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.permission_later))
            }
        }
    }
}
