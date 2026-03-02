/**
 * DetailPanel — shows destination details and "Go here" action.
 *
 * Implements FR-02 (Destination Resolution) + FR-09 destination detail.
 */

import type { SearchResultItem } from "../api";
import { useBuilding } from "../hooks/useApi";
import { useI18n } from "../i18n";

interface DetailPanelProps {
  item: SearchResultItem;
  onBack: () => void;
  onRoute: (nodeId: number) => void;
}

export function DetailPanel({ item, onBack, onRoute }: DetailPanelProps) {
  const { t, lang } = useI18n();
  const buildingQuery = useBuilding(
    item.entity_type === "building" ? item.entity_id : null,
  );

  const building = buildingQuery.data;

  return (
    <div className="detail-panel">
      <div className="detail-header">
        <button className="detail-back" onClick={onBack}>
          ← {t("search.placeholder").split(",")[0]}
        </button>
        <span className={`result-type-badge ${item.entity_type}`}>
          {t(`search.${item.entity_type}` as Parameters<typeof t>[0])}
        </span>
      </div>

      <h2 className="detail-title">{item.label}</h2>
      {item.label_secondary && item.label_secondary !== item.label && (
        <p style={{ color: "var(--color-text-secondary)", marginBottom: 12 }}>
          {item.label_secondary}
        </p>
      )}

      <div className="detail-meta">
        {item.building_name && (
          <div className="detail-meta-row">
            <span className="detail-meta-label">{t("detail.building")}:</span>
            <span>{item.building_name}</span>
          </div>
        )}
        {item.floor_level != null && (
          <div className="detail-meta-row">
            <span className="detail-meta-label">{t("route.floor")}:</span>
            <span>{item.floor_level}</span>
          </div>
        )}
        {building && building.floors.length > 0 && (
          <div className="detail-meta-row">
            <span className="detail-meta-label">{t("detail.floors")}:</span>
            <span>{building.floors.map((f) => `F${f.level}`).join(", ")}</span>
          </div>
        )}
      </div>

      <button
        className="detail-action"
        disabled={!item.node_id || item.routable === false}
        onClick={() => item.node_id && onRoute(item.node_id)}
      >
        {item.node_id && item.routable !== false
          ? t("detail.go_here")
          : t("route.no_route")}
      </button>

      {(!item.node_id || item.routable === false) && (
        <p
          style={{
            marginTop: 8,
            fontSize: "0.8rem",
            color: "var(--color-text-secondary)",
            textAlign: "center",
          }}
        >
          {item.routing_reason ?? t("route.no_route")}
        </p>
      )}
    </div>
  );
}
