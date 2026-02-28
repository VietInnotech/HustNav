/**
 * HustNav Web App — Main application component.
 *
 * Implements the public web navigation experience (FR-09):
 *   Search → Select → Route → Map display
 *
 * Bilingual UI with Vietnamese default (Invariant 3).
 */

import { useCallback, useState } from "react";
import type { RouteResponse, SearchResultItem } from "./api";
import { DetailPanel, MapView, RoutePanel, SearchBar } from "./components";
import {
  useBuildingsGeoJSON,
  useFacilitiesGeoJSON,
  useRoute,
} from "./hooks/useApi";
import { useI18n } from "./i18n";

import "./styles.css";

/** Kiosk origin node — used as default start for web route preview.
 *  This should match the configured kiosk start node in the dataset. */
const DEFAULT_START_NODE_ID = 1;

type ViewState = "search" | "detail" | "route";

export function App() {
  const { t, toggleLang } = useI18n();

  const [view, setView] = useState<ViewState>("search");
  const [selectedItem, setSelectedItem] = useState<SearchResultItem | null>(
    null,
  );
  const [routeData, setRouteData] = useState<RouteResponse | null>(null);
  const [mobileOpen, setMobileOpen] = useState(true);

  const routeMutation = useRoute();

  // Fetch building/facility GeoJSON for map data layers
  const { data: buildingsGeoJSON } = useBuildingsGeoJSON();
  const { data: facilitiesGeoJSON } = useFacilitiesGeoJSON();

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
      try {
        const result = await routeMutation.mutateAsync({
          startNodeId: DEFAULT_START_NODE_ID,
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
    [routeMutation],
  );

  const handleClearRoute = useCallback(() => {
    setRouteData(null);
    setView(selectedItem ? "detail" : "search");
    setMobileOpen(true);
  }, [selectedItem]);

  /** Handle building marker click on map — transition to detail view. */
  const handleBuildingMapClick = useCallback(
    (buildingId: number) => {
      const item: SearchResultItem = {
        entity_type: "building",
        entity_id: buildingId,
        label:
          buildingsGeoJSON?.features.find(
            (f) => f.properties?.id === buildingId,
          )?.properties?.name ?? `Building ${buildingId}`,
        label_secondary:
          buildingsGeoJSON?.features.find(
            (f) => f.properties?.id === buildingId,
          )?.properties?.name_en ?? null,
        building_name: null,
        floor_level: null,
        node_id: null,
        score: 1,
      };
      setSelectedItem(item);
      setView("detail");
      setMobileOpen(true);
    },
    [buildingsGeoJSON],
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
        label:
          feat?.properties?.label_en ??
          feat?.properties?.display_name ??
          `Facility ${facilityId}`,
        label_secondary: feat?.properties?.label_vi ?? null,
        building_name: null,
        floor_level: null,
        node_id: feat?.properties?.node_id ?? null,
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
          route={routeData}
          selectedCoord={selectedCoord()}
          buildingsGeoJSON={buildingsGeoJSON}
          facilitiesGeoJSON={facilitiesGeoJSON}
          onBuildingClick={handleBuildingMapClick}
          onFacilityClick={handleFacilityMapClick}
        />
      </div>
    </div>
  );
}
