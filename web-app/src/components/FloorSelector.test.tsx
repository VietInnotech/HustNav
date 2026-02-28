/**
 * FloorSelector component tests.
 *
 * Tests button rendering, active state, sort order, and click handlers.
 */

import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { FloorSummary } from "../api";
import { FloorSelector } from "./FloorSelector";
import { renderWithProviders } from "../test-utils";

afterEach(cleanup);

const FLOORS: FloorSummary[] = [
  { id: 1, level: 1, map_asset_path: null },
  { id: 2, level: 2, map_asset_path: null },
  { id: 3, level: 3, map_asset_path: null },
];

describe("FloorSelector", () => {
  it("renders a button for each floor", () => {
    renderWithProviders(
      <FloorSelector
        floors={FLOORS}
        activeFloor={null}
        onFloorChange={vi.fn()}
      />,
    );
    expect(screen.getByText("1")).toBeDefined();
    expect(screen.getByText("2")).toBeDefined();
    expect(screen.getByText("3")).toBeDefined();
  });

  it("renders nothing when floors array is empty", () => {
    const { container } = renderWithProviders(
      <FloorSelector
        floors={[]}
        activeFloor={null}
        onFloorChange={vi.fn()}
      />,
    );
    expect(container.innerHTML).toBe("");
  });

  it("marks active floor button with active class", () => {
    renderWithProviders(
      <FloorSelector
        floors={FLOORS}
        activeFloor={2}
        onFloorChange={vi.fn()}
      />,
    );
    const btn2 = screen.getByLabelText("Floor 2");
    expect(btn2.className).toContain("active");
  });

  it("sets aria-pressed on the active floor button", () => {
    renderWithProviders(
      <FloorSelector
        floors={FLOORS}
        activeFloor={2}
        onFloorChange={vi.fn()}
      />,
    );
    const btn2 = screen.getByLabelText("Floor 2");
    expect(btn2.getAttribute("aria-pressed")).toBe("true");

    const btn1 = screen.getByLabelText("Floor 1");
    expect(btn1.getAttribute("aria-pressed")).toBe("false");
  });

  it("calls onFloorChange with floor id and level on click", () => {
    const onChange = vi.fn();
    renderWithProviders(
      <FloorSelector
        floors={FLOORS}
        activeFloor={null}
        onFloorChange={onChange}
      />,
    );
    const btn2 = screen.getByLabelText("Floor 2");
    fireEvent.click(btn2);
    expect(onChange).toHaveBeenCalledWith(2, 2);
  });

  it("sorts floors descending (highest first)", () => {
    const { container } = renderWithProviders(
      <FloorSelector
        floors={FLOORS}
        activeFloor={null}
        onFloorChange={vi.fn()}
      />,
    );
    const buttons = container.querySelectorAll(".floor-btn");
    const labels = Array.from(buttons).map((b) => b.textContent);
    expect(labels).toEqual(["3", "2", "1"]);
  });
});
