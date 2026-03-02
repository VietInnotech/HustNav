import { expect, test } from "@playwright/test";

test("search -> select -> route -> floor switch flow", async ({ page }) => {
  await page.route("**/api/v1/nodes/nearest**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        node_id: 1,
        graph_type: "outdoor",
        distance_m: 4.2,
        x: 105.8431,
        y: 21.0045,
      }),
    });
  });

  await page.route("**/api/v1/buildings/geojson", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            geometry: { type: "Point", coordinates: [105.8432, 21.0046] },
            properties: {
              id: 11,
              name: "C1",
              code: "C1",
              name_vi: "Tòa C1",
              name_en: "C1 Building",
              display_name: "Tòa C1",
              type: "academic",
              total_floor: 2,
              entrance_node_id: 9,
            },
          },
        ],
      }),
    });
  });

  await page.route("**/api/v1/facilities/geojson", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ type: "FeatureCollection", features: [] }),
    });
  });

  await page.route("**/api/v1/search**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        query: "C1",
        total: 1,
        results: [
          {
            entity_type: "building",
            entity_id: 11,
            building_id: 11,
            label: "Tòa C1",
            label_secondary: "C1 Building",
            building_name: "C1",
            floor_level: null,
            node_id: 9,
            routable: true,
            routing_reason: null,
            score: 100,
          },
        ],
      }),
    });
  });

  await page.route("**/api/v1/buildings/11", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: 11,
        name: "C1",
        code: "C1",
        display_name: "Tòa C1",
        name_vi: "Tòa C1",
        name_en: "C1 Building",
        type: "academic",
        coordinate_lat: 21.0046,
        coordinate_lon: 105.8432,
        total_floor: 2,
        floors: [
          {
            id: 101,
            level: 1,
            map_asset_path: "/floor-assets/building_11/floor_1.svg",
            overlay_min_lon: 105.8429,
            overlay_min_lat: 21.0043,
            overlay_max_lon: 105.8435,
            overlay_max_lat: 21.0049,
          },
          {
            id: 102,
            level: 2,
            map_asset_path: "/floor-assets/building_11/floor_2.svg",
            overlay_min_lon: 105.8429,
            overlay_min_lat: 21.0043,
            overlay_max_lon: 105.8435,
            overlay_max_lat: 21.0049,
          },
        ],
      }),
    });
  });

  await page.route("**/api/v1/route", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        start_node_id: 1,
        end_node_id: 9,
        total_distance: 143.2,
        node_count: 3,
        segments: [
          {
            segment_type: "outdoor",
            building_id: null,
            floor_id: null,
            floor_level: null,
            distance: 120,
            nodes: [
              { node_id: 1, x: 105.8431, y: 21.0045, graph_type: "outdoor", label: null, floor_id: null, building_id: null },
              { node_id: 2, x: 105.84315, y: 21.00455, graph_type: "outdoor", label: null, floor_id: null, building_id: null },
            ],
          },
          {
            segment_type: "indoor",
            building_id: 11,
            floor_id: 101,
            floor_level: 1,
            distance: 23.2,
            nodes: [
              { node_id: 2, x: 105.84315, y: 21.00455, graph_type: "entrance", label: null, floor_id: null, building_id: 11 },
              { node_id: 9, x: 105.8432, y: 21.0046, graph_type: "room", label: null, floor_id: 101, building_id: 11 },
            ],
          },
        ],
      }),
    });
  });

  await page.goto("/");

  const searchInput = page.getByPlaceholder("Tìm phòng, tòa nhà, cơ sở…");
  await searchInput.fill("C1");

  await page.getByText("Tòa C1").first().click();

  await expect(page.getByText("Đi đến đây")).toBeVisible();
  await page.getByText("Đi đến đây").click();

  await expect(page.getByText(/Ngoài trời|Outdoor/)).toBeVisible();

  await page.getByRole("button", { name: /Tầng 2/ }).click();
  await expect(page.getByRole("button", { name: /Tầng 2/ })).toBeVisible();
});
