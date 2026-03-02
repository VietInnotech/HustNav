package com.hustnav.kiosk.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.hustnav.kiosk.R
import com.hustnav.kiosk.data.model.SearchResult

@Composable
fun KioskScreen(viewModel: KioskViewModel) {
    val state by viewModel.state.collectAsState()
    val context = LocalContext.current
    val tabs = listOf(
        context.getString(R.string.screen_search),
        context.getString(R.string.screen_route),
        context.getString(R.string.screen_diagnostics),
    )
    var selectedTab by remember { mutableIntStateOf(0) }

    Column(modifier = Modifier.fillMaxSize()) {
        TabRow(selectedTabIndex = selectedTab) {
            tabs.forEachIndexed { index, label ->
                Tab(
                    selected = selectedTab == index,
                    onClick = { selectedTab = index },
                    text = { Text(label) },
                )
            }
        }

        when (selectedTab) {
            0 -> SearchTab(state = state, viewModel = viewModel)
            1 -> RouteTab(state = state, viewModel = viewModel)
            else -> DiagnosticsTab(state = state)
        }
    }
}

@Composable
private fun SearchTab(state: KioskUiState, viewModel: KioskViewModel) {
    val context = LocalContext.current
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            OutlinedTextField(
                value = state.startNodeInput,
                onValueChange = viewModel::setStartNodeInput,
                modifier = Modifier.weight(1f),
                singleLine = true,
                label = { Text(context.getString(R.string.label_start_node)) },
            )
            Button(onClick = { viewModel.syncNow() }) {
                Text(context.getString(R.string.action_sync_now))
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
            value = state.searchQuery,
            onValueChange = viewModel::onSearchQueryChanged,
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            label = { Text(context.getString(R.string.hint_search)) },
        )
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = state.syncStatusMessage,
            style = MaterialTheme.typography.bodySmall,
        )
        Spacer(modifier = Modifier.height(8.dp))

        if (state.isBusy) {
            CircularProgressIndicator(modifier = Modifier.size(24.dp))
            Spacer(modifier = Modifier.height(8.dp))
        }

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            items(state.searchResults, key = { "${it.entityType}-${it.entityId}" }) { item ->
                SearchResultRow(item = item, onSelect = viewModel::selectResult)
            }
        }
    }
}

@Composable
private fun SearchResultRow(item: SearchResult, onSelect: (SearchResult) -> Unit) {
    OutlinedButton(
        onClick = { onSelect(item) },
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.fillMaxWidth(),
            horizontalAlignment = Alignment.Start,
        ) {
            Text(text = item.label, fontWeight = FontWeight.SemiBold)
            if (!item.secondaryLabel.isNullOrBlank()) {
                Text(text = item.secondaryLabel, style = MaterialTheme.typography.bodySmall)
            }
            if (!item.routable && !item.routingReason.isNullOrBlank()) {
                Text(
                    text = item.routingReason,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
            }
        }
    }
}

@Composable
private fun RouteTab(state: KioskUiState, viewModel: KioskViewModel) {
    val context = LocalContext.current
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
    ) {
        Text(
            text = "${context.getString(R.string.label_destination)}: ${state.selected?.label ?: "-"}",
            style = MaterialTheme.typography.titleMedium,
        )
        Spacer(modifier = Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { viewModel.routeToSelected() }) {
                Text(context.getString(R.string.action_route))
            }
            OutlinedButton(onClick = { viewModel.clearRoute() }) {
                Text(context.getString(R.string.action_clear))
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        if (state.floors.isNotEmpty()) {
            Text(text = context.getString(R.string.action_floor), fontWeight = FontWeight.SemiBold)
            Spacer(modifier = Modifier.height(6.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                state.floors.forEach { floor ->
                    AssistChip(
                        onClick = { viewModel.setActiveFloor(floor.level) },
                        label = { Text("${context.getString(R.string.action_floor)} ${floor.level}") },
                    )
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        state.route?.let { route ->
            Text(
                text = "${context.getString(R.string.label_distance)}: ${"%.1f".format(route.totalWeight)}",
                style = MaterialTheme.typography.bodyLarge,
            )
            Spacer(modifier = Modifier.height(8.dp))
            LazyColumn(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                items(route.nodeIds) { nodeId ->
                    Text("• Node $nodeId")
                }
            }
        }

        if (!state.noRouteReason.isNullOrBlank()) {
            Spacer(modifier = Modifier.height(10.dp))
            Text(
                text = state.noRouteReason,
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodyMedium,
            )
        }
    }
}

@Composable
private fun DiagnosticsTab(state: KioskUiState) {
    val context = LocalContext.current
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(
            text = "${context.getString(R.string.label_dataset_version)}: ${state.diagnostics.activeVersion ?: "-"}",
            style = MaterialTheme.typography.bodyLarge,
        )
        Text(
            text = "${context.getString(R.string.label_sync_status)}: ${state.syncStatusMessage}",
            style = MaterialTheme.typography.bodyLarge,
        )
        HorizontalDivider()
        Text("Rooms: ${state.diagnostics.roomCount}")
        Text("Facilities: ${state.diagnostics.facilityCount}")
        Text("Nodes: ${state.diagnostics.nodeCount}")
        Text("Edges: ${state.diagnostics.edgeCount}")
    }
}
