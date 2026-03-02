package com.hustnav.kiosk.data.storage

import android.database.DatabaseUtils
import android.database.sqlite.SQLiteDatabase
import com.hustnav.kiosk.data.model.DiagnosticsSnapshot
import com.hustnav.kiosk.data.model.FloorOverlay
import com.hustnav.kiosk.data.model.GraphEdge
import com.hustnav.kiosk.data.model.GraphNode
import com.hustnav.kiosk.data.model.SearchResult
import java.io.File

class KioskSqliteStore(private val datasetDir: File) {
    private val dbFile = File(datasetDir, "kiosk.sqlite")

    private fun <T> withDb(block: (SQLiteDatabase) -> T): T {
        if (!dbFile.isFile()) {
            throw IllegalStateException("Missing kiosk.sqlite at ${dbFile.path}")
        }
        val db = SQLiteDatabase.openDatabase(
            dbFile.path,
            null,
            SQLiteDatabase.OPEN_READONLY,
        )
        return db.use(block)
    }

    fun search(query: String, limit: Int = 20): List<SearchResult> = withDb { db ->
        val q = query.trim()
        if (q.isBlank()) return@withDb emptyList()

        val rows = mutableListOf<SearchResult>()
        val sql = """
            SELECT entity_type, entity_id, primary_label, secondary_label
            FROM search_index
            WHERE search_index MATCH ?
            LIMIT ?
        """.trimIndent()
        val cursor = db.rawQuery(sql, arrayOf("$q*", limit.toString()))
        cursor.use {
            while (it.moveToNext()) {
                val entityType = it.getString(0)
                val entityId = it.getLong(1)
                val primary = it.getString(2)
                val secondary = it.getString(3)

                val details = lookupSearchDestination(db, entityType, entityId)
                rows += SearchResult(
                    entityType = entityType,
                    entityId = entityId,
                    buildingId = details.buildingId,
                    label = primary,
                    secondaryLabel = secondary,
                    nodeId = details.nodeId,
                    routable = details.nodeId != null,
                    routingReason = details.routingReason,
                )
            }
        }

        rows.take(limit)
    }

    fun listFloors(buildingId: Long): List<FloorOverlay> = withDb { db ->
        val cursor = db.rawQuery(
            """
            SELECT id, level, map_asset_path, overlay_min_lon, overlay_min_lat, overlay_max_lon, overlay_max_lat
            FROM floors
            WHERE building_id = ?
            ORDER BY level
            """.trimIndent(),
            arrayOf(buildingId.toString()),
        )
        cursor.use {
            buildList {
                while (it.moveToNext()) {
                    add(
                        FloorOverlay(
                            id = it.getLong(0),
                            level = it.getInt(1),
                            mapAssetPath = it.getStringOrNull(2),
                            minLon = it.getDoubleOrNull(3),
                            minLat = it.getDoubleOrNull(4),
                            maxLon = it.getDoubleOrNull(5),
                            maxLat = it.getDoubleOrNull(6),
                        ),
                    )
                }
            }
        }
    }

    fun allNodes(): List<GraphNode> = withDb { db ->
        val cursor = db.rawQuery(
            "SELECT id, graph_type, x, y, floor_id, building_id FROM nodes",
            null,
        )
        cursor.use {
            buildList {
                while (it.moveToNext()) {
                    add(
                        GraphNode(
                            id = it.getLong(0),
                            graphType = it.getString(1),
                            x = it.getDouble(2),
                            y = it.getDouble(3),
                            floorId = it.getLongOrNull(4),
                            buildingId = it.getLongOrNull(5),
                        ),
                    )
                }
            }
        }
    }

    fun allEdges(): List<GraphEdge> = withDb { db ->
        val cursor = db.rawQuery(
            "SELECT from_node_id, to_node_id, weight, bidirectional FROM edges",
            null,
        )
        cursor.use {
            buildList {
                while (it.moveToNext()) {
                    add(
                        GraphEdge(
                            fromNodeId = it.getLong(0),
                            toNodeId = it.getLong(1),
                            weight = it.getDouble(2),
                            bidirectional = it.getInt(3) == 1,
                        ),
                    )
                }
            }
        }
    }

    fun diagnostics(activeVersion: String?): DiagnosticsSnapshot = withDb { db ->
        DiagnosticsSnapshot(
            activeVersion = activeVersion,
            roomCount = DatabaseUtils.queryNumEntries(db, "rooms"),
            facilityCount = DatabaseUtils.queryNumEntries(db, "facilities"),
            nodeCount = DatabaseUtils.queryNumEntries(db, "nodes"),
            edgeCount = DatabaseUtils.queryNumEntries(db, "edges"),
        )
    }

    fun checkIntegrity(): Boolean = withDb { db ->
        val cursor = db.rawQuery("PRAGMA integrity_check;", null)
        cursor.use {
            if (!it.moveToFirst()) return@withDb false
            return@withDb it.getString(0).equals("ok", ignoreCase = true)
        }
    }

    private data class SearchDetails(
        val buildingId: Long?,
        val nodeId: Long?,
        val routingReason: String?,
    )

    private fun lookupSearchDestination(
        db: SQLiteDatabase,
        entityType: String,
        entityId: Long,
    ): SearchDetails {
        return when (entityType) {
            "room" -> {
                val cursor = db.rawQuery(
                    "SELECT building_id, node_id FROM rooms WHERE id = ?",
                    arrayOf(entityId.toString()),
                )
                cursor.use {
                    if (!it.moveToFirst()) return SearchDetails(null, null, "Room not found")
                    val nodeId = it.getLongOrNull(1)
                    SearchDetails(
                        buildingId = it.getLongOrNull(0),
                        nodeId = nodeId,
                        routingReason = if (nodeId == null) "Room is not linked to a graph node" else null,
                    )
                }
            }

            "building" -> {
                val cursor = db.rawQuery(
                    """
                    SELECT b.id, n.id
                    FROM buildings b
                    LEFT JOIN nodes n ON n.building_id = b.id AND n.graph_type = 'entrance'
                    WHERE b.id = ?
                    ORDER BY n.id ASC
                    LIMIT 1
                    """.trimIndent(),
                    arrayOf(entityId.toString()),
                )
                cursor.use {
                    if (!it.moveToFirst()) return SearchDetails(null, null, "Building not found")
                    val nodeId = it.getLongOrNull(1)
                    SearchDetails(
                        buildingId = it.getLongOrNull(0),
                        nodeId = nodeId,
                        routingReason = if (nodeId == null) "Building has no entrance node" else null,
                    )
                }
            }

            "facility" -> {
                val cursor = db.rawQuery(
                    "SELECT node_id FROM facilities WHERE id = ?",
                    arrayOf(entityId.toString()),
                )
                cursor.use {
                    if (!it.moveToFirst()) return SearchDetails(null, null, "Facility not found")
                    val nodeId = it.getLongOrNull(0)
                    SearchDetails(
                        buildingId = null,
                        nodeId = nodeId,
                        routingReason = if (nodeId == null) "Facility is not linked to a graph node" else null,
                    )
                }
            }

            else -> SearchDetails(null, null, "Unsupported destination type")
        }
    }
}

private fun android.database.Cursor.getLongOrNull(index: Int): Long? {
    if (isNull(index)) return null
    return getLong(index)
}

private fun android.database.Cursor.getDoubleOrNull(index: Int): Double? {
    if (isNull(index)) return null
    return getDouble(index)
}

private fun android.database.Cursor.getStringOrNull(index: Int): String? {
    if (isNull(index)) return null
    return getString(index)
}
