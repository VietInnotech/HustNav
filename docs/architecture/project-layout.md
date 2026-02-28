# Project Layout

## Top-Level Structure
- `android-app/`: offline-first kiosk client (bilingual UI)
- `web-app/`: public read-only web app (bilingual UI)
- `admin-web/`: private admin UI (form/table-first)
- `backend/`: private + public API services and dataset/sync orchestration
- `infra/`: self-hosted deployment scaffolding (compose, nginx, helper scripts)
- `data/`: raw snapshots, promoted seeds, generated datasets
- `docs/`: product, architecture, and operations documentation
- `scripts/`: data and tooling automation scripts

## Data Paths
- Raw extracted map snapshots: `data/hustmap/raw/<tag>`
- Latest snapshot pointer: `data/hustmap/raw/latest`
- Promoted full-map seed baseline: `data/seed/hustmap_full_map`
- Generated kiosk datasets: `data/datasets`
- Floor-layer assets in generated datasets: `data/datasets/<version>/maps/floors/*`

## Environment Plan
- Local/dev: `.venv` + local compose stack (current testing target)
- Staging: self-hosted private/public split
- Production: self-hosted private/public split with HTTPS and backup

## Team Execution Notes
- Keep modules independently testable to support lean team parallelism.
- Prefer AI-agent-automatable tasks (schema generation, API scaffolds, test generation) with human review at boundaries.
- Keep localization explicit in source data; do not add runtime auto-translation fallback.
