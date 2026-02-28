# Mapping Stack Standard

This document defines the standardized mapping stack for HustNav PoC v2.

## Goals

- Keep map authoring source-agnostic.
- Preserve deterministic offline dataset builds.
- Use standards where practical for interoperability and maintainability.
- Keep self-hosted, local-first operability.

## Adopted Standards

1. `GeoJSON` for canonical exchange payloads (`MapBundle v1`).
2. `JSON Schema (draft 2020-12)` for source contract validation.
3. `PMTiles v3` for packaged tile artifact distribution.
4. `MVT` payloads gzip-compressed inside PMTiles archives.
5. Simple Indoor Tagging-style semantics in source properties (`level`, `indoor`, `building`, `ref`).
6. `WGS-84` coordinates for graph and map entity geometry.

## Standardized Pipeline

1. **Source Validation**
   - Validate `MapBundle v1` against contract schemas.
2. **Import Activation**
   - Adapter converts source -> staging -> transactional full rebuild of canonical DB entities.
3. **Graph Generation**
   - Primary path: extract outdoor network from vector tiles.
   - Fallback path: build outdoor network from imported pathway seed when tiles are unavailable.
4. **Graph Validation**
   - Run structural and reachability checks before export/publish.
5. **Asset Packaging**
   - Package campus vector tiles to PMTiles (`data/maps/<version>/campus.pmtiles`).
   - Generate artifact metadata (`data/maps/<version>/artifacts.json`).
6. **Dataset Export**
   - Export versioned dataset bundle with checksum.
   - Include source and artifacts metadata in manifest when available.
7. **Bundle Export (for editing)**
   - `make map-export-bundle EXPORT_DIR=data/bundles/<name>`
   - Reconstructs a full `MapBundle v1` directory from DB + graph seed.
   - Output is QGIS-editable; re-import via `map-build BUNDLE=...`.
8. **Publish**
   - Validate candidate dataset.
   - Atomic symlink swap to `data/datasets/current`.
   - Retain `last-known-good` rollback pointer.

## Current Stack Components

- Authoring/Input: QGIS-compatible GeoJSON bundle (`MapBundle v1`) and hustmap adapter.
- Editing: Export DB→MapBundle (`export_mapbundle.py`), edit in QGIS, re-import via pipeline.
- Storage: PostgreSQL 16 + PostGIS 3.4 (`geom` + GIST indexes) + `pg_trgm`.
- Processing: Python scripts + SQLAlchemy/Alembic pipeline.
- Rendering targets: MapLibre clients (Android + web).

## Basemap Architecture

HustNav uses an **all-vector** basemap approach with three map layers:

### Layer Model

| Layer             | Source                | Zoom      | Format        | Purpose                           |
| ----------------- | --------------------- | --------- | ------------- | --------------------------------- |
| 1. World basemap  | Protomaps OSM extract | z0–15     | PMTiles (MVT) | Street context, terrain, labels   |
| 2. Campus overlay | hustmap campus tiles  | z16–18    | PMTiles (MVT) | Buildings, paths, campus POI      |
| 3. Floor detail   | Backend API           | on-demand | GeoJSON       | Per-floor rooms, hallways, routes |

### Protomaps Basemap

- Source data: OpenStreetMap (ODbL licensed).
- Format: PMTiles v3 archive containing MVT vector tiles.
- Extract scope: HUST campus bounding box (~10-20 MB).
- Extract tool: `pmtiles extract` from planet/region file.
- Stored at: `data/maps/basemap.pmtiles`.
- Styling: `@protomaps/basemaps` npm package — provides pre-built MapLibre style layers.
  - Flavor options: `light`, `dark`, `white`, `grayscale`, `black`.
  - Bilingual labels via `lang` option (e.g., `labelLang: "vi"`).

### Self-Hosted Assets

- **Font PBFs**: Noto Sans glyphs from `protomaps/basemaps-assets`, served from `web-app/public/fonts/`.
- **Sprite sheets**: Per-flavor sprites from `protomaps/basemaps-assets`, served from `web-app/public/sprites/`.
- No external CDN or tile server dependency at runtime.

### PMTiles Protocol (Client-Side)

- The `pmtiles` JS library registers a custom MapLibre protocol (`pmtiles://`).
- Tile requests are translated to HTTP Range Requests against static `.pmtiles` files.
- Files can be served from any static HTTP server (nginx, S3, local dev server).
- Zero tile-server infrastructure required.

### Floor GeoJSON Overlay

- Floor geometry (rooms, hallways, furniture) fetched from `GET /api/v1/floors/{id}/geojson`.
- Route segments projected onto selected floor added as transient GeoJSON source.
- Floor switcher component controls visibility of per-floor layers.

### References

- Protomaps basemaps: <https://docs.protomaps.com/basemaps/>
- `@protomaps/basemaps` package: <https://www.npmjs.com/package/@protomaps/basemaps>
- PMTiles extract guide: <https://docs.protomaps.com/pmtiles/cli>

## Operational Defaults

- Tile-first graph extraction; seed fallback only when tile network is empty.
- Graph seed files are written only after successful DB activation commit.
- PMTiles and dataset versions are output in version-scoped directories.

## References

- PMTiles repository: <https://github.com/protomaps/PMTiles>
- PMTiles concepts/docs: <https://docs.protomaps.com/pmtiles/>
- PostGIS manual (geometry + MVT): <https://postgis.net/docs/manual-3.4/postgis-en.html>
- GeoJSON RFC 7946: <https://datatracker.ietf.org/doc/html/rfc7946>
- JSON Schema draft 2020-12: <https://json-schema.org/draft/2020-12>
- OSM Simple Indoor Tagging: <https://wiki.openstreetmap.org/wiki/Simple_Indoor_Tagging>
- MapLibre Style Spec: <https://maplibre.org/maplibre-style-spec/>
