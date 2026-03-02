package com.hustnav.kiosk.ui

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hustnav.kiosk.R
import com.hustnav.kiosk.data.model.DiagnosticsSnapshot
import com.hustnav.kiosk.data.model.FloorOverlay
import com.hustnav.kiosk.data.model.RoutePath
import com.hustnav.kiosk.data.model.RouteResult
import com.hustnav.kiosk.data.model.SearchResult
import com.hustnav.kiosk.data.storage.DatasetDirectories
import com.hustnav.kiosk.data.storage.KioskRepository
import com.hustnav.kiosk.sync.SyncManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class KioskUiState(
    val searchQuery: String = "",
    val searchResults: List<SearchResult> = emptyList(),
    val selected: SearchResult? = null,
    val startNodeInput: String = "",
    val route: RoutePath? = null,
    val noRouteReason: String? = null,
    val floors: List<FloorOverlay> = emptyList(),
    val activeFloorLevel: Int? = null,
    val diagnostics: DiagnosticsSnapshot = DiagnosticsSnapshot(
        activeVersion = null,
        roomCount = 0,
        facilityCount = 0,
        nodeCount = 0,
        edgeCount = 0,
    ),
    val syncStatusMessage: String = "",
    val isBusy: Boolean = false,
)

class KioskViewModel(
    private val appContext: Context,
    private val repository: KioskRepository = KioskRepository(DatasetDirectories(appContext)),
    private val syncManager: SyncManager = SyncManager(appContext),
) : ViewModel() {
    private val _state = MutableStateFlow(KioskUiState())
    val state: StateFlow<KioskUiState> = _state.asStateFlow()

    init {
        startupSync()
    }

    fun onSearchQueryChanged(value: String) {
        _state.value = _state.value.copy(searchQuery = value)
        if (value.isBlank()) {
            _state.value = _state.value.copy(searchResults = emptyList())
            return
        }
        viewModelScope.launch {
            val results = repository.search(value.trim())
            _state.value = _state.value.copy(searchResults = results)
        }
    }

    fun selectResult(item: SearchResult) {
        _state.value = _state.value.copy(
            selected = item,
            route = null,
            noRouteReason = if (item.routable) null else item.routingReason,
        )
        val buildingId = item.buildingId
        if (buildingId == null) {
            _state.value = _state.value.copy(floors = emptyList(), activeFloorLevel = null)
            return
        }
        viewModelScope.launch {
            val floors = repository.listFloors(buildingId)
            _state.value = _state.value.copy(
                floors = floors,
                activeFloorLevel = floors.firstOrNull()?.level,
            )
        }
    }

    fun setStartNodeInput(value: String) {
        _state.value = _state.value.copy(startNodeInput = value)
    }

    fun setActiveFloor(level: Int) {
        _state.value = _state.value.copy(activeFloorLevel = level)
    }

    fun clearRoute() {
        _state.value = _state.value.copy(route = null, noRouteReason = null)
    }

    fun routeToSelected() {
        val destination = _state.value.selected
        if (destination == null) {
            _state.value = _state.value.copy(
                noRouteReason = appContext.getString(R.string.message_select_destination),
            )
            return
        }
        val destinationNode = destination.nodeId
        if (destinationNode == null) {
            _state.value = _state.value.copy(
                noRouteReason = destination.routingReason
                    ?: appContext.getString(R.string.message_routable_no),
            )
            return
        }
        val startNode = _state.value.startNodeInput.toLongOrNull()
        if (startNode == null) {
            _state.value = _state.value.copy(
                noRouteReason = appContext.getString(R.string.error_invalid_start_node),
            )
            return
        }

        viewModelScope.launch {
            _state.value = _state.value.copy(isBusy = true)
            when (val result = repository.route(startNode, destinationNode)) {
                is RouteResult.Found -> {
                    _state.value = _state.value.copy(
                        route = result.path,
                        noRouteReason = null,
                        isBusy = false,
                    )
                }

                is RouteResult.NoRoute -> {
                    _state.value = _state.value.copy(
                        route = null,
                        noRouteReason = result.reason,
                        isBusy = false,
                    )
                }
            }
        }
    }

    fun syncNow() {
        viewModelScope.launch {
            _state.value = _state.value.copy(isBusy = true)
            val result = syncManager.runSync()
            refreshDiagnostics()
            _state.value = _state.value.copy(
                isBusy = false,
                syncStatusMessage = result.message,
            )
        }
    }

    private fun startupSync() {
        viewModelScope.launch {
            _state.value = _state.value.copy(isBusy = true)
            val result = syncManager.runSync()
            refreshDiagnostics()
            _state.value = _state.value.copy(
                isBusy = false,
                syncStatusMessage = result.message,
            )
        }
    }

    private suspend fun refreshDiagnostics() {
        val diagnostics = repository.diagnostics()
        val startNode = _state.value.startNodeInput.ifBlank {
            if (diagnostics.nodeCount > 0) "1" else ""
        }
        _state.value = _state.value.copy(
            diagnostics = diagnostics,
            startNodeInput = startNode,
        )
    }
}

class KioskViewModelFactory(private val appContext: Context) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        if (modelClass.isAssignableFrom(KioskViewModel::class.java)) {
            @Suppress("UNCHECKED_CAST")
            return KioskViewModel(appContext) as T
        }
        throw IllegalArgumentException("Unknown ViewModel class: ${modelClass.name}")
    }
}

