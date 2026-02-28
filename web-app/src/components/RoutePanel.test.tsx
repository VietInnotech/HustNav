/**
 * RoutePanel component tests.
 *
 * Tests route summary rendering, segment display, distance formatting,
 * and clear action.
 */

import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { RouteResponse } from "../api";
import { RoutePanel } from "./RoutePanel";
import { renderWithProviders } from "../test-utils";

afterEach(cleanup);

function makeRoute(overrides: Partial<RouteResponse> = {}): RouteResponse {
  return {
    start_node_id: 1,
    end_node_id: 4,
    total_distance: 450,
    node_count: 12,
    segments: [
      {
        segment_type: "outdoor",
        distance: 200,
        floor_level: null,
        building_id: null,
        floor_id: null,
        nodes: [
          { node_id: 1, x: 105.84, y: 21.0, graph_type: "outdoor", label: null, floor_id: null, building_id: null },
          { node_id: 2, x: 105.841, y: 21.001, graph_type: "outdoor", label: null, floor_id: null, building_id: null },
        ],
      },
      {
        segment_type: "indoor",
        distance: 250,
        floor_level: 2,
        building_id: 1,
        floor_id: 10,
        nodes: [
          { node_id: 3, x: 105.841, y: 21.001, graph_type: "indoor", label: null, floor_id: 10, building_id: 1 },
          { node_id: 4, x: 105.842, y: 21.002, graph_type: "indoor", label: null, floor_id: 10, building_id: 1 },
        ],
      },
    ],
    ...overrides,
  };
}

describe("RoutePanel", () => {
  it("renders total distance in meters", () => {
    renderWithProviders(
      <RoutePanel route={makeRoute()} onClear={vi.fn()} />,
    );
    expect(screen.getByText("450 m")).toBeDefined();
  });

  it("renders distance in km when >= 1000", () => {
    renderWithProviders(
      <RoutePanel
        route={makeRoute({ total_distance: 1500 })}
        onClear={vi.fn()}
      />,
    );
    expect(screen.getByText("1.5 km")).toBeDefined();
  });

  it("renders segment count and node count", () => {
    renderWithProviders(
      <RoutePanel route={makeRoute()} onClear={vi.fn()} />,
    );
    // "2 các bước · 12 nodes" (Vietnamese default)
    const summary = screen.getByText(/12 nodes/);
    expect(summary).toBeDefined();
  });

  it("renders outdoor and indoor segment labels", () => {
    renderWithProviders(
      <RoutePanel route={makeRoute()} onClear={vi.fn()} />,
    );
    expect(screen.getByText("Ngoài trời")).toBeDefined(); // outdoor in Vietnamese
    expect(screen.getByText("Trong nhà")).toBeDefined(); // indoor in Vietnamese
  });

  it("renders floor level for indoor segments", () => {
    renderWithProviders(
      <RoutePanel route={makeRoute()} onClear={vi.fn()} />,
    );
    // "Tầng 2" for floor 2
    expect(screen.getByText(/Tầng/)).toBeDefined();
  });

  it("calls onClear when clear button clicked", () => {
    const onClear = vi.fn();
    renderWithProviders(
      <RoutePanel route={makeRoute()} onClear={onClear} />,
    );
    const clearBtn = screen.getByText("Xóa"); // Vietnamese "Clear"
    fireEvent.click(clearBtn);
    expect(onClear).toHaveBeenCalledOnce();
  });

  it("renders per-segment distances", () => {
    renderWithProviders(
      <RoutePanel route={makeRoute()} onClear={vi.fn()} />,
    );
    expect(screen.getByText("200 m")).toBeDefined();
    expect(screen.getByText("250 m")).toBeDefined();
  });
});
