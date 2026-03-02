# android-app

Android kiosk client for HustNav PoC.

## Current Implementation

This module now includes a functional kiosk foundation with:

- Kotlin + Jetpack Compose app shell
- Offline-first local runtime over `kiosk.sqlite` (read-only)
- Local weighted A* routing (`AStarRouter`) with explicit no-route result
- Private sync client for:
  - `GET /sync/latest` (ETag-aware)
  - `GET /sync/package/{version}`
- Dataset activation model with:
  - staged download/unzip
  - checksum verification
  - SQLite integrity check
  - atomic active-version pointer swap
  - rollback pointer to last-known-good
- WorkManager periodic sync scheduling (6 hours)
- Bilingual runtime strings (Vietnamese + English) with localization parity test

## Project Layout

- `app/src/main/java/com/hustnav/kiosk/data`:
  - models
  - local SQLite access
  - dataset directory/pointer management
- `app/src/main/java/com/hustnav/kiosk/domain/routing`:
  - weighted A* router
- `app/src/main/java/com/hustnav/kiosk/sync`:
  - sync API client
  - sync manager
  - periodic worker
- `app/src/main/java/com/hustnav/kiosk/ui`:
  - Compose screen + ViewModel
- `app/src/test/...`:
  - routing tests
  - localization completeness test

## Build / Test

From `android-app/`:

```bash
./gradlew test
./gradlew assembleDebug
```

If `gradlew` is missing in your local clone, open the module in Android Studio
and generate wrapper files once (`gradle wrapper`).

## Runtime Notes

- Default sync base URL is `http://10.0.2.2:8000` (Android emulator to host).
- Override with `BuildConfig.SYNC_BASE_URL` in Gradle if needed.
- App permissions include network access and network-state checks for sync work.

