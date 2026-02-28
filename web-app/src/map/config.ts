/**
 * Map configuration constants for HustNav.
 *
 * Centralizes map center, zoom bounds, source URLs, and layer IDs.
 */

/** HUST campus center (approximate). */
export const HUST_CENTER: [number, number] = [105.8431, 21.0045];

/** Default zoom level showing campus overview. */
export const DEFAULT_ZOOM = 16;

/** Minimum allowed zoom (world context). */
export const MIN_ZOOM = 12;

/** Maximum allowed zoom (room detail). */
export const MAX_ZOOM = 20;

/**
 * Basemap PMTiles URL.
 *
 * Default: self-hosted regional extract at /tiles/basemap.pmtiles (z0-15, ~8 MB).
 * Override via VITE_BASEMAP_URL env var for CDN or alternate source.
 */
export const BASEMAP_URL =
  import.meta.env.VITE_BASEMAP_URL ?? "/tiles/basemap.pmtiles";

/** Campus overlay PMTiles URL (hustmap z16-18 vector tiles). */
export const CAMPUS_TILES_URL =
  import.meta.env.VITE_CAMPUS_TILES_URL ?? "/tiles/campus.pmtiles";

/** Source IDs used in MapLibre style. */
export const SOURCE = {
  BASEMAP: "basemap",
  CAMPUS: "campus",
  ROUTE: "route",
  FLOOR: "floor",
  BUILDINGS_DATA: "buildings-data",
  FACILITIES_DATA: "facilities-data",
} as const;

/** Route layer IDs. */
export const ROUTE_LAYER = {
  OUTDOOR: "route-outdoor",
  INDOOR: "route-indoor",
} as const;

/** Data overlay layer IDs. */
export const DATA_LAYER = {
  BUILDING_MARKERS: "data-building-markers",
  BUILDING_LABELS: "data-building-labels",
  FACILITY_MARKERS: "data-facility-markers",
  FACILITY_LABELS: "data-facility-labels",
} as const;

/** Floor overlay layer ID prefix. */
export const FLOOR_LAYER_PREFIX = "floor-" as const;
