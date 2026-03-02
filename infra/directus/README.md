# Directus Admin Panel — HustNav

Directus (self-hosted, v11) connects to the existing PostGIS/PostgreSQL schema
and provides the admin operations panel required by **FR-06**.

Scope:

- Bilingual label/metadata editing (buildings, rooms, facilities)
- Import pipeline trigger via Flows calling FastAPI admin endpoints
- Dataset build/publish/rollback orchestration via Flows
- Dataset version history viewer
- Kiosk sync status monitoring

Directus does **not** handle spatial editing — use QGIS connected to PostGIS for
nodes, edges, and building geometry work (see `AGENTS.md` engineering rules).

> **Invariant 6**: Admin surfaces must not be exposed publicly. Directus is
> accessible only on the private `admin.hustnav.local` virtual host, behind the
> private network boundary. Directus handles native session authentication.

---

## 1. Start Directus

For local development:

```bash
make directus-up
# Directus admin UI: http://localhost:8055
# Login: admin@hustnav.local / hustnav-admin
```

In the PoC stack (local LAN only, per Invariant 9):

```bash
docker compose -f infra/compose/docker-compose.poc.yml up -d directus
# Admin UI behind nginx: http://admin.hustnav.local
```

On first boot Directus auto-detects existing tables from the PostgreSQL schema.

---

## 2. Collections to Configure

Go to **Settings → Data Model** and configure these introspected tables.

### buildings

- **Display template**: `{{name}} ({{code}})`
- **Fields**: `id`, `name`, `code`, `display_name`, `name_vi`, `name_en`, `type`,
  `coordinate_lat`, `coordinate_lon`, `total_floor`, `image_url`, `source_id`
- Mark `name_vi`, `name_en` as translatable fields
- `id` is auto-detected as primary key

### floors

- **Display template**: `Building #{{building_id}} — Floor {{level}}`
- **Fields**: `id`, `building_id`, `level`, `map_asset_path`, `overlay_min_lon`, `overlay_min_lat`, `overlay_max_lon`, `overlay_max_lat`
- Set `building_id` as Many-to-One relation to `buildings`
- Set `map_asset_path` as File interface (floor map image uploads)

### rooms

- **Display template**: `{{room_code}} — {{display_name}}`
- **Fields**: `id`, `building_id`, `floor_id`, `room_code`, `name_vi`, `name_en`,
  `type`, `capacity`, `display_name`, `node_id`, `source_id`
- Set `building_id` → M2O `buildings`; `floor_id` → M2O `floors`
- Mark `name_vi`, `name_en` as translatable fields

### facilities

- **Display template**: `{{type}} — {{display_name}}`
- **Fields**: `id`, `type`, `label_vi`, `label_en`, `display_name`,
  `coordinate_lat`, `coordinate_lon`, `open_hours`, `node_id`, `source_id`
- Mark `label_vi`, `label_en` as translatable fields

### nodes *(read-only)*

- **Display template**: `{{label}} ({{graph_type}})`
- **Fields**: `id`, `graph_type`, `label`, `x`, `y`, `floor_id`, `building_id`
- Set all fields to read-only — spatial editing is done in QGIS

### edges *(read-only)*

- **Display template**: `{{from_node_id}} → {{to_node_id}}`
- **Fields**: `id`, `from_node_id`, `to_node_id`, `weight`, `bidirectional`
- Set all fields to read-only

### data_versions *(read-only)*

- **Display template**: `{{version}} ({{created_at}})`
- **Fields**: `id`, `version`, `checksum`, `created_at`, `notes`
- Set all fields to read-only — managed via API and build pipeline

### settings

- **Display template**: `{{key}}`
- **Fields**: `key`, `value`, `description`, `created_at`, `updated_at`
- Used for operational controls (`kiosk_origin_node_id`, `sync_interval_hours`, `rate_limit_rpm`)

---

## 3. Roles and Permissions

Create role **Campus Admin**:

| Collection | Permission |
|---|---|
| `buildings` | Full CRUD |
| `floors` | Full CRUD |
| `rooms` | Full CRUD |
| `facilities` | Full CRUD |
| `nodes` | Read-only |
| `edges` | Read-only |
| `data_versions` | Read-only |
| `settings` | Read/Write |
| `directus_*` system tables | Own profile only |

---

## 4. Flows (Automation)

Flows call `backend-private` admin endpoints using a pre-generated JWT token.
Set the token in the `ADMIN_JWT_TOKEN` env var (see [`.env.example`](../../.env.example)).

Generate a long-lived token:

```bash
PYTHONPATH=. python -c "from backend.app.auth import create_admin_token; print(create_admin_token('directus-flows'))"
```

### Flow: Import Map Data

- **Trigger**: Manual (button on collection page)
- **Input fields**: `source_path` (string), `adapter` (dropdown: `hustmap`/`custom`), `dry_run` (boolean)
- **Operation** — Webhook/Request:
  - Method: `POST`
  - URL: `http://backend-private:8000/admin/import`
  - Headers: `Authorization: Bearer {{$env.ADMIN_JWT_TOKEN}}`
  - Body: `{"source_path":"{{source_path}}","adapter":"{{adapter}}","dry_run":{{dry_run}}}`

### Flow: Generate Navigation Graph

- **Trigger**: Manual
- **Operation** — Webhook/Request:
  - Method: `POST`
  - URL: `http://backend-private:8000/admin/graph/generate`
  - Headers: `Authorization: Bearer {{$env.ADMIN_JWT_TOKEN}}`

### Flow: Validate Navigation Graph

- **Trigger**: Manual
- **Operation** — Webhook/Request:
  - Method: `POST`
  - URL: `http://backend-private:8000/admin/graph/validate`
  - Headers: `Authorization: Bearer {{$env.ADMIN_JWT_TOKEN}}`

### Flow: Build Dataset

- **Trigger**: Manual
- **Input fields**: `version` (string, optional — auto-generated if blank)
- **Operation** — Webhook/Request:
  - Method: `POST`
  - URL: `http://backend-private:8000/admin/dataset/build`
  - Headers: `Authorization: Bearer {{$env.ADMIN_JWT_TOKEN}}`
  - Body: `{"version":"{{version}}"}`

### Flow: Publish Dataset

- **Trigger**: Manual
- **Input fields**: `version` (string, required)
- **Operation** — Webhook/Request:
  - Method: `POST`
  - URL: `http://backend-private:8000/admin/dataset/publish`
  - Headers: `Authorization: Bearer {{$env.ADMIN_JWT_TOKEN}}`
  - Body: `{"version":"{{version}}"}`

### Flow: Rollback Dataset

- **Trigger**: Manual (confirm before running)
- **Operation** — Webhook/Request:
  - Method: `POST`
  - URL: `http://backend-private:8000/admin/dataset/rollback`
  - Headers: `Authorization: Bearer {{$env.ADMIN_JWT_TOKEN}}`

---

## 5. Insights Dashboard

Create dashboard **HustNav Operations** with these panels:

| Panel | Type | Contents |
|---|---|---|
| Current Dataset | Metric | Latest `data_versions` entry |
| Entity Counts | Table | `COUNT` of buildings, rooms, facilities |
| Graph Stats | Metric | Node and edge counts from `nodes`/`edges` |
| Recent Versions | List | Last 10 `data_versions` rows |

---

## 6. File Storage (Floor Maps)

Directus uploads are persisted in `/directus/uploads` (Docker volume `directus_uploads`).

To attach a floor map to a floor record:

1. Open the **Floors** collection in Directus.
2. Select the floor and set `map_asset_path` to the uploaded file path.
3. The backend serves this path reference; the Android kiosk uses it to display indoor maps.
