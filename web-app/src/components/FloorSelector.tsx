/**
 * FloorSelector component.
 *
 * Displays floor level buttons for a selected building.
 * Clicking a floor loads that floor's GeoJSON overlay onto the map.
 */

import { useCallback } from "react";
import type { FloorSummary } from "../api";
import { useI18n } from "../i18n";

interface FloorSelectorProps {
  /** Available floors for the building, sorted by level. */
  floors: FloorSummary[];
  /** Currently selected floor level, or null for no floor selected. */
  activeFloor: number | null;
  /** Called when user selects a floor. */
  onFloorChange: (floorId: number, level: number) => void;
}

export function FloorSelector({
  floors,
  activeFloor,
  onFloorChange,
}: FloorSelectorProps) {
  const { t } = useI18n();
  const handleClick = useCallback(
    (floor: FloorSummary) => {
      onFloorChange(floor.id, floor.level);
    },
    [onFloorChange],
  );

  if (floors.length === 0) return null;

  return (
    <div className="floor-selector">
      <span className="floor-selector-label">{t("route.floor")}</span>
      <div className="floor-selector-buttons">
        {floors
          .slice()
          .sort((a, b) => b.level - a.level)
          .map((floor) => (
            <button
              key={floor.id}
              className={`floor-btn ${activeFloor === floor.level ? "active" : ""}`}
              onClick={() => handleClick(floor)}
              aria-label={`${t("route.floor")} ${floor.level}`}
              aria-pressed={activeFloor === floor.level}
            >
              {floor.level}
            </button>
          ))}
      </div>
    </div>
  );
}
