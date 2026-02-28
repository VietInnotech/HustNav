# data

Data storage for HustNav.

- `hustmap/`: raw snapshots from external reference sources
- `seed/`: curated and promoted seed data for internal use
- `datasets/`: generated versioned bundles for kiosk sync

PoC default baseline:
- full extracted map data promoted from `hustmap/raw/latest`
- all extracted buildings/rooms included by default (`69` buildings, `934` rooms in current snapshot)
- used for campus layer + building-floor second-layer map packaging

Promotion command:
```bash
uv run --python .venv/bin/python ./scripts/promote_hustmap_seed.py
```
