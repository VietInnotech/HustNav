/**
 * PMTiles protocol registration for MapLibre GL JS.
 *
 * Translates `pmtiles://` URLs into HTTP Range Requests against static
 * .pmtiles archives. Must be called once before creating any Map instance.
 *
 * Reference: https://docs.protomaps.com/pmtiles/maplibre
 */

import maplibregl from "maplibre-gl";
import { PMTiles, Protocol } from "pmtiles";

import { BASEMAP_URL, CAMPUS_TILES_URL } from "./config";

let protocol: Protocol | null = null;

/**
 * Register the PMTiles protocol with MapLibre.
 *
 * Creates shared PMTiles instances for basemap and campus archives
 * so tile header is fetched only once per source.
 *
 * Safe to call multiple times — subsequent calls are no-ops.
 */
export function registerPMTilesProtocol(): void {
  if (protocol) return;

  protocol = new Protocol();

  // Pre-register known archives for optimal header caching.
  protocol.add(new PMTiles(BASEMAP_URL));
  protocol.add(new PMTiles(CAMPUS_TILES_URL));

  maplibregl.addProtocol("pmtiles", protocol.tile);
}

/**
 * Unregister the PMTiles protocol (for cleanup in tests or HMR).
 */
export function unregisterPMTilesProtocol(): void {
  if (!protocol) return;
  maplibregl.removeProtocol("pmtiles");
  protocol = null;
}
