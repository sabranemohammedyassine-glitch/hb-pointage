# Software Design Description (SDD)

## Attendance & Presence System — "Système de Pointage & Présence"

| Item | Value |
|---|---|
| Client | H-B PREMIUM COPRO (Morocco) |
| Document | SDD — conforms to IEEE 1016-2009 (design viewpoints) |
| Version | 1.1 (as built, `v1.0.0`) |
| Date | 2026-09-30 |
| Requirements baseline | [SRS v1.0](./SRS.md) |
| Traceability | [RTM](./RTM.md) · Plan: [SDP](./SDP.md) |

---

## Table of contents

1. [Introduction](#1-introduction)
2. [Context viewpoint](#2-context-viewpoint)
3. [Composition viewpoint](#3-composition-viewpoint)
4. [Logical viewpoint](#4-logical-viewpoint)
5. [Information viewpoint](#5-information-viewpoint)
6. [Interface viewpoint](#6-interface-viewpoint)
7. [Interaction viewpoint](#7-interaction-viewpoint)
8. [State dynamics viewpoint](#8-state-dynamics-viewpoint)
9. [Algorithm viewpoint](#9-algorithm-viewpoint)
10. [Resource and deployment viewpoint](#10-resource-and-deployment-viewpoint)
11. [Security design](#11-security-design)
12. [Test design](#12-test-design)
13. [Design rationale](#13-design-rationale)

---

## 1. Introduction

### 1.1 Purpose

This SDD describes **how** the system specified in the [SRS](../srs/SRS.md) is built: its architecture, components, data model, interfaces, main interactions and algorithms. It guides implementation phases 2–6 and is the reference for the technical documentation deliverable.

### 1.2 Scope

The design covers three deliverables:

| Deliverable | Technology |
|---|---|
| Attendance API + jobs | Python 3.12, **FastAPI**, SQLAlchemy 2.x, Alembic, Pydantic v2, APScheduler |
| Web platform (admin / HR / manager) | **React 18 + TypeScript**, Vite, React Router, TanStack Query, a UI component library (MUI or Ant Design), Leaflet (maps), Recharts (dashboard) |
| Android app (employee) | **Kotlin**, Jetpack Compose, MVVM, Hilt, Retrofit/OkHttp, Room (+ SQLCipher), WorkManager, Google Play Services Location (Fused Location + Geofencing) |
| Database | **PostgreSQL 16** (PostGIS optional; plain haversine is the default) |
| Packaging | Docker Compose (api, worker, db, web, reverse proxy) |

### 1.3 Design stakeholders and concerns

| Stakeholder | Concerns addressed |
|---|---|
| Developers | Module boundaries, data model, API contracts, algorithms (§4–§9). |
| HR / H-B | Correct and auditable calculations, configurable rules (§5, §9). |
| Supervisor / jury | Clear architecture with API + DB + admin UI, traceability to requirements, testability (§3, §12, RTM). |
| Operations | Deployment, backups, jobs (§10). |
| Employees / CNDP | Privacy by design, minimal location collection (§11). |

### 1.4 Design element identifiers

Each design element carries an ID `DE-<AREA>-nn`, which the [RTM](../traceability/RTM.md) uses to map requirements to design:

| Prefix | Area |
|---|---|
| DE-ARC | Global architecture |
| DE-API | FastAPI modules |
| DE-ENG | Calculation engine |
| DE-JOB | Scheduled jobs |
| DE-DB | Database / information model |
| DE-WEB | React Web platform |
| DE-AND | Android app |
| DE-SEC | Security mechanisms |

---

## 2. Context viewpoint

**DE-ARC-01 — System context.** The system is a single back-end API serving two clients. It relies on the Android location services for positioning and has no other external system dependency in this release.

```mermaid
flowchart LR
    subgraph USERS["Users"]
      EMP([Employee])
      MGR([Manager])
      HR([HR])
      ADM([Admin])
    end
    subgraph SYS["Attendance System"]
      AND["Android App"]
      WEB["Web SPA"]
      API["Attendance API"]
      DB[("PostgreSQL")]
      WRK["Scheduler worker"]
    end
    LOC{{"Android Fused Location<br/>and Geofencing API"}}
    EMP --> AND
    MGR & HR & ADM --> WEB
    AND -- "REST/JSON over HTTPS" --> API
    WEB -- "REST/JSON over HTTPS" --> API
    LOC --> AND
    API --> DB
    WRK --> DB
```

| External interface | Direction | Notes |
|---|---|---|
| Android location services | → App | Fused Location Provider (fix + accuracy), GeofencingClient (enter/exit transitions), mock-location detection. |
| File downloads (PDF/XLSX/CSV) | API → HR browser | Generated on demand by the reporting module. |

---

## 3. Composition viewpoint

### 3.1 Runtime containers — DE-ARC-02

```mermaid
flowchart TB
    subgraph CLIENTS["Clients"]
      A["Android App<br/>Kotlin / Compose"]
      B["Browser<br/>React SPA"]
    end
    subgraph HOST["Docker host"]
      P["Reverse proxy<br/>Caddy or Nginx, TLS"]
      W["web: static SPA bundle"]
      API["api: FastAPI + Uvicorn<br/>stateless, N replicas"]
      J["worker: APScheduler jobs<br/>safety close, nightly recalculation, retention"]
      D[("db: PostgreSQL 16")]
      V[("volume: backups, exports")]
    end
    A -->|HTTPS /api/v1| P
    B -->|HTTPS| P
    P --> W
    P -->|/api| API
    API --> D
    J --> D
    J -.-|"uses same service layer"| API
    D --> V
```

- **api** is stateless. The JWT carries the identity, so horizontal scaling is possible.
- **worker** runs the same Python package (`app`) with a different entry point. Only one worker instance runs, and jobs take a PostgreSQL advisory lock so they never execute twice (NFR-REL-04).
- **web** is a static build served by the proxy.

### 3.2 Source repository layout — DE-ARC-03

```
project_pfa/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app factory, routers, middleware
│   │   ├── core/                   # config, security (JWT, hashing), db session, errors, time utils
│   │   ├── modules/
│   │   │   ├── auth/               # router.py schemas.py service.py repository.py models.py
│   │   │   ├── org/                # companies, sites, employees, teams, assignments, users
│   │   │   ├── planning/           # schedules, schedule days, schedule assignments, exceptions, absences, holidays
│   │   │   ├── rules/              # rule sets, premium categories
│   │   │   ├── punch/              # punch ingestion, geofence, coherence, sync batch
│   │   │   ├── attendance/         # attendance days, recalculation orchestration
│   │   │   ├── anomaly/            # anomaly detection + corrections
│   │   │   ├── validation/         # OT validation workflow
│   │   │   ├── reporting/          # dashboard queries, exports
│   │   │   └── audit/              # append-only audit log
│   │   ├── engine/                 # PURE calculation engine (no DB, no I/O)
│   │   └── jobs/                   # scheduler entry point + jobs
│   ├── migrations/                 # Alembic
│   ├── seeds/                      # demo dataset + scenario generator
│   └── tests/                      # unit (engine), integration (API), scenarios (T01–T21)
├── web/                            # React + TS (Vite)
│   └── src/{app,features/*,components,api,auth,i18n}
├── android/                        # Gradle project
│   └── app/src/main/java/ma/hbpremium/pointage/{ui,domain,data,location,sync,di}
├── docs/{context,srs,sdd,traceability,user-guide}
└── docker-compose.yml
```

---

## 4. Logical viewpoint

### 4.1 Back-end layering — DE-API-00

Each module follows the same four layers:

```mermaid
flowchart LR
    R["router.py<br/>HTTP, auth dependencies,<br/>Pydantic I/O"] --> S["service.py<br/>use-case logic,<br/>transactions, audit"]
    S --> Q["repository.py<br/>SQLAlchemy queries"]
    Q --> M["models.py<br/>ORM entities"]
    S --> E["engine/*<br/>pure functions"]
```

- Routers contain no business logic.
- Services own the transactions and call `audit.record(...)` for every sensitive change.
- The **engine** is a pure package. It receives immutable input data classes and returns result data classes (DE-ENG-*). This makes it deterministic and easy to unit-test (NFR-MNT-01, BR-25).

### 4.2 Back-end modules

| ID | Module | Responsibilities | Main SRS refs |
|---|---|---|---|
| DE-API-01 | `auth` | Login (web + mobile), refresh-token rotation, device binding, current-user and scope resolution, rate limiting. | FR-AUT-* |
| DE-API-02 | `org` | CRUD companies, sites (geofence), employees, teams, memberships, assignments (with overlap checks), user accounts and roles, manager scopes. | FR-ORG-* |
| DE-API-03 | `planning` | CRUD schedules, schedule days, schedule assignments, exceptions, absences, holidays; **schedule resolver** (§9.1). | FR-PLN-* |
| DE-API-04 | `rules` | CRUD rule sets (versioned) and premium categories; policy flags. | FR-CAL-03…06, FR-EXT-06/09 |
| DE-API-05 | `punch` | Punch ingestion (single + batch sync), idempotency, event-time estimation, geofence validation, coherence checks, rejected-attempt log. | FR-PNT-*, FR-SYN-*, FR-EXT-04 |
| DE-API-06 | `attendance` | Builds engine inputs from the DB, runs the engine, upserts `attendance_day`, recalculation queue, period locking. | FR-CAL-01/07/08/09/11 |
| DE-API-07 | `anomalies` | Anomaly queue, day detail, correction commands, HR confirmation of manager corrections, revert. Anomalies are stored by the attendance service. | FR-ANO-*, FR-VAL-06 |
| DE-API-08 | `validation` | OT validation workflow (state machine §8.3). | FR-VAL-* |
| DE-API-09 | `reporting`, `exports` | Report filters, dashboard aggregates, period totals, employee history; PDF/XLSX/CSV exports (`exports`). | FR-DSH-*, FR-EXP-* |
| DE-API-10 | `audit` | Append-only audit writer and query API. | FR-ANO-04, FR-VAL-07, NFR-SEC-04 |
| DE-API-11 | `me` (mobile façade) | Today's context (site, schedule, status), history, week schedule, cached geofences. | FR-MOB-02/03/05/06, FR-SYN-06 |

### 4.3 Calculation engine — DE-ENG

| ID | Component | Responsibility |
|---|---|---|
| DE-ENG-01 | `resolver.py` | `resolve_schedule(employee, date, context) → ResolvedDay \| None`, applying the precedence exception > employee > team > site. Returns expected in/out as timezone-aware datetimes (handles midnight crossing). |
| DE-ENG-02 | `pairing.py` | Builds IN/OUT pairs from the effective punches (raw + corrections) and flags `MISSING_IN`, `MISSING_OUT`, `DUPLICATE` and `INCOHERENT_SEQUENCE`. |
| DE-ENG-03 | `calculator.py` | Computes BR-01…BR-11 from the pairs, `ResolvedDay` and `RuleSet`. |
| DE-ENG-04 | `categorizer.py` | Splits overtime minutes into categories (day/night/rest/holiday) using time bands (BR-13/14). |
| DE-ENG-05 | `aggregator.py` | Weekly and monthly totals against the legal bases (FR-CAL-09). |
| DE-ENG-06 | `geo.py` | Haversine distance, `is_inside(site, lat, lng, accuracy, rules)`. |
| DE-ENG-07 | `timeutil.py` | Day attachment (BR-12), site-local conversion, event-time estimation (BR-24). |

### 4.4 Web front-end — DE-WEB

| ID | Feature folder | Screens |
|---|---|---|
| DE-WEB-01 | `auth` | Login, password change; token storage in memory + refresh via httpOnly cookie. |
| DE-WEB-02 | `dashboard` | Today's KPI tiles (present/absent/late/exited/anomaly), filters, anomaly shortlist, period totals chart. |
| DE-WEB-03 | `org` | Companies, sites (map picker with radius circle, Leaflet), employees, teams, assignments timeline, users and roles. |
| DE-WEB-04 | `planning` | Schedules editor (per-weekday grid), assignments, exceptions, absences, holidays calendar, resolved-schedule preview. |
| DE-WEB-05 | `rules` | Rule-set editor (OT mode, thresholds, bands, premiums, policies, validation levels); version history. |
| DE-WEB-06 | `punches` | Raw punch list + map view; rejected attempts. |
| DE-WEB-07 | `attendance` | Daily grid (SRS §4.13 columns), employee history, day detail drawer (punches, map, corrections, audit). |
| DE-WEB-08 | `anomalies` | Anomaly queue, correction dialog (reason mandatory). |
| DE-WEB-09 | `validation` | "OT to validate" lists (Manager / HR), approve/adjust/reject. |
| DE-WEB-10 | `exports` | Report builder (daily/monthly, format, filters) + download. |

Cross-cutting concerns: a `RequireRole` route guard, a typed API client generated from OpenAPI (`openapi-typescript`), i18n (`react-i18next`, FR default), and TanStack Query polling every 60 s for the dashboard (FR-DSH-01).

### 4.5 Android app — DE-AND (MVVM + Clean)

```mermaid
flowchart TB
    UI["UI layer — Compose screens<br/>Login, Home, History, Schedule, Permissions"] --> VM["ViewModels<br/>StateFlow UI state"]
    VM --> UC["Use cases<br/>PunchIn, PunchOut, GetToday, SyncPending, StartAutoExitMonitor"]
    UC --> REPO["Repositories<br/>PunchRepository, ContextRepository, AuthRepository"]
    REPO --> NET["Retrofit API client"]
    REPO --> ROOM[("Room DB, SQLCipher<br/>pending_punch, cached_context, history")]
    UC --> LOC["LocationService<br/>Fused Location, Geofencing, mock detection"]
    WM["WorkManager<br/>SyncWorker, AutoExitCheckWorker"] --> UC
    GBR["GeofenceBroadcastReceiver"] --> WM
```

| ID | Component | Responsibility |
|---|---|---|
| DE-AND-01 | `AuthRepository` + `TokenStore` | Login, token refresh, device ID (UUID generated once and stored in EncryptedSharedPreferences). |
| DE-AND-02 | `HomeScreen` / `HomeViewModel` | Shows today's site, schedule and status; Punch In/Out buttons; feedback (FR-MOB-02…04, 08). |
| DE-AND-03 | `LocationService` | One-shot high-accuracy fix with 20 s timeout; accuracy; `isMock` detection (FR-PNT-01/02/11). |
| DE-AND-04 | `PunchRepository` | Builds `PunchRequest` (client UUID, device time, `elapsedRealtime`, boot count, position); tries online, falls back to the Room queue (FR-SYN-01). |
| DE-AND-05 | `SyncWorker` | Unique WorkManager job constrained to `NETWORK_CONNECTED`; posts the batch in chronological order; exponential back-off (FR-SYN-02/03). |
| DE-AND-06 | `AutoExitMonitor` | Registers a geofence (`EXIT` + `DWELL`) on the current site when `PRESENT`; on EXIT starts a grace-delay sampler (§9.4); removes the geofence on OUT (FR-EXT-01…04). |
| DE-AND-07 | `AutoExitCheckWorker` | Periodic backstop worker (15 min minimum, OS-limited) that checks position while `PRESENT`. |
| DE-AND-08 | `HistoryScreen`, `ScheduleScreen` | Recent punches with source/sync badges; week schedule (FR-MOB-05/06). |
| DE-AND-09 | `PermissionsFlow` | Rationale → fine location → background location (Android 10+) → notifications (for the foreground service). Includes the privacy notice and consent (NFR-LEG-03). |

---

## 5. Information viewpoint

### 5.1 Conventions — DE-DB-00

- Primary keys are `bigint` identities. The public identifier of a punch is `client_uuid`.
- All timestamps are `timestamptz` stored in UTC. Local business dates are `date` columns computed in the site time zone.
- Every table has `created_at` and `updated_at`. Business tables are scoped by `company_id`.
- Soft deactivation uses `active boolean`. There are no hard deletes of referenced rows (FR-ORG-08).
- Enumerations are PostgreSQL `text` columns with `CHECK` constraints, which are easier to migrate than native enums.

### 5.2 Entity-relationship diagram — DE-DB-01

```mermaid
erDiagram
    COMPANY ||--o{ SITE : has
    COMPANY ||--o{ EMPLOYEE : employs
    COMPANY ||--o{ TEAM : has
    COMPANY ||--o{ RULE_SET : configures
    COMPANY ||--o{ HOLIDAY : declares
    COMPANY ||--o{ APP_USER : has
    SITE ||--o{ TEAM : hosts
    EMPLOYEE ||--o{ ASSIGNMENT : "is assigned"
    SITE ||--o{ ASSIGNMENT : receives
    TEAM ||--o{ TEAM_MEMBER : groups
    EMPLOYEE ||--o{ TEAM_MEMBER : "belongs to"
    SCHEDULE ||--|{ SCHEDULE_DAY : defines
    SCHEDULE ||--o{ SCHEDULE_ASSIGNMENT : "applied via"
    EMPLOYEE ||--o{ SCHEDULE_EXCEPTION : has
    EMPLOYEE ||--o{ ABSENCE : has
    RULE_SET ||--o{ PREMIUM_CATEGORY : contains
    RULE_SET ||--o{ SCHEDULE : "optionally overrides"
    EMPLOYEE ||--o{ PUNCH : sends
    SITE ||--o{ PUNCH : "resolved to"
    DEVICE ||--o{ PUNCH : "sent from"
    EMPLOYEE ||--o{ DEVICE : owns
    EMPLOYEE ||--o{ ATTENDANCE_DAY : "results in"
    ATTENDANCE_DAY ||--o{ ANOMALY : flags
    ATTENDANCE_DAY ||--o{ CORRECTION : "corrected by"
    ATTENDANCE_DAY ||--o{ OT_VALIDATION : "validated by"
    PUNCH ||--o{ CORRECTION : "overridden by"
    APP_USER ||--o{ AUDIT_LOG : writes
    APP_USER ||--o| EMPLOYEE : "may be"
    APP_USER ||--o{ USER_SCOPE : "manages"

    COMPANY {
      bigint id PK
      text name
      text ice
      text timezone
      bigint default_rule_set_id FK
      bool active
    }
    SITE {
      bigint id PK
      bigint company_id FK
      text name
      text city
      text site_type
      float8 lat
      float8 lng
      int radius_m
      text timezone
      bigint default_schedule_id FK
      text out_of_zone_policy
      bool active
    }
    EMPLOYEE {
      bigint id PK
      bigint company_id FK
      text matricule UK
      text last_name
      text first_name
      text job_title
      text department
      date hire_date
      text status
      text mobile_login UK
      text pin_hash
    }
    ASSIGNMENT {
      bigint id PK
      bigint employee_id FK
      bigint site_id FK
      text kind
      date valid_from
      date valid_to
    }
    TEAM {
      bigint id PK
      bigint company_id FK
      bigint site_id FK
      text name
    }
    TEAM_MEMBER {
      bigint team_id FK
      bigint employee_id FK
      date valid_from
      date valid_to
    }
    SCHEDULE {
      bigint id PK
      bigint company_id FK
      text name
      text schedule_type
      bigint rule_set_id FK
      int version
    }
    SCHEDULE_DAY {
      bigint id PK
      bigint schedule_id FK
      int weekday
      bool working
      time start_time
      time end_time
      time arrival_window_end
      int target_minutes
      text break_mode
      int break_minutes
      int break_min_presence
      int tol_late_min
      int tol_early_min
      int ot_threshold_min
      time max_close_time
      int rotation_index
    }
    SCHEDULE_ASSIGNMENT {
      bigint id PK
      bigint schedule_id FK
      text target_type
      bigint target_id
      date valid_from
      date valid_to
      date rotation_anchor
    }
    SCHEDULE_EXCEPTION {
      bigint id PK
      bigint employee_id FK
      date day
      bool working
      time start_time
      time end_time
      int break_minutes
      text reason
    }
    ABSENCE {
      bigint id PK
      bigint employee_id FK
      text absence_type
      date date_from
      date date_to
    }
    HOLIDAY {
      bigint id PK
      bigint company_id FK
      date day
      text label
    }
    RULE_SET {
      bigint id PK
      bigint company_id FK
      int version
      text overtime_mode
      text late_mode
      text ot_validation
      int validation_levels
      int weekly_base_min
      int monthly_base_min
      time night_start
      time night_end
      int rest_weekday
      text gps_policy
      int gps_max_accuracy_m
      text out_of_zone_policy
      bool auto_exit_enabled
      int auto_exit_grace_min
      int auto_exit_confirmations
      text safety_close_policy
      int max_shift_minutes
      int duplicate_window_sec
      int offline_max_age_h
      int clock_drift_threshold_sec
      timestamptz effective_from
    }
    PREMIUM_CATEGORY {
      bigint id PK
      bigint rule_set_id FK
      text code
      text day_kind
      text band
      numeric premium_pct
    }
    DEVICE {
      bigint id PK
      bigint employee_id FK
      text device_uid UK
      text model
      text status
    }
    PUNCH {
      bigint id PK
      uuid client_uuid UK
      bigint employee_id FK
      bigint site_id FK
      bigint device_id FK
      text punch_type
      timestamptz server_received_at
      timestamptz device_time
      timestamptz event_time
      float8 lat
      float8 lng
      float8 accuracy_m
      float8 distance_m
      text source
      text status
      text anomaly_code
      bool offline
      bool mock_location
      text comment
    }
    CORRECTION {
      bigint id PK
      bigint attendance_day_id FK
      bigint punch_id FK
      text action
      jsonb old_value
      jsonb new_value
      text reason
      bigint user_id FK
      bool reverted
    }
    ATTENDANCE_DAY {
      bigint id PK
      bigint employee_id FK
      date work_date
      bigint site_id FK
      bigint schedule_id FK
      int rule_set_version
      timestamptz expected_in
      timestamptz expected_out
      timestamptz actual_in
      timestamptz actual_out
      int late_min
      int late_retained_min
      int early_min
      int gross_min
      int break_min
      int net_min
      int target_min
      int normal_min
      int surplus_net_min
      int after_end_min
      int ot_candidate_min
      int ot_retained_min
      jsonb ot_by_category
      text day_kind
      text status
      text validation_status
      bool locked
      timestamptz computed_at
      text input_hash
    }
    ANOMALY {
      bigint id PK
      bigint attendance_day_id FK
      bigint punch_id FK
      text code
      text severity
      text status
      bigint resolved_by FK
    }
    OT_VALIDATION {
      bigint id PK
      bigint attendance_day_id FK
      int level
      text decision
      int minutes
      text comment
      bigint user_id FK
    }
    APP_USER {
      bigint id PK
      bigint company_id FK
      text email UK
      text password_hash
      text roles
      bigint employee_id FK
      bool active
    }
    USER_SCOPE {
      bigint user_id FK
      text scope_type
      bigint scope_id
    }
    AUDIT_LOG {
      bigint id PK
      bigint company_id FK
      bigint user_id FK
      text entity
      bigint entity_id
      text action
      jsonb old_value
      jsonb new_value
      text reason
      inet ip
      timestamptz at
    }
```

Supporting tables not shown in the diagram: `rejected_punch_attempt` (same geo fields as `punch` + `reason`), `refresh_token`, `recalc_queue (employee_id, work_date, reason, enqueued_at)`, and `period_lock (company_id, month, locked_by, locked_at)`.

### 5.3 Key constraints and indexes — DE-DB-02

| Table | Constraint / index | Purpose |
|---|---|---|
| `employee` | `UNIQUE (company_id, matricule)`, `UNIQUE (mobile_login)` | DR-03 |
| `assignment` | `EXCLUDE USING gist (employee_id WITH =, daterange(valid_from, valid_to, '[]') WITH &&) WHERE kind='PRINCIPAL'` (btree_gist) | DR-04: no overlapping principal assignments |
| `schedule_assignment` | Same exclusion per `(target_type, target_id)` | DR-04 |
| `punch` | `UNIQUE (client_uuid)`; index `(employee_id, event_time)` | Idempotency (FR-SYN-03), day queries |
| `punch` | Trigger / DB role: `UPDATE`/`DELETE` revoked for the app role | DR-01 immutability |
| `attendance_day` | `UNIQUE (employee_id, work_date)`; index `(site_id, work_date)`, `(status)` | Upsert, dashboard |
| `anomaly` | Index `(status, code)` | Anomaly queue |
| `audit_log` | `INSERT`-only grant; index `(entity, entity_id)` | NFR-SEC-04 |
| `rule_set` | `UNIQUE (company_id, version)` | Versioning (FR-CAL-08) |

### 5.4 Time and day attachment — DE-DB-03

- `punch.event_time` is the **authoritative instant** used by the engine. It equals `server_received_at` for online punches, or the BR-24 estimate for offline punches. `device_time` is kept for audit only.
- `attendance_day.work_date` follows **BR-12**: the local date (site time zone) of the resolved schedule start. For a 22:00–06:00 shift starting on 12 May, `expected_in = 12 May 22:00` and `expected_out = 13 May 06:00`, and punches between `expected_in − 4 h` and `expected_out + max_shift_minutes` belong to that day (the **attachment window**, §9.2).
- Site time zone default: `Africa/Casablanca` (IANA). Conversions use `zoneinfo`, so the Ramadan offset changes are handled.

### 5.5 Effective punches view — DE-DB-04

The engine never reads `punch` alone. It reads the **effective punches** of a day: the raw punches, minus those neutralised by a correction, with the times of adjusted punches replaced, and without the punches added by a correction that is reverted or not confirmed. Raw rows stay untouched (FR-ANO-04). As built (ADR-19):

- `ADD_PUNCH` inserts a new `punch` row with source `HR_CORRECTION` (the table is insert-only); the correction points to it.
- `ADJUST_TIME` and `NEUTRALIZE` exist only in `correction`.
- The attendance service loads the corrections of the punches around the day and applies them with the pure function `engine.corrections.effective_punches`, **before** attaching punches to days, so an adjusted time can move a punch to the right day.
- Day-level corrections are applied by the service too: `MARK_ABSENCE` resolves the day as excused, `CHANGE_SITE` overrides the site, and dismissed anomalies (`DayInput.dismissed`) no longer block the day.
- All of them are part of `input_hash`, so a correction or a revert always triggers a recalculation.

---

## 6. Interface viewpoint

### 6.1 API conventions — DE-API-00

- Base path `/api/v1`, JSON, UTF-8. Authentication with `Authorization: Bearer <access JWT>`.
- The OpenAPI 3.1 document is generated by FastAPI at `/api/v1/openapi.json`, and Swagger UI is available at `/docs` in non-production environments (NFR-MNT-02).
- List endpoints use pagination `?page=&size=` and filters `?company_id=&site_id=&team_id=&department=&employee_id=&date_from=&date_to=`.
- Error model (RFC 7807 style):

```json
{ "type": "punch/out-of-zone", "title": "Punch refused: outside site zone",
  "status": 422, "detail": "Distance 340 m > radius 100 m", "code": "OUT_OF_ZONE" }
```

### 6.2 Endpoint catalogue

| Area | Method & path | Roles | Notes |
|---|---|---|---|
| Auth | `POST /auth/login` | public | Web login → access + refresh token. |
| | `POST /auth/mobile/login` | public | `{login, pin, device_uid}` → tokens; device binding check (FR-AUT-05). |
| | `POST /auth/refresh`, `POST /auth/logout` | auth | Refresh-token rotation. |
| Mobile | `GET /me/today` | Employee | Site(s) with geofence, resolved schedule, current status, open day. |
| | `GET /me/schedule?from&to` | Employee | Resolved days (max 31). |
| | `GET /me/punches?days=7` | Employee | Recent punches with source and status. |
| | `GET /me/context-cache?days=7` | Employee | Geofences + schedules for offline pre-check (FR-SYN-06). |
| | `POST /me/consent` | Employee | Records the privacy-notice consent on the device (NFR-LEG-03). Idempotent. |
| Punch | `POST /punches` | Employee | Single punch (below). Returns the status and the day summary. |
| | `POST /punches/sync` | Employee | Batch of queued punches; per-item result (FR-SYN-*). |
| | `GET /punches` | Admin, HR, Manager (scope) | Raw punches with filters. |
| | `GET /punches/rejected` | Admin, HR | Rejected attempts. |
| Org | `/companies`, `/sites`, `/employees`, `/teams`, `/teams/{id}/members`, `/employees/{id}/assignments`, `/users` | Admin (+HR on employees) | CRUD + `PATCH …/deactivate`. |
| Planning | `/schedules`, `/schedules/{id}/days`, `/schedule-assignments`, `/schedule-exceptions`, `/absences`, `/holidays` | Admin (HR on absences) | CRUD. |
| | `GET /schedules/resolve?employee_id&from&to` | Admin, HR, Manager | Resolved preview (FR-PLN-08). |
| Rules | `/rule-sets`, `/rule-sets/{id}/categories` | Admin | Every update creates a new version. |
| Attendance | `GET /attendance-days` | HR, Manager (scope) | Daily grid with the report filters (company, site, team, department, employee, period) and status. |
| | `GET /attendance-days/{id}` | HR, Manager | The day with its current anomalies. |
| | `GET /attendance-days/{id}/detail` | HR, Manager | Detail: raw and effective punches with positions, site geofence, all anomalies, corrections, validations, audit entries, validation levels. |
| | `POST /attendance/recalculate` | Admin, HR | `{company_id, date_from, date_to, employee_ids?}` → enqueue. |
| | `GET /attendance/totals` | HR, Manager | Weekly and monthly totals of one employee (FR-CAL-09). |
| | `GET /periods` · `POST /periods/{yyyy-mm}/lock` · `POST /periods/{yyyy-mm}/unlock` | HR, Admin (list: staff) | FR-CAL-11. `{reason, force?}`; lock is refused (409 `PERIOD_NOT_READY`) while days need review or validation unless `force`. Both audited; unlock re-queues the month. |
| Anomalies | `GET /anomalies` | HR, Manager | Queue of days with anomalies; filters `code`, `severity`, `status` + report filters. |
| | `POST /attendance-days/{id}/corrections` | HR (Manager if `manager_can_correct`) | `{action, reason, punch_id?, anomaly_id?, event_time?, punch_type?, site_id?, absence_type?}` → recalculates; returns the detail. A Manager's correction is stored `PENDING_HR`. |
| | `GET /corrections?status=` | HR, Manager | Default: those waiting for HR. |
| | `POST /corrections/{id}/confirm` · `/reject` · `/revert` | HR | Reject and revert need `{reason}`. All audited. |
| Validation | `GET /ot-validations/pending?level=1\|2` | Manager / HR | Defaults to the caller's level. |
| | `POST /attendance-days/{id}/ot-validations` | Manager / HR | `{decision: APPROVE\|ADJUST\|REJECT, minutes?, comment?}`; returns the detail. |
| Reporting | `GET /dashboard/today` | HR, Manager, Admin | Today's tiles and the latest anomaly days (report filters, period ignored). |
| | `GET /dashboard/totals` | HR, Manager, Admin | Period totals, candidate and retained OT per category, premium categories, daily series. Period required (≤ 1 year). |
| | `GET /employees/{id}/history?date_from&date_to` | HR, Manager | Days, weekly/monthly totals and period totals. |
| | `GET /exports/{daily\|monthly}?format=pdf\|xlsx\|csv&…` | HR, Manager (scope), Admin | File download with metadata; audited. Period required. |
| Rules (addition) | `POST /rule-sets`, `PATCH /rule-sets/{id}` | Admin | Optional `effective_from` date: the version applies from that date and the days since are re-queued (ADR-22). |
| Audit | `GET /audit-logs` | Admin, HR | Read-only. |

### 6.3 Punch contract

**Request** `POST /api/v1/punches` (also used for each item of `/punches/sync`, which takes `{items: [...]}`):

```json
{
  "client_uuid": "6f1c2c3e-5b7a-4d8e-9a55-0c1f5e0f2b91",
  "type": "IN",
  "source": "MANUAL",
  "device_time": "2026-10-05T08:42:03+01:00",
  "mono_ms": 523344120,
  "boot_count": 17,
  "lat": 34.0209, "lng": -6.8416, "accuracy_m": 12.5,
  "mock_location": false,
  "site_id_hint": 1,
  "auto_exit_meta": null
}
```

- Sync batches also send `sync_mono_ms`, `sync_boot_count` and `sync_device_time` at the batch level (used by BR-24; `sync_device_time` gives the drift when the phone rebooted).
- `auto_exit_meta` (for `AUTO_GEOFENCE` only): `{ "first_out_at_mono_ms": …, "confirmations": 3, "max_accuracy_m": 25, "grace_min": 10, "certain": true, "sent_at_mono_ms": … }`. `certain: false` adds `AUTO_EXIT_UNCERTAIN`. Online, `sent_at_mono_ms` places the exit at its first out-of-zone reading (`event_time = received_at − (sent_at_mono_ms − mono_ms)`).
- `/punches/sync` answers `200` with `{items: [{client_uuid, result, punch?, error_code?, error?}]}`: one refused item never blocks the others (ADR-15).

**Response** `201 Created` (or `200 OK` with `"duplicate": true` on an idempotent replay):

```json
{
  "punch_id": 9812, "result": "ACCEPTED",
  "event_time": "2026-10-05T07:42:04Z",
  "site": {"id": 1, "name": "Siège Rabat"}, "distance_m": 18.2,
  "anomalies": [],
  "day": {"work_date": "2026-10-05", "status": "PRESENT", "expected_in": "08:30", "expected_out": "16:30"}
}
```

A second tap of the same type inside the debounce window (BR-21) is not stored: the answer is the earlier punch with `result: "DUPLICATE"`. An OUT is never refused by the GPS or zone policies (FR-PNT-08).

`result` ∈ `ACCEPTED`, `ACCEPTED_WITH_ANOMALY`, `DUPLICATE`, `REJECTED` (the last one comes with HTTP 422 and an error code `OUT_OF_ZONE`, `GPS_UNAVAILABLE`, `GPS_INACCURATE`, `INACTIVE_EMPLOYEE`, `DEVICE_NOT_ALLOWED` or `NO_ASSIGNMENT`).

---

## 7. Interaction viewpoint

### 7.1 Punch-in with geofence validation (UC-01) — DE-API-05, DE-AND-03/04

```mermaid
sequenceDiagram
    autonumber
    actor E as Employee
    participant A as Android App
    participant L as LocationService
    participant API as API /punches
    participant PS as PunchService
    participant AS as AttendanceService
    participant DB as PostgreSQL
    E->>A: Tap Punch In
    A->>L: getCurrentLocation(HIGH_ACCURACY, 20 s)
    L-->>A: lat, lng, accuracy, isMock
    A->>A: Local pre-check: distance to site vs radius, accuracy
    alt pre-check fails and policy is BLOCK
        A-->>E: Refused with reason, no request sent
    else pre-check passes or policy allows
        A->>API: POST /punches with client_uuid, device_time, mono_ms, position
        API->>PS: ingest(punch, user)
        PS->>DB: SELECT punch WHERE client_uuid
        alt already exists
            PS-->>API: DUPLICATE, return stored result
        else new
            PS->>PS: event_time = server now
            PS->>DB: Resolve assignment and site valid at date
            PS->>PS: Server geofence and accuracy check, mock flag
            PS->>PS: Coherence BR-20 to BR-23 against open day
            PS->>DB: INSERT punch, immutable
            PS->>AS: on_punch(employee, event_time)
            AS->>DB: Upsert attendance_day with status PRESENT
            PS-->>API: ACCEPTED or ACCEPTED_WITH_ANOMALY
        end
        API-->>A: 201 with day summary
        A-->>E: Status Present at server time
    end
    Note over A,API: If the network is down, the punch goes to the Room queue, see 7.4
```

### 7.2 Manual punch-out and daily calculation (UC-02) — DE-API-06, DE-ENG

```mermaid
sequenceDiagram
    autonumber
    actor E as Employee
    participant A as Android App
    participant PS as PunchService
    participant AS as AttendanceService
    participant EN as Engine
    participant DB as PostgreSQL
    E->>A: Tap Punch Out
    A->>PS: POST /punches with type OUT
    PS->>DB: INSERT punch
    PS->>AS: on_punch
    AS->>DB: Load effective punches, schedule inputs, rule set, holidays, absences
    AS->>EN: compute_day(inputs)
    EN-->>AS: DayResult with indicators and anomalies
    AS->>DB: UPSERT attendance_day, sync anomaly rows
    opt OT candidate above 0 and validation required
        AS->>DB: set validation_status PENDING
    end
    AS-->>PS: day summary
    PS-->>A: 201 EXITED with net time
```

### 7.3 Automatic exit: device detection and server safety close (UC-03, UC-12) — DE-AND-06/07, DE-JOB-01

```mermaid
sequenceDiagram
    autonumber
    participant OS as Android Geofencing
    participant M as AutoExitMonitor
    participant L as LocationService
    participant API as API
    participant J as Worker SafetyCloseJob
    participant DB as PostgreSQL
    OS->>M: GEOFENCE_TRANSITION_EXIT
    M->>M: Record first_out mono time, start grace timer
    loop Every 2 to 3 min until grace delay elapsed
        M->>L: getCurrentLocation
        L-->>M: position
        alt back inside zone
            M->>M: Cancel, no exit
        else outside with good accuracy
            M->>M: confirmations += 1
        end
    end
    alt confirmations reach N and grace elapsed
        M->>API: POST /punches type OUT source AUTO_GEOFENCE with auto_exit_meta
    else insufficient or inaccurate data
        M->>API: POST /punches OUT AUTO_GEOFENCE flagged uncertain
    end
    Note over OS,M: If the OS kills the app or permission is denied, nothing is sent
    J->>DB: Every 15 min, find open days past max_close_time
    J->>DB: INSERT punch OUT source AUTO_SAFETY_CLOSE at time per policy
    J->>DB: Recalculate, add anomalies UNCLOSED and AUTO_EXIT_UNCERTAIN
```

### 7.4 Offline queue and deferred sync (UC-05) — DE-AND-04/05, DE-API-05

```mermaid
sequenceDiagram
    autonumber
    participant A as Android App
    participant R as Room queue
    participant W as SyncWorker
    participant API as API /punches/sync
    participant PS as PunchService
    A->>A: Punch while offline, network error or timeout
    A->>R: INSERT pending_punch with client_uuid, device_time, mono_ms, boot_count
    A-->>A: UI shows Present, pending sync
    Note over W: WorkManager constraint NETWORK_CONNECTED satisfied
    W->>R: SELECT pending ORDER BY mono_ms
    W->>API: POST batch items plus sync_mono_ms and sync_boot_count
    loop each item in order
        API->>PS: ingest with offline flag
        PS->>PS: event_time estimated per BR-24
        PS->>PS: Geofence, coherence, max-age checks
    end
    API-->>W: per-item results
    W->>R: Mark synced or keep with error for retryable failures
    W-->>A: Refresh today status
```

### 7.5 Anomaly correction with audit (UC-09) — DE-API-07/10

```mermaid
sequenceDiagram
    autonumber
    actor HR
    participant WEB as Web SPA
    participant CS as CorrectionService
    participant AU as AuditService
    participant AS as AttendanceService
    participant DB as PostgreSQL
    HR->>WEB: Open anomaly day, choose Add missing OUT at 17:00, enter reason
    WEB->>CS: POST /attendance-days/id/corrections
    CS->>CS: Check role, scope, period not locked, reason present
    CS->>DB: INSERT correction with old_value, new_value, reason, user
    CS->>AU: record entity, old, new, user, reason, ip
    AU->>DB: INSERT audit_log
    CS->>AS: recalculate day
    AS->>DB: UPSERT attendance_day, resolve anomaly MISSING_OUT
    CS-->>WEB: updated day
    Note over DB: The raw punch table is never updated
```

### 7.6 Two-level overtime validation (UC-10) — DE-API-08

```mermaid
sequenceDiagram
    autonumber
    actor MG as Manager
    actor HR
    participant V as ValidationService
    participant DB as PostgreSQL
    MG->>V: POST ot-validations decision APPROVE minutes 45 comment
    V->>V: Check scope, day in PENDING, minutes at most candidate
    V->>DB: INSERT ot_validation level 1, day becomes MANAGER_APPROVED, audit
    HR->>V: POST ot-validations decision APPROVE
    V->>DB: INSERT ot_validation level 2, day becomes HR_APPROVED
    V->>DB: ot_retained_min = 45, recategorise, audit
```

### 7.7 Recalculation after a schedule or rule change — DE-API-06, DE-JOB-02

1. A change to a schedule, schedule assignment, rule set, absence or holiday calls `RecalcPlanner.impacted(change)`. This computes the set of `(employee_id, work_date)` pairs in the affected, unlocked period.
2. The pairs are inserted into `recalc_queue` (deduplicated).
3. The worker job `drain_recalc_queue` (every minute) or an inline call (≤ 50 items) recomputes each day. Because `attendance_day.input_hash` is stored, unchanged inputs are skipped (idempotent, BR-25).

---

## 8. State dynamics viewpoint

### 8.1 Attendance day status — DE-API-06

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED: nightly job creates expected days
    SCHEDULED --> PRESENT: IN accepted
    SCHEDULED --> ABSENT: no punch after expected_out plus grace
    SCHEDULED --> EXCUSED: absence or holiday
    PRESENT --> CLOSED: OUT accepted
    PRESENT --> TO_REVIEW: safety close or uncertain auto-exit
    CLOSED --> TO_REVIEW: blocking anomaly
    CLOSED --> VALID: no blocking anomaly and no OT pending
    CLOSED --> PENDING_VALIDATION: OT requires validation
    TO_REVIEW --> CLOSED: correction resolves anomalies
    ABSENT --> CLOSED: correction adds punches
    PENDING_VALIDATION --> VALID: final decision taken
    VALID --> LOCKED: period locked
    LOCKED --> VALID: period reopened, audited
```

The mobile status shown to the employee (SRS §10.2) is a projection: `SCHEDULED/ABSENT → NOT_PUNCHED`, `PRESENT → PRESENT`, `CLOSED/VALID/PENDING_VALIDATION/LOCKED → EXITED`, `TO_REVIEW → ANOMALY`.

### 8.2 Anomaly lifecycle — DE-API-07

```mermaid
stateDiagram-v2
    [*] --> OPEN: detected by engine or punch module
    OPEN --> RESOLVED: correction fixes the cause
    OPEN --> DISMISSED: HR dismisses with reason
    OPEN --> AUTO_CLEARED: recalculation no longer detects it
    RESOLVED --> OPEN: correction reverted
    DISMISSED --> OPEN: reopened
```

Severity: `BLOCKING` (`MISSING_IN`, `MISSING_OUT`, `UNCLOSED`, `INCOHERENT_SEQUENCE`, `AUTO_EXIT_UNCERTAIN`, `ABSENT`) blocks the `VALID` status. `WARNING` (`OUT_OF_ZONE` accepted, `GPS_INACCURATE`, `CLOCK_DRIFT`, `OFFLINE_LATE_SYNC`, `NO_SCHEDULE`, `MOCK_LOCATION`) needs review but does not block. As built, the severity per code is fixed in the engine (`BLOCKING_CODES`); a per-rule-set severity was not needed by H-B.

As built: an anomaly that disappears after a correction becomes `RESOLVED` with the corrector as `resolved_by`; one that disappears after any other recalculation becomes `AUTO_CLEARED`. A `DISMISS_ANOMALY` correction sets `DISMISSED`; reverting it reopens the anomaly.

### 8.3 Overtime validation — DE-API-08

```mermaid
stateDiagram-v2
    [*] --> NOT_REQUIRED: ot_candidate is 0 or validation AUTOMATIC
    [*] --> PENDING: ot_candidate above 0 and REQUIRES_VALIDATION
    PENDING --> MANAGER_APPROVED: level 1 approve or adjust
    PENDING --> MANAGER_REJECTED: level 1 reject
    PENDING --> APPROVED: HR (single level, or overriding with reason)
    PENDING --> REJECTED: HR
    MANAGER_APPROVED --> APPROVED: HR confirms
    MANAGER_APPROVED --> REJECTED: HR overrides with reason
    MANAGER_REJECTED --> APPROVED: HR overrides with reason
    MANAGER_REJECTED --> REJECTED: HR confirms
    APPROVED --> PENDING: recalculation changes the candidate
```

If a recalculation changes `ot_candidate`, previous decisions are kept for audit and the workflow restarts.

As built: the final states are named `APPROVED` and `REJECTED` (the v1.0 draft said `HR_APPROVED` / `HR_REJECTED`). A final decision sets `ot_retained_min` (0 on rejection), fills `ot_retained_by_category` by spreading the retained minutes over the candidate categories in proportion (largest remainders), and turns the day from `PENDING_VALIDATION` into `VALID`. HR must give a comment to adjust, to reject, or not to follow the manager's decision. Validation is refused on days not in `PENDING_VALIDATION` and on locked days.

---

## 9. Algorithm viewpoint

### 9.1 Schedule resolution — DE-ENG-01 (FR-PLN-05)

```python
def resolve_schedule(emp, day, ctx) -> ResolvedDay | None:
    if ctx.absence(emp, day):             return ResolvedDay.excused(ctx.absence(emp, day))
    if (x := ctx.exception(emp, day)):    return from_exception(x, day, ctx.tz)
    for target in (("EMPLOYEE", emp.id), ("TEAM", ctx.team_of(emp, day)), ("SITE", ctx.site_of(emp, day))):
        sa = ctx.schedule_assignment(target, day)       # valid_from <= day <= valid_to
        if sa:
            sd = pick_schedule_day(sa, day)             # weekday, or rotation for SHIFT
            if sd and sd.working:
                return build(sd, day, ctx.tz, holiday=ctx.is_holiday(day))
            return ResolvedDay.rest(day, holiday=ctx.is_holiday(day))
    return None                                         # NO_SCHEDULE
```

- **SHIFT rotation:** `rotation_index = ((day − rotation_anchor).days // days_per_slot) % n_slots` selects the schedule day for teams on 06–14 / 14–22 / 22–06.
- `build()` sets `expected_in = combine(day, start)` and `expected_out = combine(day + 1 if end <= start else day, end)` in the site time zone, which handles midnight crossing (T10).
- VARIABLE: `expected_in` = start of the arrival window. Lateness is measured against `arrival_window_end` and `target` = `target_minutes`.

### 9.2 Punch attachment and pairing — DE-ENG-02, DE-ENG-07

```python
def attach(punch, emp, ctx) -> date:
    # candidate days: local date of the event and the day before (night shifts)
    for d in (local_date(punch.event_time) - 1, local_date(punch.event_time)):
        rd = resolve_schedule(emp, d, ctx)
        if rd and rd.expected_in - EARLY_WINDOW <= punch.event_time <= rd.expected_out + ctx.rules.max_shift:
            return d
    open_day = ctx.open_day(emp)                 # an OUT closes the currently open day
    if punch.type == "OUT" and open_day: return open_day.work_date
    return local_date(punch.event_time)          # BR-12 fallback, no schedule

def pair(punches, rules):                        # punches sorted by event_time
    pairs, anomalies, open_in = [], [], None
    for p in punches:
        if p.type == "IN":
            if open_in and (p.t - open_in.t).seconds <= rules.duplicate_window_sec:
                anomalies.append(("DUPLICATE", p)); continue
            if open_in:
                anomalies.append(("MISSING_OUT", open_in))
            open_in = p
        else:  # OUT
            if not open_in:
                anomalies.append(("MISSING_IN", p)); continue
            if p.t < open_in.t:
                anomalies.append(("INCOHERENT_SEQUENCE", p)); continue   # BR-20
            pairs.append((open_in, p)); open_in = None
    if open_in: anomalies.append(("MISSING_OUT", open_in))
    return pairs, anomalies
```

### 9.3 Daily calculation — DE-ENG-03/04 (BR-01…BR-14)

```python
def compute_day(rd: ResolvedDay | None, pairs, rules: RuleSet) -> DayResult:
    if not pairs:
        return DayResult.absent(rd) if rd and rd.working else DayResult.empty(rd)
    actual_in, actual_out = pairs[0][0].t, pairs[-1][1].t
    gross = sum(minutes(o.t - i.t) for i, o in pairs)                        # BR-03, BR-23
    brk   = break_applied(rd, gross, rules)                                   # BR-04
    net   = gross - brk                                                       # BR-05
    if rd is None or not rd.working:                                          # FR-CAL-10, BR-14
        target = late = early = after_end = 0
        surplus = net
    else:
        target  = rd.target_minutes                                           # BR-06
        late    = max(0, minutes(actual_in - rd.late_ref))                    # BR-01
        early   = max(0, minutes(rd.expected_out - actual_out))               # BR-02
        surplus = max(0, net - target)                                        # BR-08
        after_end = max(0, minutes(actual_out - rd.expected_out))             # BR-09
    late_ret  = retained(late,  rd.tol_late  if rd else 0, rules.late_mode)
    early_ret = retained(early, rd.tol_early if rd else 0, rules.late_mode)
    normal    = min(net, target)                                              # BR-07
    candidate = surplus if rules.overtime_mode == "NET_SURPLUS" else after_end  # BR-10
    if candidate < (rd.ot_threshold if rd else 0):
        candidate = 0
    by_cat = categorize(candidate, pairs, rd, rules)                          # BR-13
    retained_ot = candidate if rules.ot_validation == "AUTOMATIC" else None   # BR-11, filled by workflow
    return DayResult(...)
```

- `rd.late_ref` = `expected_in` (FIXED/SHIFT) or `arrival_window_end` (VARIABLE).
- `retained(x, tol, FULL) = 0 if x <= tol else x`; `retained(x, tol, MINUS_TOLERANCE) = max(0, x - tol)`.

**Categorisation (BR-13).** The overtime minutes are located on the timeline:

- In `AFTER_SCHEDULED_END` mode, they are the minutes worked after `expected_out`.
- In `NET_SURPLUS` mode, they are the **last** `candidate` minutes worked, counted backwards from `actual_out`.

Each minute is then classified by day kind (`HOLIDAY` > `REST` > `WORKDAY`, taken from the calendar date of that minute) and band (`NIGHT` if the local time falls inside `[night_start, night_end)`, otherwise `DAY`). The minutes are summed per `premium_category.code`, and the category's `premium_pct` is attached to each total.

**Worked golden example (T13).** Schedule 08:30–16:30, break 30, actual 08:42–17:48, `NET_SURPLUS`, threshold 0:
- `gross` = 546
- `brk` = 30
- `net` = 516 (8 h 36)
- `target` = 480 − 30 = 450 (7 h 30)
- `late` = 12
- `early` = 0
- `normal` = 450
- `surplus` = 66 (1 h 06)
- `after_end` = 78 (1 h 18)
- `candidate` = 66, all in the day band (16:42–17:48) on a workday → category `WORKDAY_DAY` at +25 %.

### 9.4 Automatic exit heuristic (device) — DE-AND-06

```
on GEOFENCE_EXIT(site):
    first_out = elapsedRealtime(); confirmations = 0
    start ForegroundService("Monitoring departure")        // allowed because a geofence event started it
    repeat every sample_interval (default 150 s) until elapsed >= grace (default 10 min):
        fix = currentLocation(HIGH_ACCURACY, 20 s)
        if fix == null: continue
        if distance(fix, site) <= site.radius + min(fix.accuracy, 50): cancel(); stop   // re-entered → T06
        if fix.accuracy <= rules.gps_max_accuracy_m: confirmations += 1
    certain = confirmations >= rules.auto_exit_confirmations
    send OUT(source=AUTO_GEOFENCE, mono_ms=first_out, meta={confirmations, certain})
```

Server side, an `AUTO_GEOFENCE` punch whose `certain` is false adds `AUTO_EXIT_UNCERTAIN`. The punch's `event_time` is derived from `first_out` with the same monotonic-delta method as BR-24, so the exit is dated to when the employee actually left.

### 9.5 Safety close — DE-JOB-01 (FR-EXT-05/06)

```python
every 15 min, with pg_advisory_lock("safety_close"):
    for day in open_days():                                  # an open IN, not locked, last 3 days
        limit = max_close_at(day) if max_close_at(day) > open_in else open_in + rules.max_shift
        if now() < limit: continue
        if rules.safety_close_policy == "NONE":
            recalculate(day)                                 # MISSING_OUT → TO_REVIEW
            continue
        t = {"PLANNED_END": day.expected_out or limit,
             "LAST_KNOWN_INSIDE": last_punch_inside_zone(day) or limit}[rules.safety_close_policy]
        insert_punch(OUT, source="AUTO_SAFETY_CLOSE", event_time=clamp(t, open_in, limit),
                     anomaly_code="UNCLOSED,AUTO_EXIT_UNCERTAIN",
                     client_uuid=uuid5(NS, f"safety:{day.id}"))   # deterministic → no duplicates
        recalculate(day)                                     # punch flags become day anomalies
```

The calculator uses the same limit: an open day stays `PRESENT` until then (sprint 3).

### 9.6 Geofence check — DE-ENG-06

```python
def haversine_m(lat1, lng1, lat2, lng2):
    R = 6_371_000
    p1, p2 = radians(lat1), radians(lat2)
    dphi, dl = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dphi/2)**2 + cos(p1)*cos(p2)*sin(dl/2)**2
    return 2 * R * asin(sqrt(a))

def check(site, fix, rules) -> GeoResult:
    if fix is None:                          return GeoResult("GPS_UNAVAILABLE")
    if fix.accuracy > rules.gps_max_accuracy_m: return GeoResult("GPS_INACCURATE")
    d = haversine_m(site.lat, site.lng, fix.lat, fix.lng)
    return GeoResult("INSIDE" if d <= site.radius_m else "OUT_OF_ZONE", distance=d)
```

The policy mapping (`BLOCK` / `REFUSE` → HTTP 422; `ACCEPT_WITH_ANOMALY` → store + anomaly) is applied in `PunchService`. The site-level `out_of_zone_policy` overrides the rule-set default.

### 9.7 Event-time estimation — DE-ENG-07 (BR-24)

```python
def event_time(p, batch, received_at, rules):
    if not p.offline:
        t = received_at
    elif p.boot_count == batch.sync_boot_count and batch.sync_mono_ms >= p.mono_ms:
        t = received_at - ms(batch.sync_mono_ms - p.mono_ms)          # reliable, clock-independent
    else:
        drift = received_at - batch.device_time_at_sync
        t = p.device_time + drift                                     # best effort
        flag(p, "CLOCK_DRIFT")
    if abs(p.device_time - t) > rules.clock_drift_threshold: flag(p, "CLOCK_DRIFT")
    if received_at - t > hours(rules.offline_max_age_h):           flag(p, "OFFLINE_LATE_SYNC")
    return t
```

---

## 10. Resource and deployment viewpoint

### 10.1 Environments — DE-ARC-04

| Env | Purpose | Notes |
|---|---|---|
| `dev` | Local development | `docker compose up`, hot reload, seeded demo data, Swagger enabled. |
| `demo` | Jury / H-B demonstration | Single VPS, HTTPS (Caddy automatic TLS), demo dataset, Android APK pointing to it. |
| `prod` (future) | H-B operations | Same images; managed backups; CNDP formalities completed. |

### 10.2 Configuration

All configuration is supplied through environment variables (`pydantic-settings`): `DATABASE_URL`, `JWT_SECRET`, `JWT_ACCESS_TTL=900`, `JWT_REFRESH_TTL=2592000`, `CORS_ORIGINS`, `DEFAULT_TZ=Africa/Casablanca`, `EXPORT_DIR`, `LOG_LEVEL`. Business parameters live in the **database** (rule sets), not in environment variables (CON-3).

### 10.3 Scheduled jobs — DE-JOB

| ID | Job | Schedule | Purpose |
|---|---|---|---|
| DE-JOB-01 | `safety_close` | every 15 min | FR-EXT-05/06 |
| DE-JOB-02 | `drain_recalc_queue` | every 1 min | FR-CAL-07 |
| DE-JOB-03 | `nightly_close_day` + `expire_scheduled` | 02:00 local and at start-up; every 15 min | Queue yesterday and today for every active employee (creates the `SCHEDULED` days); queue `SCHEDULED` days whose planned end passed (they become `ABSENT`). |
| DE-JOB-04 | `retention` | weekly (Sun 03:30) | Clear the positions of punches and refused attempts older than `POSITION_RETENTION_MONTHS` (default 12) through the `SECURITY DEFINER` function `anonymise_positions()`, since the API role cannot update punches (NFR-LEG-04). |
| DE-JOB-05 | `backup` | daily 03:00 | Separate `backup` container: `pg_dump -Fc` to a volume, 30-day rotation, `restore.sh` (NFR-REL-03). See [TECHNICAL.md](TECHNICAL.md) §5. |

### 10.4 Observability

The API writes structured JSON logs with a request ID. The `/health` endpoint reports liveness and DB readiness. The worker logs one line per job run with counts. Sensitive data (tokens, PINs) is never logged.

---

## 11. Security design

| ID | Mechanism | Requirements |
|---|---|---|
| DE-SEC-01 | JWT access tokens (15 min, HS256 or RS256) with claims `sub`, `company_id`, `roles` and `scope_version`; refresh tokens are opaque, stored hashed and rotated on each use; revocation on logout or deactivation. | NFR-SEC-02, FR-AUT-01/02 |
| DE-SEC-02 | Passwords/PINs hashed with Argon2id (`argon2-cffi`). Login rate limit: 5 attempts per 5 min per login and IP. | NFR-SEC-02/07 |
| DE-SEC-03 | Authorisation dependencies: `require_roles(...)` + `scope_filter(query, user)`. The scope filter is applied in the **repository layer** so that no query can bypass it. | FR-AUT-03/04, NFR-SEC-03 |
| DE-SEC-04 | Device binding: `(employee, device_uid)` must be `ACTIVE`. A new device creates a `PENDING` device that HR/Admin approves (configurable auto-approve for the first device). | FR-AUT-05 |
| DE-SEC-05 | Server-authoritative time and server-side geofence; mock-location flag; device time kept only for audit. | CON-5, NFR-SEC-05 |
| DE-SEC-06 | Immutability: the DB role used by the app has no `UPDATE`/`DELETE` on `punch` and `audit_log`. | DR-01, NFR-SEC-04 |
| DE-SEC-07 | Android: tokens in EncryptedSharedPreferences; Room encrypted with SQLCipher (key in Android Keystore); network security config restricts the app to HTTPS; certificate pinning is optional for prod. | NFR-SEC-06 |
| DE-SEC-08 | Privacy by design: location is requested only on a punch action and during the auto-exit window while `PRESENT`; no continuous tracking; a consent screen stores `consent_at`; retention job (DE-JOB-04). | NFR-LEG-01…04 |
| DE-SEC-09 | Standard web protections: CORS allow-list, Pydantic input validation, parameterised SQL (ORM), security headers at the proxy, dependency audit (`pip-audit`, `npm audit`). | NFR-SEC-01/03 |

---

## 12. Test design

| Level | Scope | Tooling | Key cases |
|---|---|---|---|
| Unit — engine | DE-ENG-01…07 as pure functions | `pytest`, `hypothesis` (property tests: `net ≤ gross`, `normal + surplus = net`, reproducibility) | T13 golden case; tolerance modes; midnight crossing; categorisation; BR-24 cases. Target ≥ 90 % coverage. |
| Integration — API | Routers + services + a real PostgreSQL | `pytest` + `httpx.AsyncClient` + Testcontainers or a compose test DB | Auth/RBAC (T21); punch policies (T07, T08); idempotency (T09); corrections and audit (T17); validation (T16); recalculation (T18). |
| Scenario | Engine scenarios and API integration tests named `test_tNN_*` | `tests/scenarios/`, `tests/integration/`; `tests/test_acceptance_index.py` fails if a T01–T21 has no test | T01–T21 (the [RTM](RTM.md) links each test to its requirements; T06 is the Android `GraceSamplerTest`). |
| Web | Components and flows | Vitest + React Testing Library; a test checks that every translation key used exists. The planned Playwright smoke test was replaced by the manual demo script (sprint 4 decision). | Correction and validation dialogs, filters ↔ URL, dashboard. |
| Android | ViewModels, repositories, sync, auto-exit | JUnit + Turbine; instrumented tests with a **mock location provider** and `WorkManagerTestInitHelper` | Punch in/out; offline queue then sync; T06 grace delay; mock-location flag. |
| Manual demo | Full chain | Demo script in the user guide | Web setup → Android punches → sync → calculation → dashboard → export. |

Test data comes from the [SRS §9](../srs/SRS.md#9-demonstration-dataset) demonstration dataset (EMP-001…EMP-010, 6 sites).

---

## 13. Design rationale

| ADR | Decision | Alternatives considered | Rationale |
|---|---|---|---|
| ADR-01 | **FastAPI** for the API | Laravel, Spring Boot, NestJS, Django | Chosen by the team. Async and fast, with automatic OpenAPI (NFR-MNT-02), Pydantic validation, and Python for a readable, testable engine. |
| ADR-02 | **Separate raw punches from computed days** (`punch` immutable, `attendance_day` derived) | Store computed values on the punch | Required by [R1] §6. Enables auditability, recalculation after rule changes (FR-CAL-07) and reproducibility (BR-25). |
| ADR-03 | **Pure calculation engine** with rule sets in the DB | Rules in code or config files | No hard-coded hours ([R1] §4, §7). The same engine serves every site and team. Easy to unit-test. |
| ADR-04 | **Device geofencing + server safety close** for auto-exit | Continuous background GPS; server-only | Android restricts background location ([R1] §5). Geofencing is battery-friendly, and the server job guarantees no day stays open (T05). |
| ADR-05 | **Monotonic-clock event-time estimation** for offline punches | Trust device time; reject offline punches | The phone clock can be changed. `elapsedRealtime` deltas are clock-independent and give server-consistent times ([R1] §9). |
| ADR-06 | **Both overtime values stored** (`surplus_net_min`, `after_end_min`) with a configurable `overtime_mode` | Single computed value | Answers the [R1] §8 design question explicitly, with no ambiguous result. Switching policy only needs a recalculation. |
| ADR-07 | **Versioned rule sets** | Mutable single row | Recalculating a past period uses the rules that were in force then (FR-CAL-08). Changes are auditable. |
| ADR-08 | **Corrections as overlay records** | Edit punches in place | Keeps the original, new value, user, date and reason ([R1] §6); corrections can be reverted. |
| ADR-09 | **Haversine by default, PostGIS optional** | PostGIS mandatory | Simpler set-up for the prototype. The circle geofences need no spatial index at this scale. |
| ADR-10 | **Engine arithmetic in UTC, whole minutes** (instants floored to the minute) | Local wall-clock arithmetic | Python compares and subtracts datetimes that share one `ZoneInfo` by wall-clock time. That is wrong across Morocco's Ramadan clock changes (a 22:00–06:00 night on 14–15 Feb 2026 lasts 9 h). Added in sprint 2. |
| ADR-11 | **Schema additions to §5.2** (sprint 2) | Keep the §5.2 schema and hard-code the missing options | The SRS rules need columns the ER model lacks. `rule_set` gains `below_threshold_policy`, `no_schedule_policy`, `holiday_work_mode`, `daily_max_normal_min`, `manager_can_correct` and `attach_early_min`. `schedule` gains `rotation_slots`, `rotation_slot_days` and `active`. `schedule_exception` gains `team_id` (employee *or* team) and tolerances. `attendance_day` gains `early_retained_min`, `untracked_surplus_min`, `schedule_version` and `rule_set_id`. |
| ADR-12 | **Recalculation: inline for punches, queue + worker otherwise** | Inline for every change (SDD §7.7 "≤ 50 items") | A punch recalculates its day in the request. Planning and rule changes enqueue the affected days, capped at a 62-day horizon unless requested explicitly. A separate `worker` process drains the queue every minute under a PG advisory lock, so API requests stay fast. `input_hash` is the SHA-256 of the engine input (everything except the clock). |
| ADR-13 | **Pairing corrections** to §9.2 | Pseudocode as written | Gaps use `total_seconds()`. A second IN outside the debounce window flags the open IN `MISSING_OUT` and the new IN `INCOHERENT_SEQUENCE` (BR-21). A trailing IN is an open day (`PRESENT`) until `max_shift_minutes` have passed, then `MISSING_OUT`. |
| ADR-14 | **One ingest pipeline for online and offline punches** (sprint 3) | Separate code for `/punches/sync` | `event_time` is computed first (pure `engine.eventtime`, BR-24), then the site of the assignment valid on the *event* date (T12), the policies and the coherence check (pure `engine.ingest`). Punch-level anomaly codes are stored on the punch and copied into the day's anomalies by the calculator, so they stay reproducible. A debounced duplicate is answered with the earlier punch and not stored. |
| ADR-15 | **Per-item sync results, always HTTP 200** (sprint 3) | Fail the whole batch on the first refusal | A refused offline punch (e.g. out of zone under `BLOCK`) must not block the punches queued after it. Each item is committed on its own; the app removes accepted and duplicate items and keeps refused ones, with the reason, in its history. |
| ADR-16 | **Safety-close policies `PLANNED_END`, `LAST_KNOWN_INSIDE`, `NONE`** (sprint 3) | SRS v1.0 `LAST_KNOWN_POSITION`, `MAX_CLOSE_TIME` | The server only knows positions from punches, so "last known position" is the last punch inside the zone. `NONE` lets a company review forgotten exits without any invented time. The SRS FR-EXT-06 was amended. |
| ADR-17 | **Auto-exit backstop re-registers the geofence with an initial EXIT trigger** (sprint 3) | Worker reads the position and starts the sampler itself | Android 12+ forbids starting a foreground service from a background worker, and a worker may run for 10 minutes at most. A geofence event is an allowed start, so the worker only re-adds the geofence; if the phone is already outside, the OS raises EXIT at once. The same call restores the geofence after a reboot. |
| ADR-18 | **Offline queue: Room + SQLCipher, one JSON payload per punch** (sprint 3) | Plain Room; one column per field | The payload is the exact §6.3 request, so every FR-PNT-01 field is kept as captured. The SQLCipher passphrase is random and stored in Keystore-backed encrypted preferences (DE-SEC-07). Rows are tagged with the employee: after another login on the same phone, they are never sent under the wrong account. |
| ADR-19 | **Corrections applied over raw punches inside the engine input** (sprint 4) | Store corrected copies of punches; edit punches | `punch` is insert-only for the API role. A pure `effective_punches(raw, corrections)` keeps the overlay testable and reproducible, and applying it before day attachment lets an adjusted time move a punch to the right day. An added punch is a real `HR_CORRECTION` row so that anomalies can reference it. |
| ADR-20 | **Exports with openpyxl (XLSX) and reportlab (PDF)** (sprint 4) | WeasyPrint (HTML → PDF), LibreOffice conversion | Both are pure Python wheels: no system packages in the API image. One report model (title, metadata, header, rows with typed durations) feeds three renderers; Excel cells are real `[h]:mm` durations, the CSV is UTF-8 with BOM and `;` for French Excel. |
| ADR-21 | **Retained overtime per category stored on the day** (`ot_retained_by_category`, sprint 4) | Recompute from validations at report time | The final decision may keep fewer minutes than the candidate. Spreading them once (largest remainders, deterministic) keeps the candidate categories intact and makes exports and dashboards simple sums. |
| ADR-22 | **Rule-set versions with an `effective_from` date** (sprint 4) | Versions effective only from their creation | T18 requires a rule change to recalculate the open period. A version may apply from a past date; the days since are re-queued, and locked months are skipped by the planner. Days keep the version they were calculated with. |
