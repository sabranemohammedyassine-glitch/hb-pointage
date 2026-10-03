package ma.hbpremium.pointage

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dagger.hilt.android.AndroidEntryPoint
import ma.hbpremium.pointage.data.auth.AuthRepository
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.ui.MainScreen
import ma.hbpremium.pointage.ui.login.LoginScreen
import ma.hbpremium.pointage.ui.onboarding.ConsentScreen
import ma.hbpremium.pointage.ui.onboarding.Gate
import ma.hbpremium.pointage.ui.onboarding.PermissionsScreen
import ma.hbpremium.pointage.ui.onboarding.RootViewModel
import ma.hbpremium.pointage.ui.theme.PointageTheme
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    @Inject lateinit var auth: AuthRepository

    @Inject lateinit var store: TokenStore

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            PointageTheme {
                // Signed-in state drives the screen: a rejected refresh returns to login.
                val session by auth.session.collectAsStateWithLifecycle()
                if (session == null) LoginScreen() else SignedIn(owner = store.employeeId ?: -1)
            }
        }
    }
}

/** Consent → permissions → tabs; keyed by employee so another login starts afresh. */
@Composable
private fun SignedIn(owner: Long) {
    val root: RootViewModel = hiltViewModel(key = "root-$owner")
    val gate by root.gate.collectAsStateWithLifecycle()
    when (gate) {
        Gate.CONSENT -> ConsentScreen(onAccept = root::acceptConsent)
        Gate.PERMISSIONS -> PermissionsScreen(onDone = root::permissionsDone)
        Gate.MAIN -> MainScreen()
        null -> Surface(modifier = Modifier.fillMaxSize()) {}
    }
}
