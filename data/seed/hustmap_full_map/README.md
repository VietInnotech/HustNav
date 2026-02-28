# hustmap_full_map

Promoted seed baseline for PoC from latest extracted HUSTMAP snapshot.

Symlinks:
- `snapshot` -> `data/hustmap/raw/latest`
- `map` -> `data/hustmap/raw/latest/map`
- `api` -> `data/hustmap/raw/latest/api`
- `manifest.json` -> `data/hustmap/raw/latest/manifest.json`

Refresh after a new snapshot:

```bash
uv run --python .venv/bin/python ./scripts/promote_hustmap_seed.py
```
