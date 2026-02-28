# infra

Self-hosted deployment scaffolding for HustNav PoC.

## Layout

- `compose/docker-compose.poc.yml`: baseline local/self-hosted stack
- `nginx/nginx.conf`: reverse proxy, TLS termination placeholder, simple rate limit
- `scripts/`: infra helper scripts

## PoC Topology

- Private services: `directus` (admin panel), `backend-private`, `postgres`
- Public services: `web-app`, `backend-public` (read-only)
- Edge: `nginx` reverse proxy/cache
- Spatial editing: QGIS desktop connects to PostGIS on LAN
- Current use: local-only testing on `localhost`/LAN

## Notes

- This is a starter template; adjust domains/certs/network policies for your environment.
- Keep admin/write services private to LAN/VPN.
