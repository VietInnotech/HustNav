# Public Web Research Notes (2026-02-27)

## Objective

Define a safe and practical architecture for adding a public online HustNav web version while preserving kiosk offline guarantees.

## Findings

1. Web map rendering

- MapLibre GL JS is suitable for browser-based vector map rendering and custom style usage.
- Source: https://maplibre.org/maplibre-gl-js/docs/

2. PWA and caching strategy

- Workbox provides production-ready service worker patterns for caching and offline behavior.
- Source: https://developer.chrome.com/docs/workbox

3. Public API browser integration

- FastAPI supports explicit CORS configuration for browser clients.
- Source: https://fastapi.tiangolo.com/tutorial/cors/

4. HTTPS requirement for public deployment

- FastAPI deployment guidance emphasizes HTTPS/TLS termination in production.
- Source: https://fastapi.tiangolo.com/deployment/https/

5. Performance budget guidance for public web

- Core Web Vitals thresholds (LCP, INP, CLS) provide measurable UX targets.
- Source: https://web.dev/vitals/

6. Public API risk model

- OWASP API Security Top 10 highlights typical abuse vectors to guard against (authz gaps, excessive data exposure, rate abuse).
- Source: https://owasp.org/API-Security/

7. Map data attribution/legal requirements

- OSM attribution (© OpenStreetMap contributors, ODbL) required for Protomaps basemap and any OSM-derived campus data.
- Protomaps project credited for basemap tooling (BSD-3-Clause).
- Source: https://osmfoundation.org/wiki/Licence/Attribution_Guidelines

8. Cache behavior reference

- Cloudflare cache behavior documentation was used as a reference model for cache-control strategy, then adapted to self-hosted reverse-proxy caching.
- Source: https://developers.cloudflare.com/cache/concepts/default-cache-behavior/

## Recommended Direction

- Keep kiosk and public web as separate runtime channels with shared data contracts.
- Split backend into:
  - private admin/write endpoints (LAN/VPN)
  - public read-only endpoints (internet)
- Apply HTTPS, CORS allowlist, and rate limiting to public APIs.
- Use self-hosted reverse-proxy caching for static/map assets and maintain explicit attribution.
