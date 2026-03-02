package com.hustnav.kiosk.data.model

data class SearchResult(
    val entityType: String,
    val entityId: Long,
    val buildingId: Long?,
    val label: String,
    val secondaryLabel: String?,
    val nodeId: Long?,
    val routable: Boolean,
    val routingReason: String?,
)

data class FloorOverlay(
    val id: Long,
    val level: Int,
    val mapAssetPath: String?,
    val minLon: Double?,
    val minLat: Double?,
    val maxLon: Double?,
    val maxLat: Double?,
)

data class GraphNode(
    val id: Long,
    val graphType: String,
    val x: Double,
    val y: Double,
    val floorId: Long?,
    val buildingId: Long?,
)

data class GraphEdge(
    val fromNodeId: Long,
    val toNodeId: Long,
    val weight: Double,
    val bidirectional: Boolean,
)

data class RoutePath(
    val nodeIds: List<Long>,
    val totalWeight: Double,
)

sealed interface RouteResult {
    data class Found(val path: RoutePath) : RouteResult

    data class NoRoute(
        val startNodeId: Long,
        val endNodeId: Long,
        val reason: String,
    ) : RouteResult
}

data class SyncManifest(
    val version: String,
    val checksum: String,
    val packageUrl: String,
    val packageChecksum: String,
    val packageSize: Long,
)

data class SyncCheckResult(
    val status: SyncStatus,
    val activeVersion: String?,
    val message: String,
)

enum class SyncStatus {
    UPDATED,
    UNCHANGED,
    FAILED,
}

data class DiagnosticsSnapshot(
    val activeVersion: String?,
    val roomCount: Long,
    val facilityCount: Long,
    val nodeCount: Long,
    val edgeCount: Long,
)

