# QGIS → PostGIS Spatial Editing Guide

This guide explains how to connect QGIS to the HustNav PostGIS database and
edit spatial entities (nodes, edges, building geometries).

> **AGENTS.md rule**: Spatial data editing uses QGIS + PostGIS — no custom CRUD
> forms are built for spatial entities.

---

## 1. Prerequisites

- QGIS 3.34+ (LTR recommended): [download](https://qgis.org/download/)
- PostgreSQL + PostGIS running (via `make db-up` or Docker Compose stack)
- Database migrated (`make db-migrate`)

---

## 2. Connect QGIS to PostGIS

1. Open QGIS → **Browser** panel → right-click **PostgreSQL** → **New Connection…**
2. Fill in the connection details:

| Field | Dev (local) | PoC (Docker) |
|---|---|---|
| Name | `HustNav Dev` | `HustNav PoC` |
| Host | `localhost` | `localhost` or Docker host IP |
| Port | `5432` | `5432` |
| Database | `hustnav` | `hustnav` |
| Username | `hustnav` | `hustnav` |
| Password | `hustnav-dev` | from `.env` (`POSTGRES_PASSWORD`) |

3. Click **Test Connection** to verify, then **OK**.
4. Expand the connection in Browser → `public` schema → you will see the tables.

---

## 3. Layer Setup

### Editable layers (admin spatial editing)

| Table | Geometry column | Geometry type | Use |
|---|---|---|---|
| `graph_nodes` | `geom` | Point (SRID 4326) | Navigation graph nodes |
| `graph_edges` | (no geom — join via nodes) | — | Edge weight/connectivity |
| `buildings` | `geom` | MultiPolygon (SRID 4326) | Building footprints |
| `facilities` | `geom` | Point (SRID 4326) | Facility locations |

### Read-only reference layers

| Table | Use |
|---|---|
| `rooms` | Room metadata (no geometry — linked via `node_id`) |
| `floors` | Floor metadata (linked to buildings) |
| `data_versions` | Dataset version history |

### Adding a layer

1. In Browser, expand **PostgreSQL → HustNav Dev → public**.
2. Double-click the table (e.g., `graph_nodes`) to add it as a layer.
3. QGIS auto-detects the geometry column and SRID.

---

## 4. Editing Workflow

### Edit graph nodes

1. Select the `graph_nodes` layer in the Layers panel.
2. Click **Toggle Editing** (pencil icon) or press `Ctrl+E`.
3. Use the tools:
   - **Add Point Feature** to create a new node (fill `graph_type`, `label`, `x`, `y`, `floor_id`, `building_id`).
   - **Move Feature(s)** to reposition a node — coordinates update automatically.
   - **Identify Features** (click) to inspect attributes and edit in the form.
4. Click **Save Layer Edits** (`Ctrl+S`) to write changes back to PostGIS immediately.

### Edit graph edges

Edges do not have geometry — they are defined by `from_node_id`/`to_node_id` references.

1. Add `graph_edges` as a non-spatial table: **Layer → Add Layer → Add PostGIS Layers…** and select `graph_edges` (it will appear as a table without geometry).
2. Open the attribute table → toggle editing → add/edit rows.
3. Set `from_node_id`, `to_node_id`, `weight`, and `bidirectional`.
4. Save.

**Tip**: To visualize edges, create a virtual layer with a join:

```sql
SELECT e.id, e.weight, e.bidirectional,
       ST_MakeLine(n1.geom, n2.geom) AS geom
FROM graph_edges e
JOIN graph_nodes n1 ON e.from_node_id = n1.id
JOIN graph_nodes n2 ON e.to_node_id = n2.id
```

Add via **Layer → Add Layer → Add/Edit Virtual Layer…** and paste the SQL.

### Edit building footprints

1. Select the `buildings` layer.
2. Toggle editing.
3. Use polygon tools to adjust footprints:
   - **Vertex Tool** to move individual polygon vertices.
   - **Reshape Features** to redraw part of a polygon boundary.
4. Save. Building attributes (name, code, etc.) are managed in Directus.

### Edit facility locations

1. Select the `facilities` layer.
2. Toggle editing.
3. Move or add point features.
4. Save. Facility metadata (labels, open_hours) is managed in Directus.

---

## 5. Coordinate System

All geometries use **EPSG:4326** (WGS 84, longitude/latitude).

- Node `x` = longitude, `y` = latitude.
- QGIS project CRS should be set to EPSG:4326 or EPSG:3857 (web Mercator) for map context.
- When adding features, QGIS will reproject on-the-fly if needed.

---

## 6. Validation After Editing

After making changes in QGIS, validate the graph before publishing:

```bash
# From project root
make graph-validate
```

Or via the admin API:

```bash
curl -X POST http://localhost:8000/admin/graph/validate \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Key checks performed:
- Orphan nodes (no edges)
- Disconnected components
- Missing entrance bridges between outdoor/indoor segments
- Destination nodes reachable from kiosk origin

---

## 7. Publishing Updated Data

After spatial edits are validated:

1. **Build dataset**: `make dataset-build VERSION=<tag>` (or via Directus Flow)
2. **Publish**: `make map-publish VERSION=<tag>` (or via Directus Flow)
3. Kiosk will pick up the new version on next sync check.

---

## 8. Tips

- **Back up before bulk edits**: `pg_dump -Fc hustnav > backup.dump`
- **Use DB Manager** in QGIS (Database → DB Manager) for SQL queries.
- **Lock layers** you're not editing to prevent accidental changes.
- **Undo** is available in edit mode (`Ctrl+Z`).
- For indoor routing: ensure entrance nodes have edges connecting outdoor
  and indoor graph segments (see `AGENTS.md` §Routing and Graph Data).
