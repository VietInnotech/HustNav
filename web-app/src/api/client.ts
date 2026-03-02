/**
 * API client for HustNav public read-only API.
 *
 * Base URL is resolved from Vite env or falls back to relative path
 * (for reverse-proxy deployment where API is same-origin).
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, body.detail ?? res.statusText);
  }
  return res.json() as Promise<T>;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// ── Types matching backend schemas ─────────────────────────────

export interface BuildingSummary {
  id: number;
  name: string;
  code: string | null;
  display_name: string | null;
  name_vi: string | null;
  name_en: string | null;
  type: string | null;
  coordinate_lat: number | null;
  coordinate_lon: number | null;
  total_floor: number | null;
}

export interface FloorSummary {
  id: number;
  level: number;
  map_asset_path: string | null;
  overlay_min_lon?: number | null;
  overlay_min_lat?: number | null;
  overlay_max_lon?: number | null;
  overlay_max_lat?: number | null;
}

export interface BuildingDetail extends BuildingSummary {
  floors: FloorSummary[];
}

export interface RoomResponse {
  id: number;
  building_id: number;
  floor_id: number | null;
  room_code: string | null;
  name_vi: string | null;
  name_en: string | null;
  type: string | null;
  capacity: number | null;
  display_name: string | null;
  node_id: number | null;
}

export interface FacilityResponse {
  id: number;
  type: string;
  label_vi: string | null;
  label_en: string | null;
  display_name: string | null;
  coordinate_lat: number | null;
  coordinate_lon: number | null;
  open_hours: string | null;
  node_id: number | null;
}

export interface SearchResultItem {
  entity_type: "building" | "room" | "facility";
  entity_id: number;
  building_id?: number | null;
  label: string;
  label_secondary: string | null;
  building_name: string | null;
  floor_level: number | null;
  node_id: number | null;
  routable?: boolean;
  routing_reason?: string | null;
  score: number;
}

export interface SearchResponse {
  query: string;
  results: SearchResultItem[];
  total: number;
}

export interface RouteNodeStep {
  node_id: number;
  x: number;
  y: number;
  graph_type: string;
  label: string | null;
  floor_id: number | null;
  building_id: number | null;
}

export interface RouteSegment {
  segment_type: "outdoor" | "indoor";
  building_id: number | null;
  floor_id: number | null;
  floor_level: number | null;
  nodes: RouteNodeStep[];
  distance: number;
}

export interface RouteResponse {
  start_node_id: number;
  end_node_id: number;
  total_distance: number;
  segments: RouteSegment[];
  node_count: number;
}

export interface NearestNodeResponse {
  node_id: number;
  graph_type: string;
  distance_m: number;
  x: number;
  y: number;
}

export interface DatasetManifest {
  version: string;
  checksum: string;
  created_at: string;
  notes: string | null;
}

// ── API functions ──────────────────────────────────────────────

export function fetchBuildings(type?: string): Promise<BuildingSummary[]> {
  const params = type ? `?type=${encodeURIComponent(type)}` : "";
  return request<BuildingSummary[]>(`/buildings${params}`);
}

export function fetchBuilding(id: number): Promise<BuildingDetail> {
  return request<BuildingDetail>(`/buildings/${id}`);
}

export function fetchRooms(params?: {
  building_id?: number;
  floor_id?: number;
}): Promise<RoomResponse[]> {
  const search = new URLSearchParams();
  if (params?.building_id != null)
    search.set("building_id", String(params.building_id));
  if (params?.floor_id != null) search.set("floor_id", String(params.floor_id));
  const qs = search.toString();
  return request<RoomResponse[]>(`/rooms${qs ? `?${qs}` : ""}`);
}

export function fetchRoom(id: number): Promise<RoomResponse> {
  return request<RoomResponse>(`/rooms/${id}`);
}

export function fetchFacilities(type?: string): Promise<FacilityResponse[]> {
  const params = type ? `?type=${encodeURIComponent(type)}` : "";
  return request<FacilityResponse[]>(`/facilities${params}`);
}

export function fetchFacility(id: number): Promise<FacilityResponse> {
  return request<FacilityResponse>(`/facilities/${id}`);
}

export function searchDestinations(
  q: string,
  limit = 20,
): Promise<SearchResponse> {
  return request<SearchResponse>(
    `/search?q=${encodeURIComponent(q)}&limit=${limit}`,
  );
}

export function calculateRoute(
  startNodeId: number,
  endNodeId: number,
): Promise<RouteResponse> {
  return request<RouteResponse>("/route", {
    method: "POST",
    body: JSON.stringify({
      start_node_id: startNodeId,
      end_node_id: endNodeId,
    }),
  });
}

export function fetchNearestNode(
  lat: number,
  lon: number,
): Promise<NearestNodeResponse> {
  return request<NearestNodeResponse>(
    `/nodes/nearest?lat=${encodeURIComponent(String(lat))}&lon=${encodeURIComponent(String(lon))}`,
  );
}

export function fetchDatasetManifest(): Promise<DatasetManifest> {
  return request<DatasetManifest>("/datasets/current");
}

// ── GeoJSON layers ─────────────────────────────────────────────

export interface GeoJSONFeatureCollection {
  type: "FeatureCollection";
  features: GeoJSON.Feature[];
}

export function fetchBuildingsGeoJSON(): Promise<GeoJSONFeatureCollection> {
  return request<GeoJSONFeatureCollection>("/buildings/geojson");
}

export function fetchFacilitiesGeoJSON(): Promise<GeoJSONFeatureCollection> {
  return request<GeoJSONFeatureCollection>("/facilities/geojson");
}
