# Operations Runbook

## PoC Deployment Model
Private plane (LAN/VPN):
- Backend admin/write services
- Admin web panel
- PostgreSQL
- Dataset exporter and kiosk sync service

Public plane (internet-facing):
- Public web frontend
- Public read-only API
- Self-hosted reverse proxy cache for static assets and cacheable map resources

Current testing mode:
- Local-only self-hosted deployment (`localhost`/LAN), not internet-exposed.

## Key Checks
- Admin login works and admin/write endpoints are private.
- Dataset export generated with version and checksum.
- Kiosk startup check and 6-hour periodic sync checks are running.
- Kiosk offline search/routing still works after LAN disconnect.
- Baseline dataset contains all extracted buildings/rooms and full map assets.
- Per-floor second-layer maps load for all discovered baseline building/floor pairs.
- UI localization uses curated Vietnamese/English content with no auto-translation fallback path.
- Public web search and route preview work without login.
- Public API simple rate-limiting (`60 req/min/IP`) is active; HTTPS is required before internet exposure.
- Web/admin JS dependencies and scripts run with Bun (`bun install`, `bun run ...`).
