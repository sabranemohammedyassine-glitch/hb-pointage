package ma.hbpremium.pointage.ui

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Home
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import ma.hbpremium.pointage.R
import ma.hbpremium.pointage.ui.history.HistoryScreen
import ma.hbpremium.pointage.ui.home.HomeScreen
import ma.hbpremium.pointage.ui.schedule.ScheduleScreen

private enum class Tab(
    val route: String,
    val label: Int,
    val icon: ImageVector,
) {
    HOME("home", R.string.tab_home, Icons.Default.Home),
    HISTORY("history", R.string.tab_history, Icons.Default.History),
    SCHEDULE("schedule", R.string.tab_schedule, Icons.Default.CalendarMonth),
}

/** Home, History and Schedule tabs (SDD §4.5). */
@Composable
fun MainScreen() {
    val nav = rememberNavController()
    val backStack by nav.currentBackStackEntryAsState()
    val current = backStack?.destination?.route
    Scaffold(
        bottomBar = {
            NavigationBar {
                Tab.entries.forEach { tab ->
                    NavigationBarItem(
                        selected = current == tab.route,
                        onClick = {
                            nav.navigate(tab.route) {
                                popUpTo(nav.graph.findStartDestination().id) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = { Icon(tab.icon, contentDescription = null) },
                        label = { Text(stringResource(tab.label)) },
                    )
                }
            }
        },
    ) { padding ->
        NavHost(nav, startDestination = Tab.HOME.route, modifier = Modifier.padding(padding)) {
            composable(Tab.HOME.route) { HomeScreen() }
            composable(Tab.HISTORY.route) { HistoryScreen() }
            composable(Tab.SCHEDULE.route) { ScheduleScreen() }
        }
    }
}
