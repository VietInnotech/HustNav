/**
 * MapView component using MapLibre GL JS.
 *
 * Renders the campus map centered on HUST with route overlay.
 * Uses vector tiles when available, otherwise falls back to OSM raster.
 */

import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useCallback, useEffect, useRef } from "react";

import type { RouteResponse } from "../api";

// HUST campus center (approximate)
const HUST_CENTER: [number, number] = [105.8431, 21.0045];
const DEFAULT_ZOOM = 16;

interface MapViewProps {
  route: RouteResponse | null;
  selectedCoord: { lon: number; lat: number } | null;
  onMapClick?: (lngLat: { lng: number; lat: number }) => void;
}

export function MapView({ route, selectedCoord, onMapClick }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<maplibregl.Marker | null>(null);

  // Initialize map
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        name: "HustNav Campus",
        sources: {
          osm: {
            type: "raster",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution:
              '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
          },
        },
        layers: [
          {
            id: "osm-tiles",
            type: "raster",
            source: "osm",
            minzoom: 0,
            maxzoom: 19,
          },
        ],
      },
      center: HUST_CENTER,
      zoom: DEFAULT_ZOOM,
      maxZoom: 20,
      minZoom: 12,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.ScaleControl({ maxWidth: 200, unit: "metric" }),
      "bottom-left",
    );

    map.on("click", (e) => {
      onMapClick?.({ lng: e.lngLat.lng, lat: e.lngLat.lat });
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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

      map.addSource("route", {
        type: "geojson",
        data: { type: "FeatureCollection", features },
      });

      // Outdoor segments — green dashed
      map.addLayer({
        id: "route-outdoor",
        type: "line",
        source: "route",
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
        id: "route-indoor",
        type: "line",
        source: "route",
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
    for (const layerId of ["route-outdoor", "route-indoor"]) {
      if (map.getLayer(layerId)) map.removeLayer(layerId);
    }
    if (map.getSource("route")) map.removeSource("route");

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
