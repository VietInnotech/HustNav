# Community Stack Research (PoC)

## Purpose
Select a stack that is both:
- widely used by the developer community,
- practical for a lean team building a self-hosted PoC.

Date: `2026-02-28`

## Sources Used
- Stack Overflow Developer Survey 2025 (`Technology` section): https://survey.stackoverflow.co/2025/technology
- Stack Overflow Developer Survey 2025 (overview): https://survey.stackoverflow.co/2025
- GitHub Octoverse 2025: https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/
- Android Kotlin-first guidance: https://developer.android.com/kotlin/first
- Jetpack Compose setup (Kotlin-only): https://developer.android.com/develop/ui/compose/setup
- Kotlin on Android page: https://developer.android.com/kotlin
- npm package pages:
  - React: https://www.npmjs.com/package/react
  - Vite: https://www.npmjs.com/package/vite
  - MapLibre GL JS: https://www.npmjs.com/package/maplibre-gl
  - Leaflet: https://www.npmjs.com/package/leaflet
- Bun docs:
  - https://bun.sh/docs
  - https://bun.sh/docs/cli/install

## Evidence Snapshot
From Stack Overflow 2025 (`All respondents`):
- Languages: JavaScript `66%`, Python `57.9%`, TypeScript `43.6%`.
- Databases: PostgreSQL `55.6%` (top), MySQL `40.5%`, SQLite `37.5%`.
- Web frameworks/technologies: Node.js `48.7%`, React `44.7%`, Next.js `20.8%`, FastAPI `14.8%`.
- Reported trend callout: FastAPI had a `+5` point increase.

From GitHub Octoverse 2025:
- TypeScript became the most-used language on GitHub in 2025.

From Android official docs:
- Android is Kotlin-first and recommends Kotlin for new Android apps.
- Jetpack Compose is Kotlin-only.
- Kotlin is used by over 60% of professional Android developers (Android docs claim).

From npm package pages (crawled snapshots):
- React: ~`51M` weekly downloads.
- Vite: ~`120M` weekly downloads.
- Leaflet: ~`1.6M` weekly downloads.
- MapLibre GL JS: ~`0.6M`+ weekly downloads.

## Recommended PoC Stack
Inference from the sources above plus project constraints (offline kiosk, self-hosted, vector-tile maps):

1. Android kiosk
- `Kotlin` + `Jetpack Compose` + `Room (SQLite)` + `Coroutines/Flow`
- Reason: official Android recommendation and strongest ecosystem alignment.

2. Backend/API
- `Python 3.12` + `FastAPI` + `Pydantic v2` + `SQLAlchemy 2` + `Alembic`
- Reason: Python is highly used; FastAPI is growing quickly and productive for lean teams.

3. Database
- `PostgreSQL 16`
- Reason: top database in Stack Overflow survey and strong geospatial/data ecosystem.

4. Public web + admin web
- `TypeScript` + `React` + `Vite` + `TanStack Query` + `React Router`
- `Bun` as package manager/runtime (`bun install`, `bun run`, `bunx`)
- Reason: broad adoption and hiring pool; Vite toolchain is now mainstream.
  Bun simplifies JS tooling with one fast runtime/package manager while staying compatible with npm ecosystem packages.

5. Map rendering
- `MapLibre` (Android + Web)
- Reason: fits existing extracted vector-style/tiles pipeline and is open-source.
- Note: Leaflet has higher raw npm usage, but MapLibre is a better technical fit for vector-tile style parity with current baseline assets.

6. Edge/runtime
- `Nginx` reverse proxy/cache + `Docker Compose` for local self-hosted deployment.

## Decision Summary
This stack balances:
- popularity and hiring availability,
- official platform guidance (Android),
- compatibility with extracted HUSTMAP-style vector assets,
- operational simplicity for a lean PoC team.
- JS package manager policy: Bun-first; use npm/pnpm only as a targeted fallback for incompatible tooling.
