/**
 * Map style builder for HustNav.
 *
 * Assembles a complete MapLibre StyleSpecification with:
 *   1. Protomaps OSM basemap layers (z0-15) — via @protomaps/basemaps
 *   2. Campus overlay layers (z16-18) — ported from hustmap style
 *
 * The style uses PMTiles protocol URLs (`pmtiles://`) for both sources.
 */

import { LIGHT, layers as basemapLayers } from "@protomaps/basemaps";
import type { StyleSpecification } from "maplibre-gl";

import { BASEMAP_URL, CAMPUS_TILES_URL, SOURCE } from "./config";

/**
 * Build the full map style.
 *
 * @param lang - Label language for basemap ("vi" | "en")
 */
export function buildMapStyle(lang: "vi" | "en" = "vi"): StyleSpecification {
  // 1. Protomaps basemap layers — world context z0-15
  const baseLayers = basemapLayers(SOURCE.BASEMAP, LIGHT, { lang });

  // 2. Campus overlay layers — z16-18 detail from hustmap tiles
  const campusLayers = buildCampusLayers();

  return {
    version: 8,
    name: "HustNav Campus",
    glyphs:
      "https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf",
    sprite: "https://protomaps.github.io/basemaps-assets/sprites/v4/light",
    sources: {
      [SOURCE.BASEMAP]: {
        type: "vector",
        url: `pmtiles://${BASEMAP_URL}`,
        attribution:
          '© <a href="https://openstreetmap.org/copyright">OpenStreetMap</a>',
      },
      [SOURCE.CAMPUS]: {
        type: "vector",
        url: `pmtiles://${CAMPUS_TILES_URL}`,
        minzoom: 16,
        maxzoom: 18,
      },
    },
    layers: [
      // Basemap fills, roads, labels …
      ...baseLayers,
      // Campus-specific overlays on top
      ...campusLayers,
    ],
  } satisfies StyleSpecification;
}

// ─── Campus Layers ported from hustmap style_en.json ───────────

type Layer = StyleSpecification["layers"][number];

function campusFill(
  id: string,
  filter: unknown[] | undefined,
  color: string,
  opts?: { opacity?: number; sourceLayer?: string },
): Layer {
  return {
    id: `campus-${id}`,
    type: "fill",
    source: SOURCE.CAMPUS,
    "source-layer": opts?.sourceLayer ?? "multipolygons",
    minzoom: 16,
    ...(filter ? { filter } : {}),
    paint: {
      "fill-color": color,
      "fill-outline-color": "#231f1f",
      ...(opts?.opacity != null ? { "fill-opacity": opts.opacity } : {}),
    },
  } as Layer;
}

function campusLine(
  id: string,
  filter: unknown[] | undefined,
  color: string,
  width: number,
  opts?: { sourceLayer?: string; dasharray?: number[] },
): Layer {
  return {
    id: `campus-${id}`,
    type: "line",
    source: SOURCE.CAMPUS,
    "source-layer": opts?.sourceLayer ?? "lines",
    minzoom: 16,
    ...(filter ? { filter } : {}),
    paint: {
      "line-color": color,
      "line-width": width,
      ...(opts?.dasharray ? { "line-dasharray": opts.dasharray } : {}),
    },
  } as Layer;
}

function campusSymbol(
  id: string,
  filter: unknown[] | undefined,
  opts: {
    textField: unknown;
    textSize?: number;
    textColor?: string;
    haloColor?: string;
    haloWidth?: number;
    sourceLayer?: string;
  },
): Layer {
  return {
    id: `campus-${id}`,
    type: "symbol",
    source: SOURCE.CAMPUS,
    "source-layer": opts.sourceLayer ?? "points",
    minzoom: 16,
    ...(filter ? { filter } : {}),
    layout: {
      "text-field": opts.textField,
      "text-size": opts.textSize ?? 12,
      "text-anchor": "center",
      "text-max-width": 8,
      "text-allow-overlap": false,
    },
    paint: {
      "text-color": opts.textColor ?? "#1b3855",
      "text-halo-color": opts.haloColor ?? "#ffffff",
      "text-halo-width": opts.haloWidth ?? 1.5,
    },
  } as Layer;
}

/**
 * Build campus-specific overlay layers ported from hustmap style.
 *
 * Source layers in campus PMTiles: multipolygons, lines, multilines, points.
 */
function buildCampusLayers(): Layer[] {
  return [
    // ── Fill layers (multipolygons) ──

    // Campus base area
    campusFill(
      "basearea",
      ["match", ["get", "name"], ["Đại học Bách khoa Hà Nội"], true, false],
      "#f3e9d2",
    ),

    // Car parking
    campusFill(
      "carpark",
      ["match", ["get", "types"], ["uni_car_parking"], true, false],
      "#c6dabf",
    ),

    // Motorbike parking
    campusFill(
      "motorpark",
      ["match", ["get", "types"], ["uni_motor_parking"], true, false],
      "#c6dabf",
    ),

    // Other buildings
    campusFill(
      "other-building",
      [
        "all",
        ["match", ["get", "types"], ["uni_other_building"], true, false],
        ["match", ["get", "sport"], ["basketball"], false, true],
      ],
      "#43576b",
    ),

    // University buildings (main)
    campusFill(
      "uni-building",
      [
        "match",
        ["get", "types"],
        ["uni_building", "DEMO uni_building"],
        true,
        false,
      ],
      "#1b3855",
    ),

    // Dormitories
    campusFill(
      "dorm",
      ["match", ["get", "building"], ["dormitory"], true, false],
      "#43576b",
    ),

    // Sports — soccer
    campusFill(
      "soccer",
      ["match", ["get", "sport"], ["soccer"], true, false],
      "#33a02c",
    ),

    // Sports — basketball
    campusFill(
      "basketball",
      ["match", ["get", "sport"], ["basketball"], true, false],
      "#f3a353",
    ),

    // Pedestrian areas
    campusFill(
      "pedestrian",
      [
        "match",
        ["get", "other_tags"],
        [
          '"highway"=>"pedestrian","surface"=>"concrete"',
          '"highway"=>"pedestrian","surface"=>"paving_stones"',
          '"highway"=>"pedestrian"',
        ],
        true,
        false,
      ],
      "#88d498",
    ),

    // Grass / green areas
    campusFill(
      "grass",
      ["match", ["get", "landuse"], ["grass"], true, false],
      "#1a936f",
    ),

    // Water bodies
    campusFill(
      "water",
      ["match", ["get", "natural"], ["water"], true, false],
      "#63b2ee",
    ),

    // ── Line layers ──

    // Primary roads
    campusLine(
      "primary",
      ["match", ["get", "highway"], ["primary", "primary_link"], true, false],
      "#fbb03b",
      3,
    ),

    // Secondary roads
    campusLine(
      "secondary",
      ["match", ["get", "highway"], ["secondary"], true, false],
      "#fc9272",
      2,
    ),

    // Footways / paths
    campusLine(
      "footway",
      [
        "match",
        ["get", "highway"],
        ["footway", "path", "service", "steps"],
        true,
        false,
      ],
      "#999999",
      1,
      { dasharray: [2, 2] },
    ),

    // ── Symbol layers ──

    // Building names (use bilingual name_eng / name based on map lang)
    campusSymbol("building-label", undefined, {
      textField: ["coalesce", ["get", "name_eng"], ["get", "name"]],
      textSize: 13,
      textColor: "#ffffff",
      haloColor: "#1b3855",
      haloWidth: 2,
      sourceLayer: "multipolygons",
    }),

    // Point labels (parking, gates, etc.)
    campusSymbol("point-label", undefined, {
      textField: ["coalesce", ["get", "name_eng"], ["get", "name"]],
      textSize: 11,
      textColor: "#333333",
      haloColor: "#ffffff",
      haloWidth: 1,
      sourceLayer: "points",
    }),
  ];
}
