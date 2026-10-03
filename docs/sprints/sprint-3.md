# Sprint 3 report — Android punching

| Item | Value |
|---|---|
| Sprint | 3 of 4 (planned 2026-11-02 → 2026-11-13) |
| Goal | *"Employees punch on a real site, including automatic exit and offline mode."* |
| Milestone | M3 — Android feature-complete, `v0.3.0` |
| Outcome | **Goal met in code.** The server enforces the punch policies, offline sync and safety close, and the app covers every sprint 3 screen, the offline queue and auto-exit. **Open:** the field test at an H-B site, and an on-device auto-exit test (§5). |

## 1. M3 exit criteria

| Criterion (SDP §4.4) | Result | Evidence |
|---|---|---|
| Punch in/out with server geofence policies | ✔ | `BLOCK` / `REFUSE` / `ACCEPT_WITH_ANOMALY`, with a per-site override; an OUT is never refused; every refusal is logged. `test_punch_policies.py`. |
| Auto-exit with grace delay | ◐ | Geofence, grace sampler (150 s samples, re-entry test, N confirmations) and backstop worker. `GraceSamplerTest` covers T06. On the emulator the geofence registers and the backstop re-arms it, but the headless emulator's GPS never moved, so the EXIT could not be observed (§5). |
| Safety close job | ✔ | Worker job every 15 min; `test_safety_close.py` (T05 under all three policies, idempotent re-run, locked day skipped). |
| Offline queue + sync | ✔ | Room + SQLCipher queue and `POST /punches/sync`. Checked end to end on the emulator: airplane mode → OUT queued → network back → stored with `offline = true` and its event time back-dated by the monotonic delta. |
| Field test at a real site | ☐ | Not done: it needs the demo VPS (sprint 2 action #1) and the real site coordinates. |
| T05–T09, T12, T14, T15 pass | ✔ (T06 on unit level) | T05, T07, T08, T09, T12, T14, T15 as API integration tests; T06 as an Android unit test. |

## 2. Delivered

- **Backend** (migration `0004`: `device.consent_at`, and an index on rejected attempts):
  - Single ingest pipeline for online and offline punches (ADR-14):
    - event time per BR-24 (`engine/eventtime.py`)
    - site of the assignment valid on the *event* date
    - GPS and zone policies
    - mock-location and uncertain auto-exit flags
    - coherence BR-20…23 (`engine/ingest.py`)
  - A debounced duplicate is answered with the earlier punch and not stored.
  - Punch-level anomaly codes now reach the day's anomalies. A blocking one (`UNCLOSED`, `AUTO_EXIT_UNCERTAIN`) sends the day to review.
  - Endpoints:
    - `POST /punches/sync` returns a result per item (ADR-15)
    - `GET /punches` (scoped) and `GET /punches/rejected`
    - `/me/today` now reads the attendance day and returns the schedule and the rule settings the app needs
    - `/me/schedule`, `/me/punches`, `/me/context-cache`, `POST /me/consent`
  - Safety close (`attendance/safety.py`, `engine/safety.py`) with `PLANNED_END`, `LAST_KNOWN_INSIDE` and `NONE` (ADR-16). A schedule's `max_close_time` now also ends an open day in the calculator.
- **Android** (`versionName 0.3.0`):
  - Encrypted Room database (ADR-18) holding the offline queue and a per-employee cache of today, the history and the 7-day context.
  - Online-first `PunchRepository`. On a network or server error the punch is queued. While older punches wait, a new one queues behind them to keep the order.
  - `SyncWorker`: unique, network-constrained, with exponential back-off.
  - Auto-exit:
    - `AutoExitMonitor` watches the site geofence while PRESENT
    - `GraceSamplerService` runs as a foreground service
    - `AutoExitCheckWorker` is the backstop (ADR-17)
    - a boot receiver re-registers the geofence after a reboot
  - Screens (French):
    - consent (NFR-LEG-03) and a permission flow
    - Home: schedule, pending-sync count, auto-exit indicator, day anomalies, and a local pre-check warning before an IN that would be refused
    - History with source, status and sync badges
    - two-week Schedule
    - bottom tabs
- **Web:** OpenAPI types regenerated. The rejected-attempts and raw-punch pages are planned for sprint 4, as agreed.
- **Docs:** SRS FR-EXT-06 amended; SDD §6.2, §6.3, §9.5 and ADR-14…18; RTM §4; SDP 1.2; README.

## 3. Metrics

| Metric | Target | Actual |
|---|---|---|
| Backend tests | — | 196 (49 added), all passing |
| Backend coverage | ≥ 70 % | 92 % |
| Engine coverage (`app/engine`) | ≥ 90 % | 100 % |
| Android unit tests | — | 36 (22 added) |
| Android instrumented tests | — | 2 (Room over SQLCipher), passing on the emulator |
| Web tests | — | 17 passing; type-check clean |
| Acceptance tests | T05–T09, T12, T14, T15 | All pass (T06 at unit level) |

## 4. Decisions, deviations and assumptions

| Topic | Plan / spec | What was done | Reason |
|---|---|---|---|
| Safety-close policies | `PLANNED_END` / `LAST_KNOWN_POSITION` / `MAX_CLOSE_TIME` | `PLANNED_END` / `LAST_KNOWN_INSIDE` / `NONE`, SRS amended | Decision of the sprint planning: the server knows positions only from punches; `NONE` only flags the day (ADR-16). |
| Sync contract | `sync_mono_ms`, `sync_boot_count` | Adds `sync_device_time`; `auto_exit_meta` adds `certain` and `sent_at_mono_ms` | The BR-24 fallback needs the phone clock at sync time; an online auto-exit is placed at its first out-of-zone reading. |
| Duplicate at ingest | Not specified | Same type within the debounce window → `DUPLICATE`, not stored | FR-PNT-09 / BR-21; the second tap returns the first punch. |
| Out-of-zone automatic exit | — | Not flagged `OUT_OF_ZONE` | Leaving the zone is the point of an automatic exit. |
| Offline automatic exit | FR-EXT-08 | Always `AUTO_EXIT_UNCERTAIN` | "Device offline" is listed as uncertain in FR-EXT-08. |
| Auto-exit when the IN was out of zone | — | Not armed | It would trigger a false exit at once. |
| Backstop worker | Checks the position (DE-AND-07) | Re-registers the geofence with an initial EXIT trigger | Android 12+ forbids starting a foreground service from a worker (ADR-17). |
| Inactive employee | Rejected at ingest | Rejected at authentication (403) | Already enforced on every request since sprint 1 (FR-AUT-06). |
| Device binding | FR-AUT-05 | Not done; device ID logged | Descoping candidate #8, as before. |
| Nightly close job (DE-JOB-03) | Sprint 3 docstring | Not done | Not in the sprint 3 backlog; the queue and the safety close cover open days. |

## 5. Open actions

| # | Action | Owner |
|---|---|---|
| 1 | Field test at an H-B site with 1–2 employees and a physical phone (T06, T07); log issues. Needs action 2 and real site coordinates. | Intern / H-B PO |
| 2 | Provision the demo VPS and run `deploy-demo` (carried over from sprint 2). | Intern |
| 3 | On-device auto-exit test: on the headless emulator, GPS fixes stopped reaching the location provider, so no geofence EXIT was delivered. Repeat with a physical phone or an emulator with a window (route playback). | Intern |
| 4 | Answers to SRS §10.4; confirm the 2026 religious holidays (carried over). | H-B PO / HR |
| 5 | Tag `v0.3.0` after the review and the field test. | Intern |
