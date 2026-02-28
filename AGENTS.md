# AGENTS.md

This file defines how coding agents should operate in the `HustNav` repository.

## Project Overview

`HustNav` is a campus navigation platform for HUST with two user channels:

- Offline-first Android kiosk (on campus)
- Public online web map (internet-facing, read-only)

Core stack target:

- Android kiosk app
- Public web app
- FastAPI backend services
- PostgreSQL + PostGIS authoritative data store
- Directus (self-hosted) as admin operations panel
- QGIS for spatial data editing (connected to PostGIS)

## Product Invariants (Do Not Violate)

1. Kiosk navigation must work offline after dataset sync.
2. Kiosk start position is fixed for PoC.
3. Runtime UX for PoC is bilingual (Vietnamese + English).
4. Runtime must not use automatic translation fallback; localization content is explicit data.
5. Route correctness and reliability are higher priority than visual polish.
6. Admin/write surfaces must not be exposed publicly.
7. Public web uses read-only API surface only.
8. PoC uses fully self-hosted deployment.
9. Current testing stage is local-only hosting (`localhost`/LAN) until explicitly changed.
10. Project docs stay English unless user explicitly requests bilingual docs.
11. PoC floor layer must cover all discovered building floors from baseline source metadata.

## Source-of-Truth Docs

Before coding, read in this order:

1. `Brief.md`
2. `PRD.md`
3. `PLANS.md` (for high-risk or multi-step changes)

If requirements conflict, use this precedence:

1. Latest user request
2. `PRD.md`
3. `Brief.md`

## Design Principles

Follow these principles in all code changes:

### SOLID

- **Single Responsibility**: Each module, class, or function should have one reason to change.
- **Open/Closed**: Design modules to be extendable without modifying existing code (e.g., use plugin patterns, strategy pattern, or dependency injection).
- **Liskov Substitution**: Subtypes must be substitutable for their base types without breaking behavior.
- **Interface Segregation**: Prefer small, focused interfaces over large monolithic ones. Clients should not depend on methods they don't use.
- **Dependency Inversion**: Depend on abstractions, not concretions. High-level modules should not import low-level implementation details directly.

### KISS (Keep It Simple, Stupid)

- Favor straightforward, readable implementations over clever or complex ones.
- Avoid premature abstraction. Introduce patterns only when complexity justifies them.
- If a simpler solution meets the requirement, prefer it.

### YAGNI (You Aren't Gonna Need It)

- Do not build features, abstractions, or infrastructure that are not required by current tasks.
- Remove dead code and unused dependencies when encountered.
- Scope each change to the immediate requirement; speculative generalization is a liability.

### Research and Best Practices

- Before implementing non-trivial patterns or integrations, research current recommended best practices (official docs, reputable examples, community standards).
- Refer to online examples and framework-specific conventions (e.g., FastAPI best practices, Android architecture guidelines, React/Vue patterns) to ensure idiomatic code.
- When multiple approaches exist, prefer the one with strongest community adoption and clearest maintenance path.
- Cite or reference the pattern/practice being followed when it is non-obvious.

## Engineering Rules

- Prefer small, reversible changes over broad rewrites.
- Keep business logic deterministic and testable.
- Do not hardcode campus entities in logic; use data-driven configs.
- Keep routing and sync behavior resilient to malformed data.
- Add or update tests for changed logic unless explicitly asked not to.
- Do not introduce cloud-only dependencies for kiosk runtime-critical features.
- Treat external data sources (for example `hustmap.com`) as reference input; verify before shipping.
- Keep extracted full-map baseline (`data/hustmap/raw/latest`) usable for seed/bootstrap flows.
- Keep all extracted buildings and associated rooms included in PoC baseline unless user narrows scope.
- Build floor catalog from source metadata and keep all discovered floors in scope for PoC.
- For `web-app`, use Bun as default JS package manager/runtime.
- Admin panel uses Directus (self-hosted); do not build custom admin-web frontend.
- Spatial data editing uses QGIS + PostGIS; do not build custom spatial CRUD forms.

## Architecture Guardrails

### Routing and Graph Data

- Keep indoor and outdoor routing in a shared graph abstraction.
- Entrance nodes must bridge outdoor and indoor graph segments.
- Edge weights must remain explicit and explainable.
- If no valid route exists, return structured failure state.

### Kiosk Offline Data and Sync

- Local kiosk dataset is authoritative at runtime.
- New datasets must be validated before activation (version + checksum).
- Dataset activation must be atomic and rollback-safe.
- Failed sync must never break existing offline functionality.

### Public Web and Public API

- Public endpoints are read-only.
- Public API must be rate-limited and observable.
- Cache static and map resources via self-hosted reverse proxy where safe.
- Enforce CORS only for allowed web origins.
- In current stage, run web/API locally for testing before internet exposure.

### Security

- Admin surfaces require authentication.
- Admin/write API defaults to private network exposure.
- Public web/API uses HTTPS.
- Never store plaintext secrets in committed files.

## Suggested Repository Layout

If creating new modules, prefer this structure:

- `android-app/` kiosk app code
- `web-app/` public web client
- `backend/` API and sync/export services
- `data/` schema and dataset artifacts
- `docs/` architecture and ops docs
- `infra/` deployment configs (Docker Compose, nginx, Directus)

## Definition of Done (Per Change)

1. Requirement traceable to `PRD.md` (or explicit user ask).
2. Code handles both happy path and failure path.
3. Relevant tests or validation steps executed and reported.
4. Docs/config updated when behavior/contracts change.
5. No regression to kiosk offline routing capability.
6. No accidental exposure of admin/write endpoints to public internet.

## Planning Requirement

For multi-component, risky, or unclear changes, create a plan following `PLANS.md` before implementation. Keep plan files in `.mobius/` and do not commit them.
