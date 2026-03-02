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
  fetchBuildingsGeoJSON,
  fetchNearestNode,
  fetchFacilitiesGeoJSON,
  searchDestinations,
  type BuildingDetail,
  type BuildingSummary,
  type GeoJSONFeatureCollection,
  type NearestNodeResponse,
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

export function useNearestNode() {
  return useMutation<NearestNodeResponse, Error, { lat: number; lon: number }>({
    mutationFn: ({ lat, lon }) => fetchNearestNode(lat, lon),
  });
}

/** GeoJSON FeatureCollection of all buildings with coordinates. */
export function useBuildingsGeoJSON() {
  return useQuery<GeoJSONFeatureCollection>({
    queryKey: ["buildings-geojson"],
    queryFn: fetchBuildingsGeoJSON,
    staleTime: 10 * 60_000, // 10 min — static data
  });
}

/** GeoJSON FeatureCollection of all facilities with coordinates. */
export function useFacilitiesGeoJSON() {
  return useQuery<GeoJSONFeatureCollection>({
    queryKey: ["facilities-geojson"],
    queryFn: fetchFacilitiesGeoJSON,
    staleTime: 10 * 60_000,
  });
}
