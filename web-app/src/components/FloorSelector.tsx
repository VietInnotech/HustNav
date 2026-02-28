/**
 * FloorSelector component.
 *
 * Displays floor level buttons for a selected building.
 * Clicking a floor loads that floor's GeoJSON overlay onto the map.
 */

import { useCallback } from "react";
import type { FloorSummary } from "../api";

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
  const handleClick = useCallback(
    (floor: FloorSummary) => {
      onFloorChange(floor.id, floor.level);
    },
    [onFloorChange],
  );

  if (floors.length === 0) return null;

  return (
    <div className="floor-selector">
      <span className="floor-selector-label">Floor</span>
      <div className="floor-selector-buttons">
        {floors
          .slice()
          .sort((a, b) => b.level - a.level)
          .map((floor) => (
            <button
              key={floor.id}
              className={`floor-btn ${activeFloor === floor.level ? "active" : ""}`}
              onClick={() => handleClick(floor)}
              aria-label={`Floor ${floor.level}`}
              aria-pressed={activeFloor === floor.level}
            >
              {floor.level}
            </button>
          ))}
      </div>
    </div>
  );
}
