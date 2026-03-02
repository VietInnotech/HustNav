package com.hustnav.kiosk.data.storage

import com.hustnav.kiosk.data.model.DiagnosticsSnapshot
import com.hustnav.kiosk.data.model.FloorOverlay
import com.hustnav.kiosk.data.model.RouteResult
import com.hustnav.kiosk.data.model.SearchResult
import com.hustnav.kiosk.domain.routing.AStarRouter
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class KioskRepository(private val directories: DatasetDirectories) {
    suspend fun search(query: String, limit: Int = 20): List<SearchResult> = withContext(Dispatchers.IO) {
        val store = currentStore() ?: return@withContext emptyList()
        store.search(query, limit)
    }

    suspend fun listFloors(buildingId: Long): List<FloorOverlay> = withContext(Dispatchers.IO) {
        val store = currentStore() ?: return@withContext emptyList()
        store.listFloors(buildingId)
    }

    suspend fun route(startNodeId: Long, endNodeId: Long): RouteResult = withContext(Dispatchers.IO) {
        val store = currentStore()
            ?: return@withContext RouteResult.NoRoute(
                startNodeId = startNodeId,
                endNodeId = endNodeId,
                reason = "No active dataset",
            )
        val nodes = store.allNodes()
        val edges = store.allEdges()
        val router = AStarRouter(nodes, edges)
        router.route(startNodeId, endNodeId)
    }

    suspend fun diagnostics(): DiagnosticsSnapshot = withContext(Dispatchers.IO) {
        val active = directories.activeVersion()
        val store = currentStore()
        if (store == null) {
            return@withContext DiagnosticsSnapshot(
                activeVersion = active,
                roomCount = 0,
                facilityCount = 0,
                nodeCount = 0,
                edgeCount = 0,
            )
        }
        store.diagnostics(active)
    }

    private fun currentStore(): KioskSqliteStore? {
        val dir = directories.activeDatasetDirectory() ?: return null
        return KioskSqliteStore(dir)
    }
}

