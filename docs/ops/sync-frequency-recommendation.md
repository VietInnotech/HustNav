# Sync Frequency Recommendation (PoC)

## Context
HustNav PoC needs a simple, low-traffic sync strategy that:
- keeps kiosk data reasonably fresh,
- avoids operational complexity for a lean team,
- preserves offline-first reliability.

## Research Inputs (Official Sources)
1. Android WorkManager periodic work has a minimum interval of 15 minutes and execution timing is inexact due system optimizations.
- Source: https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work

2. HTTP conditional requests allow clients to avoid full payload transfer when content has not changed (`If-None-Match` + `ETag`, returning `304 Not Modified`).
- Source: https://www.rfc-editor.org/rfc/rfc9110#section-13

## Recommended PoC Policy
1. **Admin-driven publish** remains the source of truth for new dataset versions.
2. **Kiosk startup check**: always check latest manifest once at app startup.
3. **Periodic check**: run background manifest check every **6 hours**.
4. **Lightweight network usage**: manifest endpoint supports `ETag`; kiosk sends `If-None-Match`.
5. **Update only on mismatch**: download package only when manifest version/checksum changed.
6. **Safe activation**: keep atomic dataset activation + rollback to last known-good version.

## Why 6 Hours for PoC
- Much higher than WorkManager minimum (15 min), so simpler and lighter on network and battery.
- Fresh enough for campus map/room updates that are not minute-to-minute critical.
- Easy to reason about and operate with a lean team.

## Operational Defaults
- Background check constraints: require network availability.
- Retry/backoff: exponential backoff on failure, max cap 6 hours.
- Observability: log last check time, result (`no-change`, `updated`, `failed`), and error cause.

## Revisit Trigger
Revisit interval policy when any of the following occurs:
- >3 dataset publishes per day become common,
- sync-related support incidents increase,
- public/user expectations demand near-real-time map updates.
