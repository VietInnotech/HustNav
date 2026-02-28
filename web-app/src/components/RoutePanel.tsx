/**
 * RoutePanel — displays computed route with segmented steps.
 *
 * Implements FR-03 route output and FR-04 floor transition display.
 */

import type { RouteResponse } from "../api";
import { useI18n } from "../i18n";

interface RoutePanelProps {
  route: RouteResponse;
  onClear: () => void;
}

export function RoutePanel({ route, onClear }: RoutePanelProps) {
  const { t } = useI18n();

  return (
    <div className="route-panel">
      <div className="route-summary">
        <div>
          <div className="route-distance">
            {formatDistance(route.total_distance)}
          </div>
          <div
            style={{ fontSize: "0.8rem", color: "var(--color-text-secondary)" }}
          >
            {route.segments.length} {t("route.steps").toLowerCase()} ·{" "}
            {route.node_count} nodes
          </div>
        </div>
        <button className="route-clear-btn" onClick={onClear}>
          {t("route.clear")}
        </button>
      </div>

      <div className="route-segments">
        {route.segments.map((seg, idx) => (
          <div key={idx} className={`route-segment ${seg.segment_type}`}>
            <div className="segment-header">
              <span className={`segment-type ${seg.segment_type}`}>
                {seg.segment_type === "outdoor"
                  ? t("route.outdoor")
                  : t("route.indoor")}
              </span>
              <span className="segment-distance">
                {formatDistance(seg.distance)}
              </span>
            </div>
            <div className="segment-detail">
              {seg.segment_type === "indoor" && seg.floor_level != null && (
                <span>
                  {t("route.floor")} {seg.floor_level}
                </span>
              )}
              {seg.nodes.length > 0 && <span> · {seg.nodes.length} nodes</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function formatDistance(weight: number): string {
  // Weights may be in meters or abstract units.
  // Display as meters for now; adapt when units are clarified.
  if (weight < 1000) {
    return `${Math.round(weight)} m`;
  }
  return `${(weight / 1000).toFixed(1)} km`;
}
