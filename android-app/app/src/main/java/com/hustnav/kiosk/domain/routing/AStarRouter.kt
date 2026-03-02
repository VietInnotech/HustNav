package com.hustnav.kiosk.domain.routing

import com.hustnav.kiosk.data.model.GraphEdge
import com.hustnav.kiosk.data.model.GraphNode
import com.hustnav.kiosk.data.model.RoutePath
import com.hustnav.kiosk.data.model.RouteResult
import java.util.PriorityQueue
import kotlin.math.sqrt

class AStarRouter(
    nodes: List<GraphNode>,
    edges: List<GraphEdge>,
) {
    private val nodeById = nodes.associateBy { it.id }
    private val adjacency: Map<Long, List<Neighbor>>

    init {
        val mutable = mutableMapOf<Long, MutableList<Neighbor>>()
        edges.forEach { edge ->
            mutable.getOrPut(edge.fromNodeId) { mutableListOf() }
                .add(Neighbor(edge.toNodeId, edge.weight))
            if (edge.bidirectional) {
                mutable.getOrPut(edge.toNodeId) { mutableListOf() }
                    .add(Neighbor(edge.fromNodeId, edge.weight))
            }
        }
        adjacency = mutable
    }

    fun route(startNodeId: Long, endNodeId: Long): RouteResult {
        if (startNodeId == endNodeId && nodeById.containsKey(startNodeId)) {
            return RouteResult.Found(RoutePath(listOf(startNodeId), 0.0))
        }
        if (!nodeById.containsKey(startNodeId) || !nodeById.containsKey(endNodeId)) {
            return RouteResult.NoRoute(
                startNodeId = startNodeId,
                endNodeId = endNodeId,
                reason = "Start or end node does not exist",
            )
        }

        val gScore = mutableMapOf(startNodeId to 0.0)
        val cameFrom = mutableMapOf<Long, Long>()
        val open = PriorityQueue<State>(compareBy<State> { it.fScore }.thenBy { it.nodeId })
        open.add(State(startNodeId, heuristic(startNodeId, endNodeId)))

        while (open.isNotEmpty()) {
            val current = open.poll().nodeId
            if (current == endNodeId) {
                val path = reconstructPath(cameFrom, current)
                return RouteResult.Found(RoutePath(path, gScore[current] ?: 0.0))
            }

            val neighbors = adjacency[current].orEmpty()
            for (neighbor in neighbors) {
                val tentative = (gScore[current] ?: Double.POSITIVE_INFINITY) + neighbor.weight
                if (tentative < (gScore[neighbor.nodeId] ?: Double.POSITIVE_INFINITY)) {
                    cameFrom[neighbor.nodeId] = current
                    gScore[neighbor.nodeId] = tentative
                    val fScore = tentative + heuristic(neighbor.nodeId, endNodeId)
                    open.add(State(neighbor.nodeId, fScore))
                }
            }
        }

        return RouteResult.NoRoute(
            startNodeId = startNodeId,
            endNodeId = endNodeId,
            reason = "No route found between the specified nodes",
        )
    }

    private fun heuristic(from: Long, to: Long): Double {
        val a = nodeById[from] ?: return 0.0
        val b = nodeById[to] ?: return 0.0
        val dx = a.x - b.x
        val dy = a.y - b.y
        return sqrt((dx * dx) + (dy * dy))
    }

    private fun reconstructPath(cameFrom: Map<Long, Long>, endNodeId: Long): List<Long> {
        val path = mutableListOf(endNodeId)
        var current = endNodeId
        while (cameFrom.containsKey(current)) {
            current = cameFrom.getValue(current)
            path.add(current)
        }
        path.reverse()
        return path
    }

    private data class Neighbor(
        val nodeId: Long,
        val weight: Double,
    )

    private data class State(
        val nodeId: Long,
        val fScore: Double,
    )
}

