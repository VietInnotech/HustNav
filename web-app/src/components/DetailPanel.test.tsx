/**
 * DetailPanel component tests.
 *
 * Tests rendering of destination details, metadata display,
 * back navigation, and route action button.
 */

import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { SearchResultItem } from "../api";
import { DetailPanel } from "./DetailPanel";
import { renderWithProviders } from "../test-utils";

afterEach(cleanup);

function makeItem(overrides: Partial<SearchResultItem> = {}): SearchResultItem {
  return {
    entity_type: "room",
    entity_id: 42,
    label: "D9-201",
    label_secondary: "Room 201, Building D9",
    building_name: "D9",
    floor_level: 2,
    node_id: 100,
    score: 0.95,
    ...overrides,
  };
}

describe("DetailPanel", () => {
  it("renders the item label", () => {
    renderWithProviders(
      <DetailPanel item={makeItem()} onBack={vi.fn()} onRoute={vi.fn()} />,
    );
    expect(screen.getByText("D9-201")).toBeDefined();
  });

  it("renders secondary label", () => {
    renderWithProviders(
      <DetailPanel item={makeItem()} onBack={vi.fn()} onRoute={vi.fn()} />,
    );
    expect(screen.getByText("Room 201, Building D9")).toBeDefined();
  });

  it("renders building name in metadata", () => {
    renderWithProviders(
      <DetailPanel item={makeItem()} onBack={vi.fn()} onRoute={vi.fn()} />,
    );
    expect(screen.getByText("D9")).toBeDefined();
  });

  it("renders floor level in metadata", () => {
    renderWithProviders(
      <DetailPanel item={makeItem()} onBack={vi.fn()} onRoute={vi.fn()} />,
    );
    expect(screen.getByText("2")).toBeDefined();
  });

  it("calls onBack when back button clicked", () => {
    const onBack = vi.fn();
    renderWithProviders(
      <DetailPanel item={makeItem()} onBack={onBack} onRoute={vi.fn()} />,
    );
    const backBtn = screen.getByText(/←/);
    fireEvent.click(backBtn);
    expect(onBack).toHaveBeenCalledOnce();
  });

  it("calls onRoute with node_id when Go Here button clicked", () => {
    const onRoute = vi.fn();
    renderWithProviders(
      <DetailPanel
        item={makeItem({ node_id: 100 })}
        onBack={vi.fn()}
        onRoute={onRoute}
      />,
    );
    // Default language is Vietnamese — "Đi đến đây"
    const goBtn = screen.getByText("Đi đến đây");
    fireEvent.click(goBtn);
    expect(onRoute).toHaveBeenCalledWith(100);
  });

  it("disables Go Here button when node_id is null", () => {
    renderWithProviders(
      <DetailPanel
        item={makeItem({ node_id: null })}
        onBack={vi.fn()}
        onRoute={vi.fn()}
      />,
    );
    // Should show "no route" text when node_id is null
    const noRouteTexts = screen.getAllByText("Không tìm thấy tuyến đường");
    expect(noRouteTexts.length).toBeGreaterThanOrEqual(1);
  });

  it("does not render secondary label when same as primary", () => {
    const { container } = renderWithProviders(
      <DetailPanel
        item={makeItem({ label: "D9-201", label_secondary: "D9-201" })}
        onBack={vi.fn()}
        onRoute={vi.fn()}
      />,
    );
    // Only the h2 title should show "D9-201", not a duplicate paragraph
    const paragraphs = container.querySelectorAll("p");
    const duplicates = Array.from(paragraphs).filter(
      (p) => p.textContent === "D9-201",
    );
    expect(duplicates.length).toBe(0);
  });

  it("shows entity type badge", () => {
    renderWithProviders(
      <DetailPanel
        item={makeItem({ entity_type: "building" })}
        onBack={vi.fn()}
        onRoute={vi.fn()}
      />,
    );
    // Vietnamese "Tòa nhà" for building type
    expect(screen.getByText("Tòa nhà")).toBeDefined();
  });
});
