package ma.hbpremium.pointage.ui.history

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import ma.hbpremium.pointage.R
import ma.hbpremium.pointage.ui.common.anomalyLabel
import ma.hbpremium.pointage.ui.common.localDay
import ma.hbpremium.pointage.ui.common.localTime
import ma.hbpremium.pointage.ui.common.punchTypeLabel
import ma.hbpremium.pointage.ui.common.refusalLabel
import ma.hbpremium.pointage.ui.common.sourceLabel
import ma.hbpremium.pointage.ui.text
import ma.hbpremium.pointage.ui.theme.StatusAnomaly
import ma.hbpremium.pointage.ui.theme.StatusExited
import ma.hbpremium.pointage.ui.theme.StatusPresent

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryScreen(viewModel: HistoryViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.history_title)) },
                actions = {
                    IconButton(onClick = viewModel::refresh) {
                        Icon(Icons.Default.Refresh, contentDescription = stringResource(R.string.refresh))
                    }
                },
            )
        },
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding)) {
            if (state.loading) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            if (state.fromCache) {
                Text(stringResource(R.string.home_offline), color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(16.dp))
            }
            state.error?.let { Text(it.text(), color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(16.dp)) }
            val items = state.items
            if (!state.loading && items.isEmpty()) {
                Text(stringResource(R.string.history_empty), modifier = Modifier.padding(16.dp))
            }
            LazyColumn(
                contentPadding =
                    androidx.compose.foundation.layout
                        .PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                items(items, key = { it.key }) { HistoryRow(it) }
            }
        }
    }
}

@Composable
private fun HistoryRow(item: HistoryItem) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "${punchTypeLabel(item.type)} · ${localDay(item.time, null)} ${localTime(item.time, null)}",
                    style = MaterialTheme.typography.titleMedium,
                    color = if (item.type == "IN") StatusPresent else StatusExited,
                )
            }
            item.siteName?.let { Text(it) }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                AssistChip(onClick = {}, label = { Text(sourceLabel(item.source)) })
                AssistChip(onClick = {}, label = { Text(statusLabel(item.status)) })
                if (item.offline) AssistChip(onClick = {}, label = { Text(stringResource(R.string.history_offline)) })
            }
            if (item.anomalies.isNotEmpty()) {
                Text(item.anomalies.map { anomalyLabel(it) }.joinToString(", "), color = StatusAnomaly)
            }
            item.refusal?.let { Text(refusalLabel(it), color = MaterialTheme.colorScheme.error) }
        }
    }
}

@Composable
private fun statusLabel(status: String): String =
    when (status) {
        "ACCEPTED" -> stringResource(R.string.history_accepted)
        "ACCEPTED_WITH_ANOMALY" -> stringResource(R.string.history_with_anomaly)
        "PENDING" -> stringResource(R.string.history_pending)
        "REFUSED" -> stringResource(R.string.history_refused)
        else -> status
    }
