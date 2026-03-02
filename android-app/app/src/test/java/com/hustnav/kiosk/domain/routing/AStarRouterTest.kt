package com.hustnav.kiosk.domain.routing

import com.hustnav.kiosk.data.model.GraphEdge
import com.hustnav.kiosk.data.model.GraphNode
import com.hustnav.kiosk.data.model.RouteResult
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AStarRouterTest {
    @Test
    fun `returns shortest weighted path`() {
        val nodes = listOf(
            GraphNode(1, "outdoor", 0.0, 0.0, null, null),
            GraphNode(2, "outdoor", 1.0, 0.0, null, null),
            GraphNode(3, "outdoor", 2.0, 0.0, null, null),
            GraphNode(4, "outdoor", 1.0, 1.0, null, null),
        )
        val edges = listOf(
            GraphEdge(1, 2, 1.0, true),
            GraphEdge(2, 3, 1.0, true),
            GraphEdge(1, 4, 10.0, true),
            GraphEdge(4, 3, 10.0, true),
        )

        val router = AStarRouter(nodes, edges)
        val result = router.route(1, 3)
        assertTrue(result is RouteResult.Found)
        val found = result as RouteResult.Found
        assertEquals(listOf(1L, 2L, 3L), found.path.nodeIds)
        assertEquals(2.0, found.path.totalWeight, 0.0001)
    }

    @Test
    fun `returns no-route when graph is disconnected`() {
        val nodes = listOf(
            GraphNode(1, "outdoor", 0.0, 0.0, null, null),
            GraphNode(2, "outdoor", 1.0, 0.0, null, null),
            GraphNode(3, "outdoor", 10.0, 10.0, null, null),
        )
        val edges = listOf(GraphEdge(1, 2, 1.0, true))

        val router = AStarRouter(nodes, edges)
        val result = router.route(1, 3)

        assertTrue(result is RouteResult.NoRoute)
        val noRoute = result as RouteResult.NoRoute
        assertEquals(1L, noRoute.startNodeId)
        assertEquals(3L, noRoute.endNodeId)
    }
}

