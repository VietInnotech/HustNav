/**
 * React Query hooks for HustNav API.
 *
 * Wraps the API client with caching, deduplication, and error handling.
 */

import {
  useMutation,
  useQuery,
  type UseQueryOptions,
} from "@tanstack/react-query";
import {
  calculateRoute,
  fetchBuilding,
  fetchBuildings,
  searchDestinations,
  type BuildingDetail,
  type BuildingSummary,
  type RouteResponse,
  type SearchResponse,
} from "../api";

export function useBuildings(type?: string) {
  return useQuery<BuildingSummary[]>({
    queryKey: ["buildings", type],
    queryFn: () => fetchBuildings(type),
    staleTime: 5 * 60_000, // 5 min — buildings rarely change
  });
}

export function useBuilding(id: number | null) {
  return useQuery<BuildingDetail>({
    queryKey: ["building", id],
    queryFn: () => fetchBuilding(id!),
    enabled: id !== null,
    staleTime: 5 * 60_000,
  } satisfies UseQueryOptions<BuildingDetail>);
}

export function useSearch(query: string, limit = 20) {
  return useQuery<SearchResponse>({
    queryKey: ["search", query, limit],
    queryFn: () => searchDestinations(query, limit),
    enabled: query.length > 0,
    staleTime: 30_000,
    placeholderData: (prev) => prev,
  });
}

export function useRoute() {
  return useMutation<
    RouteResponse,
    Error,
    { startNodeId: number; endNodeId: number }
  >({
    mutationFn: ({ startNodeId, endNodeId }) =>
      calculateRoute(startNodeId, endNodeId),
  });
}
