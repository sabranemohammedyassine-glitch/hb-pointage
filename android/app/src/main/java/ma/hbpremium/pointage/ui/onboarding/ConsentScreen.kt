package ma.hbpremium.pointage.ui.onboarding

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import ma.hbpremium.pointage.R

/** Privacy notice and consent on first launch (NFR-LEG-03, DE-SEC-08). */
@Composable
fun ConsentScreen(onAccept: () -> Unit) {
    Scaffold { padding ->
        Column(
            modifier =
                Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(24.dp)
                    .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(stringResource(R.string.consent_title), style = MaterialTheme.typography.headlineSmall)
            Text(stringResource(R.string.consent_intro))
            Text(stringResource(R.string.consent_what), style = MaterialTheme.typography.titleMedium)
            Text(stringResource(R.string.consent_what_text))
            Text(stringResource(R.string.consent_when), style = MaterialTheme.typography.titleMedium)
            Text(stringResource(R.string.consent_when_text))
            Text(stringResource(R.string.consent_rights), style = MaterialTheme.typography.titleMedium)
            Text(stringResource(R.string.consent_rights_text))
            Button(onClick = onAccept, modifier = Modifier.fillMaxWidth().height(56.dp)) {
                Text(stringResource(R.string.consent_accept))
            }
        }
    }
}
