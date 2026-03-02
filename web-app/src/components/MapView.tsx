/**
 * MapView component using MapLibre GL JS.
 *
 * Renders the campus map with an all-vector basemap:
 *   Layer 1 — Protomaps OSM basemap (z0-15) via PMTiles
 *   Layer 2 — Campus overlay (z16-18) via PMTiles
 *   Layer 3 — Data overlays (buildings, facilities from API GeoJSON)
 *   Layer 4 — Route / floor GeoJSON overlays
 */

import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useCallback, useEffect, useRef } from "react";

import type { GeoJSONFeatureCollection, RouteResponse } from "../api";
import {
  DATA_LAYER,
  DEFAULT_ZOOM,
  HUST_CENTER,
  MAX_ZOOM,
  MIN_ZOOM,
  ROUTE_LAYER,
  SOURCE,
  buildMapStyle,
  registerPMTilesProtocol,
} from "../map";

interface MapViewProps {
  lang?: "vi" | "en";
  route: RouteResponse | null;
  selectedCoord: { lon: number; lat: number } | null;
  floorOverlay?: {
    level: number;
    url: string;
    minLon: number;
    minLat: number;
    maxLon: number;
    maxLat: number;
  } | null;
  buildingsGeoJSON?: GeoJSONFeatureCollection | null;
  facilitiesGeoJSON?: GeoJSONFeatureCollection | null;
  onMapClick?: (lngLat: { lng: number; lat: number }) => void;
  /** Called when user clicks a building marker on the map. */
  onBuildingClick?: (buildingId: number) => void;
  /** Called when user clicks a facility marker on the map. */
  onFacilityClick?: (facilityId: number) => void;
}

// Register PMTiles protocol once at module level.
registerPMTilesProtocol();

export function MapView({
  lang = "vi",
  route,
  selectedCoord,
  floorOverlay,
  buildingsGeoJSON,
  facilitiesGeoJSON,
  onMapClick,
  onBuildingClick,
  onFacilityClick,
}: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<maplibregl.Marker | null>(null);
  const mapLoadedRef = useRef(false);

  // Initialize map
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: buildMapStyle(lang),
      center: HUST_CENTER,
      zoom: DEFAULT_ZOOM,
      maxZoom: MAX_ZOOM,
      minZoom: MIN_ZOOM,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.ScaleControl({ maxWidth: 200, unit: "metric" }),
      "bottom-left",
    );

    map.on("click", (e) => {
      onMapClick?.({ lng: e.lngLat.lng, lat: e.lngLat.lat });
    });

    map.on("load", () => {
      mapLoadedRef.current = true;
    });

    // Building marker click handler
    map.on("click", DATA_LAYER.BUILDING_MARKERS, (e) => {
      const feature = e.features?.[0];
      if (feature?.properties?.id) {
        e.originalEvent.stopPropagation();
        onBuildingClick?.(feature.properties.id as number);
      }
    });

    // Facility marker click handler
    map.on("click", DATA_LAYER.FACILITY_MARKERS, (e) => {
      const feature = e.features?.[0];
      if (feature?.properties?.id) {
        e.originalEvent.stopPropagation();
        onFacilityClick?.(feature.properties.id as number);
      }
    });

    // Cursor styling for interactive layers
    for (const layerId of [
      DATA_LAYER.BUILDING_MARKERS,
      DATA_LAYER.FACILITY_MARKERS,
    ]) {
      map.on("mouseenter", layerId, () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", layerId, () => {
        map.getCanvas().style.cursor = "";
      });
    }

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      mapLoadedRef.current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Data layers (buildings, facilities) ────────────────────

  const updateDataLayers = useCallback(
    (
      map: maplibregl.Map,
      buildings: GeoJSONFeatureCollection | null | undefined,
      facilities: GeoJSONFeatureCollection | null | undefined,
    ) => {
      // --- Buildings ---
      if (buildings) {
        const existingSrc = map.getSource(
          SOURCE.BUILDINGS_DATA,
        ) as maplibregl.GeoJSONSource | null;
        if (existingSrc) {
          existingSrc.setData(buildings as GeoJSON.GeoJSON);
        } else {
          map.addSource(SOURCE.BUILDINGS_DATA, {
            type: "geojson",
            data: buildings as GeoJSON.GeoJSON,
          });
          // Circle markers
          map.addLayer({
            id: DATA_LAYER.BUILDING_MARKERS,
            type: "circle",
            source: SOURCE.BUILDINGS_DATA,
            minzoom: 15,
            paint: {
              "circle-radius": [
                "interpolate",
                ["linear"],
                ["zoom"],
                15,
                4,
                18,
                8,
              ],
              "circle-color": "#1a237e",
              "circle-stroke-color": "#ffffff",
              "circle-stroke-width": 2,
              "circle-opacity": 0.85,
            },
          });
          // Labels
          map.addLayer({
            id: DATA_LAYER.BUILDING_LABELS,
            type: "symbol",
            source: SOURCE.BUILDINGS_DATA,
            minzoom: 16,
            layout: {
              "text-field": [
                "coalesce",
                ["get", "code"],
                ["get", "name_en"],
                ["get", "name"],
              ],
              "text-size": 11,
              "text-offset": [0, 1.5],
              "text-anchor": "top",
              "text-max-width": 8,
              "text-allow-overlap": false,
            },
            paint: {
              "text-color": "#1a237e",
              "text-halo-color": "#ffffff",
              "text-halo-width": 1.5,
            },
          });
        }
      }

      // --- Facilities ---
      if (facilities) {
        const existingSrc = map.getSource(
          SOURCE.FACILITIES_DATA,
        ) as maplibregl.GeoJSONSource | null;
        if (existingSrc) {
          existingSrc.setData(facilities as GeoJSON.GeoJSON);
        } else {
          map.addSource(SOURCE.FACILITIES_DATA, {
            type: "geojson",
            data: facilities as GeoJSON.GeoJSON,
          });
          // Circle markers (green for facilities)
          map.addLayer({
            id: DATA_LAYER.FACILITY_MARKERS,
            type: "circle",
            source: SOURCE.FACILITIES_DATA,
            minzoom: 15,
            paint: {
              "circle-radius": [
                "interpolate",
                ["linear"],
                ["zoom"],
                15,
                3,
                18,
                6,
              ],
              "circle-color": "#388e3c",
              "circle-stroke-color": "#ffffff",
              "circle-stroke-width": 1.5,
              "circle-opacity": 0.85,
            },
          });
          // Labels
          map.addLayer({
            id: DATA_LAYER.FACILITY_LABELS,
            type: "symbol",
            source: SOURCE.FACILITIES_DATA,
            minzoom: 16.5,
            layout: {
              "text-field": [
                "coalesce",
                ["get", "label_en"],
                ["get", "label_vi"],
                ["get", "display_name"],
              ],
              "text-size": 10,
              "text-offset": [0, 1.3],
              "text-anchor": "top",
              "text-max-width": 7,
              "text-allow-overlap": false,
            },
            paint: {
              "text-color": "#2e7d32",
              "text-halo-color": "#ffffff",
              "text-halo-width": 1,
            },
          });
        }
      }
    },
    [],
  );

  // Apply data layers when GeoJSON data arrives
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const applyLayers = () =>
      updateDataLayers(map, buildingsGeoJSON, facilitiesGeoJSON);

    if (mapLoadedRef.current) {
      applyLayers();
    } else {
      map.on("load", applyLayers);
    }
  }, [buildingsGeoJSON, facilitiesGeoJSON, updateDataLayers]);

  // Draw route overlay
  const drawRoute = useCallback(
    (map: maplibregl.Map, routeData: RouteResponse) => {
      // Remove any existing route layers/sources
      clearRoute(map);

      // Build GeoJSON from route segments
      const features: GeoJSON.Feature[] = [];

      for (const segment of routeData.segments) {
        if (segment.nodes.length < 2) continue;

        const coordinates: [number, number][] = segment.nodes.map((n) => [
          n.x,
          n.y,
        ]);

        features.push({
          type: "Feature",
          properties: {
            segment_type: segment.segment_type,
            floor_level: segment.floor_level,
            building_id: segment.building_id,
          },
          geometry: {
            type: "LineString",
            coordinates,
          },
        });
      }

      // Start and end markers
      const firstNode = routeData.segments[0]?.nodes[0];
      const lastSeg = routeData.segments[routeData.segments.length - 1];
      const lastNode = lastSeg?.nodes[lastSeg.nodes.length - 1];

      map.addSource(SOURCE.ROUTE, {
        type: "geojson",
        data: { type: "FeatureCollection", features },
      });

      // Outdoor segments — green dashed
      map.addLayer({
        id: ROUTE_LAYER.OUTDOOR,
        type: "line",
        source: SOURCE.ROUTE,
        filter: ["==", ["get", "segment_type"], "outdoor"],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#4caf50",
          "line-width": 5,
          "line-dasharray": [2, 1],
        },
      });

      // Indoor segments — blue solid
      map.addLayer({
        id: ROUTE_LAYER.INDOOR,
        type: "line",
        source: SOURCE.ROUTE,
        filter: ["==", ["get", "segment_type"], "indoor"],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#2196f3",
          "line-width": 5,
        },
      });

      // Start marker
      if (firstNode) {
        new maplibregl.Marker({ color: "#4caf50" })
          .setLngLat([firstNode.x, firstNode.y])
          .setPopup(new maplibregl.Popup().setText("Start"))
          .addTo(map);
      }

      // End marker
      if (lastNode) {
        new maplibregl.Marker({ color: "#d32f2f" })
          .setLngLat([lastNode.x, lastNode.y])
          .setPopup(new maplibregl.Popup().setText("Destination"))
          .addTo(map);
      }

      // Fit bounds to route
      if (features.length > 0) {
        const allCoords = features.flatMap(
          (f) => (f.geometry as GeoJSON.LineString).coordinates,
        );
        const bounds = allCoords.reduce(
          (b, c) => b.extend(c as [number, number]),
          new maplibregl.LngLatBounds(
            allCoords[0] as [number, number],
            allCoords[0] as [number, number],
          ),
        );
        map.fitBounds(bounds, { padding: 80, maxZoom: 18 });
      }
    },
    [],
  );

  // Clear route from map
  const clearRoute = (map: maplibregl.Map) => {
    for (const layerId of [ROUTE_LAYER.OUTDOOR, ROUTE_LAYER.INDOOR]) {
      if (map.getLayer(layerId)) map.removeLayer(layerId);
    }
    if (map.getSource(SOURCE.ROUTE)) map.removeSource(SOURCE.ROUTE);

    // Remove existing markers (except the selected coord marker)
    const markers = document.querySelectorAll(".maplibregl-marker");
    markers.forEach((m) => {
      if (m !== markerRef.current?.getElement()) {
        m.remove();
      }
    });
  };

  // Update route on map when route changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const handler = () => {
      if (route) {
        drawRoute(map, route);
      } else {
        clearRoute(map);
      }
    };

    if (map.isStyleLoaded()) {
      handler();
    } else {
      map.on("load", handler);
    }
  }, [route, drawRoute]);

  const FLOOR_LAYER_ID = "floor-overlay-raster";

  const clearFloorOverlay = useCallback((map: maplibregl.Map) => {
    if (map.getLayer(FLOOR_LAYER_ID)) map.removeLayer(FLOOR_LAYER_ID);
    if (map.getSource(SOURCE.FLOOR)) map.removeSource(SOURCE.FLOOR);
  }, []);

  const drawFloorOverlay = useCallback(
    (
      map: maplibregl.Map,
      overlay: {
        url: string;
        minLon: number;
        minLat: number;
        maxLon: number;
        maxLat: number;
      },
    ) => {
      clearFloorOverlay(map);
      map.addSource(SOURCE.FLOOR, {
        type: "image",
        url: overlay.url,
        coordinates: [
          [overlay.minLon, overlay.maxLat],
          [overlay.maxLon, overlay.maxLat],
          [overlay.maxLon, overlay.minLat],
          [overlay.minLon, overlay.minLat],
        ],
      });
      map.addLayer({
        id: FLOOR_LAYER_ID,
        type: "raster",
        source: SOURCE.FLOOR,
        paint: {
          "raster-opacity": 0.65,
          "raster-fade-duration": 0,
        },
      });
    },
    [clearFloorOverlay],
  );

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const handler = () => {
      if (floorOverlay) {
        drawFloorOverlay(map, floorOverlay);
      } else {
        clearFloorOverlay(map);
      }
    };

    if (map.isStyleLoaded()) {
      handler();
    } else {
      map.on("load", handler);
    }
  }, [clearFloorOverlay, drawFloorOverlay, floorOverlay]);

  // Rebuild style when language changes so basemap labels switch with i18n.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;
    map.once("style.load", () => {
      updateDataLayers(map, buildingsGeoJSON, facilitiesGeoJSON);
      if (route) drawRoute(map, route);
      if (floorOverlay) drawFloorOverlay(map, floorOverlay);
    });
    map.setStyle(buildMapStyle(lang));
  }, [
    lang,
    buildingsGeoJSON,
    facilitiesGeoJSON,
    route,
    floorOverlay,
    updateDataLayers,
    drawRoute,
    drawFloorOverlay,
  ]);

  // Show selected coordinate marker
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (markerRef.current) {
      markerRef.current.remove();
      markerRef.current = null;
    }

    if (selectedCoord) {
      markerRef.current = new maplibregl.Marker({ color: "#ff6f00" })
        .setLngLat([selectedCoord.lon, selectedCoord.lat])
        .addTo(map);

      map.flyTo({
        center: [selectedCoord.lon, selectedCoord.lat],
        zoom: Math.max(map.getZoom(), 17),
        duration: 800,
      });
    }
  }, [selectedCoord]);

  return (
    <div className="map-container">
      <div ref={containerRef} className="map-canvas" />
    </div>
  );
}
