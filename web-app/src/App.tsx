/**
 * HustNav Web App — Main application component.
 *
 * Implements the public web navigation experience (FR-09):
 *   Search → Select → Route → Map display
 *
 * Bilingual UI with Vietnamese default (Invariant 3).
 */

import { useCallback, useEffect, useState } from "react";
import type { RouteResponse, SearchResultItem } from "./api";
import { DetailPanel, FloorSelector, MapView, RoutePanel, SearchBar } from "./components";
import {
  useBuilding,
  useBuildingsGeoJSON,
  useFacilitiesGeoJSON,
  useNearestNode,
  useRoute,
} from "./hooks/useApi";
import { useI18n } from "./i18n";

import "./styles.css";

type ViewState = "search" | "detail" | "route";

export function App() {
  const { t, toggleLang, lang } = useI18n();

  const [view, setView] = useState<ViewState>("search");
  const [selectedItem, setSelectedItem] = useState<SearchResultItem | null>(
    null,
  );
  const [routeData, setRouteData] = useState<RouteResponse | null>(null);
  const [mobileOpen, setMobileOpen] = useState(true);
  const [startNodeId, setStartNodeId] = useState<string>("");
  const [floorSelection, setFloorSelection] = useState<{
    level: number;
    url: string;
    minLon: number;
    minLat: number;
    maxLon: number;
    maxLat: number;
  } | null>(null);

  const routeMutation = useRoute();
  const nearestNodeMutation = useNearestNode();

  // Fetch building/facility GeoJSON for map data layers
  const { data: buildingsGeoJSON } = useBuildingsGeoJSON();
  const { data: facilitiesGeoJSON } = useFacilitiesGeoJSON();
  const selectedBuildingId =
    selectedItem?.entity_type === "building"
      ? selectedItem.entity_id
      : selectedItem?.building_id ?? null;
  const selectedBuildingQuery = useBuilding(selectedBuildingId);
  const selectedBuildingFloors = selectedBuildingQuery.data?.floors ?? [];

  // Derive a coordinate for the selected destination
  const selectedCoord = useCallback((): { lon: number; lat: number } | null => {
    if (!routeData) return null;
    // Use the last node of the last segment as destination coordinate
    const lastSeg = routeData.segments[routeData.segments.length - 1];
    const lastNode = lastSeg?.nodes[lastSeg.nodes.length - 1];
    if (lastNode) return { lon: lastNode.x, lat: lastNode.y };
    return null;
  }, [routeData]);

  const handleSearchSelect = useCallback((item: SearchResultItem) => {
    setSelectedItem(item);
    setView("detail");
  }, []);

  const handleBackToSearch = useCallback(() => {
    setSelectedItem(null);
    setView("search");
  }, []);

  const handleRouteRequest = useCallback(
    async (destinationNodeId: number) => {
      const origin = Number.parseInt(startNodeId, 10);
      if (!Number.isFinite(origin)) return;
      try {
        const result = await routeMutation.mutateAsync({
          startNodeId: origin,
          endNodeId: destinationNodeId,
        });
        setRouteData(result);
        setView("route");
        // On mobile, collapse panel to show map
        setMobileOpen(false);
      } catch {
        // Error is captured by mutation state
      }
    },
    [routeMutation, startNodeId],
  );

  const handleClearRoute = useCallback(() => {
    setRouteData(null);
    setView(selectedItem ? "detail" : "search");
    setMobileOpen(true);
  }, [selectedItem]);

  const handleUseMyLocation = useCallback(() => {
    if (!("geolocation" in navigator)) return;
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const nearest = await nearestNodeMutation.mutateAsync({
            lat: pos.coords.latitude,
            lon: pos.coords.longitude,
          });
          setStartNodeId(String(nearest.node_id));
        } catch {
          // ignored; surfaced by mutation state if needed
        }
      },
      () => {
        // user denied or unavailable
      },
      { enableHighAccuracy: true, timeout: 7000, maximumAge: 10000 },
    );
  }, [nearestNodeMutation]);

  useEffect(() => {
    // Resolve a best-effort default origin dynamically when app loads.
    if (startNodeId) return;
    nearestNodeMutation
      .mutateAsync({ lat: 21.0045, lon: 105.8431 })
      .then((nearest) => {
        setStartNodeId(String(nearest.node_id));
      })
      .catch(() => {
        // keep empty input; user can still provide start manually
      });
  }, [nearestNodeMutation, startNodeId]);

  useEffect(() => {
    // Floor overlay is scoped to currently selected building.
    setFloorSelection(null);
  }, [selectedBuildingId]);

  const handleFloorChange = useCallback(
    (_floorId: number, level: number) => {
      const found = selectedBuildingFloors.find((f) => f.level === level);
      if (
        !found?.map_asset_path ||
        found.overlay_min_lon == null ||
        found.overlay_min_lat == null ||
        found.overlay_max_lon == null ||
        found.overlay_max_lat == null
      ) {
        setFloorSelection(null);
        return;
      }
      setFloorSelection({
        level,
        url: found.map_asset_path,
        minLon: found.overlay_min_lon,
        minLat: found.overlay_min_lat,
        maxLon: found.overlay_max_lon,
        maxLat: found.overlay_max_lat,
      });
    },
    [selectedBuildingFloors],
  );

  /** Handle building marker click on map — transition to detail view. */
  const handleBuildingMapClick = useCallback(
    (buildingId: number) => {
      const feature = buildingsGeoJSON?.features.find(
        (f) => f.properties?.id === buildingId,
      );
      const entranceNodeId =
        typeof feature?.properties?.entrance_node_id === "number"
          ? feature.properties.entrance_node_id
          : null;
      const item: SearchResultItem = {
        entity_type: "building",
        entity_id: buildingId,
        building_id: buildingId,
        label:
          (lang === "vi"
            ? feature?.properties?.display_name ??
              feature?.properties?.name_vi ??
              feature?.properties?.name
            : feature?.properties?.name_en ?? feature?.properties?.name) ??
          `Building ${buildingId}`,
        label_secondary:
          (lang === "vi"
            ? feature?.properties?.name_en
            : feature?.properties?.name_vi) ?? null,
        building_name: null,
        floor_level: null,
        node_id: entranceNodeId,
        routable: entranceNodeId != null,
        routing_reason:
          entranceNodeId != null ? null : "Building has no entrance node",
        score: 1,
      };
      setSelectedItem(item);
      setView("detail");
      setMobileOpen(true);
    },
    [buildingsGeoJSON, lang],
  );

  /** Handle facility marker click on map — transition to detail view. */
  const handleFacilityMapClick = useCallback(
    (facilityId: number) => {
      const feat = facilitiesGeoJSON?.features.find(
        (f) => f.properties?.id === facilityId,
      );
      const item: SearchResultItem = {
        entity_type: "facility",
        entity_id: facilityId,
        building_id: null,
        label:
          feat?.properties?.label_en ??
          feat?.properties?.display_name ??
          `Facility ${facilityId}`,
        label_secondary: feat?.properties?.label_vi ?? null,
        building_name: null,
        floor_level: null,
        node_id: feat?.properties?.node_id ?? null,
        routable: (feat?.properties?.node_id ?? null) != null,
        routing_reason:
          (feat?.properties?.node_id ?? null) != null
            ? null
            : "Facility is not linked to a graph node",
        score: 1,
      };
      setSelectedItem(item);
      setView("detail");
      setMobileOpen(true);
    },
    [facilitiesGeoJSON],
  );

  return (
    <div className="app-layout">
      {/* Header */}
      <header className="app-header">
        <div style={{ display: "flex", alignItems: "center" }}>
          <h1>{t("app.title")}</h1>
          <span className="app-header-subtitle">{t("app.subtitle")}</span>
        </div>
        <button className="lang-toggle" onClick={toggleLang}>
          {t("lang.toggle")}
        </button>
      </header>

      {/* Body: Side Panel + Map */}
      <div className="app-body">
        {/* Mobile toggle button */}
        <button
          className="mobile-panel-toggle"
          onClick={() => setMobileOpen(!mobileOpen)}
        >
          {mobileOpen ? "☰ Map" : "☰ Search"}
        </button>

        {/* Side Panel */}
        <aside className={`side-panel ${!mobileOpen ? "collapsed" : ""}`}>
          <div className="panel-section">
            <label className="detail-meta-label" htmlFor="start-node-input">
              {t("route.start_node")}
            </label>
            <div style={{ display: "flex", gap: 8, marginTop: 6 }}>
              <input
                id="start-node-input"
                type="number"
                value={startNodeId}
                onChange={(e) => setStartNodeId(e.target.value)}
                className="search-input"
                style={{ padding: "8px 10px" }}
              />
              <button className="lang-toggle" onClick={handleUseMyLocation}>
                {t("route.use_gps")}
              </button>
            </div>
          </div>

          {selectedBuildingQuery.data?.floors && (
            <div className="panel-section">
              <FloorSelector
                floors={selectedBuildingFloors}
                activeFloor={floorSelection?.level ?? null}
                onFloorChange={handleFloorChange}
              />
            </div>
          )}

          {view === "search" && <SearchBar onSelect={handleSearchSelect} />}

          {view === "detail" && selectedItem && (
            <DetailPanel
              item={selectedItem}
              onBack={handleBackToSearch}
              onRoute={handleRouteRequest}
            />
          )}

          {view === "route" && routeData && (
            <RoutePanel route={routeData} onClear={handleClearRoute} />
          )}

          {/* Route error state */}
          {view === "detail" && routeMutation.isError && (
            <div className="error-state" style={{ padding: 16 }}>
              <p>{t("route.no_route")}</p>
              <p style={{ fontSize: "0.8rem", marginTop: 8 }}>
                {routeMutation.error?.message}
              </p>
            </div>
          )}

          {/* Route loading */}
          {routeMutation.isPending && (
            <div className="empty-state">
              <span className="loading-spinner" />
              <p style={{ marginTop: 8 }}>{t("route.calculate")}…</p>
            </div>
          )}
        </aside>

        {/* Map View */}
        <MapView
          lang={lang}
          route={routeData}
          selectedCoord={selectedCoord()}
          floorOverlay={floorSelection}
          buildingsGeoJSON={buildingsGeoJSON}
          facilitiesGeoJSON={facilitiesGeoJSON}
          onBuildingClick={handleBuildingMapClick}
          onFacilityClick={handleFacilityMapClick}
        />
      </div>
    </div>
  );
}
