# HUSTMAP Snapshot

This folder stores raw snapshots fetched from publicly accessible HUSTMAP endpoints.

## Reproduce (uv-managed venv)

```bash
uv venv .venv
uv run --python .venv/bin/python ./scripts/fetch_hustmap_snapshot.py
```

To pin a snapshot name:

```bash
uv run --python .venv/bin/python ./scripts/fetch_hustmap_snapshot.py --tag 20260227T102210Z
```

## Snapshot Layout

- `raw/<tag>/manifest.json`: snapshot summary and counts
- `raw/<tag>/api/buildings/`: building list + per-building detail
- `raw/<tag>/api/rooms/`: room lists per building + merged `all_rooms.json`
- `raw/<tag>/api/parkings/`: parking list + per-parking detail
- `raw/<tag>/map/style/`: MapLibre style JSON (VI and EN)
- `raw/<tag>/map/sprite/`: sprite assets used by style
- `raw/<tag>/map/tiles/`: vector tile `.pbf` files in campus bbox
- `raw/latest`: symlink to latest snapshot

## PoC Baseline Usage
- Use `raw/latest` as the promoted full-map baseline for PoC seed packaging.
- The current extracted baseline includes the full campus map bounds from style source metadata.
- Current baseline snapshot contains `69` buildings and `934` rooms.
- This baseline is used to seed layer-1 campus map and layer-2 building/floor maps.
- Promote latest snapshot into seed path with:
  `uv run --python .venv/bin/python ./scripts/promote_hustmap_seed.py`

## Notes

- Data is fetched from third-party services (`hustmap.com`, `api.hustmap.com`, `tilerhustmap.cherry.id.vn`).
- Use this as reference/seed data and validate before production use.
- Respect upstream licensing and attribution requirements.
