# Sprint 1 report — Foundations

| Item | Value |
|---|---|
| Sprint | 1 of 4 (planned 2026-10-05 → 2026-10-16) |
| Goal | *"An employee created on the Web can punch from Android, and the punch is stored."* |
| Milestone | M1 — walking skeleton `v0.1.0` |
| Outcome | **Goal met.** The whole chain has been demonstrated: Web → API → DB → Android → punch stored. |

## 1. M1 exit criteria

| Criterion (SDP §4.4) | Result | Evidence |
|---|---|---|
| `docker compose up` works | ✔ | db + api (migrations run at start-up) + web; `/api/v1/health` returns `ok`. |
| Login; CRUD of companies, sites and employees (API + Web) | ✔ | Also teams, assignments, users and manager scopes. 61 API tests; the Web builds, 9 UI tests. |
| An Android login plus a GPS punch is stored in the DB | ✔ | Emulator run on 2026-09-30: an OUT at Siège Rabat was stored with distance 0.2 m, accuracy 5 m, device, monotonic clock and server time. A punch from ~1 km away was stored with `OUT_OF_ZONE`. |
| CI green | ◐ | The workflows are written and every check passes locally. They run on GitHub once the repository is created (see §5). |

## 2. Delivered

- **API**
  - Auth for web and mobile: short-lived JWTs, rotated refresh tokens with reuse detection, rate-limited login, Argon2id.
  - Roles and company/manager scoping, enforced in the repository layer.
  - Organisation CRUD with an audit trail and no hard deletes.
  - Walking-skeleton `POST /punches` (idempotent on the client UUID) and `GET /me/today`.
- **Database**
  - Alembic migrations for the sprint 1 tables, including the full `punch` schema.
  - Exclusion constraints that stop overlapping principal assignments.
  - A least-privileged `app_rw` role that cannot modify `punch` or `audit_log`.
- **Web (React + MUI, French)**
  - Login and session restore, a layout that shows only what each role may use, and role guards.
  - Screens for companies, sites (map picker with a radius circle), employees (assignments tab, one-time PIN display), teams (members) and users (manager scope).
- **Android (Kotlin, Compose, Hilt)**
  - Login with an encrypted token store and refresh on 401.
  - Home screen with today's site and a status colour.
  - Punch In/Out with a one-shot high-accuracy GPS fix and a location-permission explanation.
- **Delivery**
  - README with install, seed and test instructions (D4).
  - Idempotent seed script.
  - GitHub Actions workflows: backend, web and android, with an OpenAPI drift check and the engine coverage gate.
  - Dependabot configuration.

## 3. Metrics

| Metric | Target | Actual |
|---|---|---|
| Backend tests | — | 61 passed |
| Backend coverage | ≥ 70 % | 92 % |
| Engine coverage (`app/engine`) | ≥ 90 % | 100 % (`geo.py`) |
| Web tests | — | 9 passed; lint and type-check clean |
| Android unit tests | — | 14 passed; ktlint clean |
| Acceptance tests T01–T21 | 0 at M1 | 0 (a T21 slice and T09 idempotency already covered by API tests) |

The requirement-level status is in [RTM §4](../RTM.md#4-implementation-status).

## 4. Deviations from the plan

| Topic | Plan | What was done | Reason |
|---|---|---|---|
| DB access | Async SQLAlchemy + asyncpg | Synchronous SQLAlchemy + psycopg 3 | Simpler tests, migrations, seeds and scheduler jobs; performance is not an issue at H-B's scale. |
| Android toolchain | — | AGP 9.4 (built-in Kotlin), Gradle 9.7, Kotlin 2.4, **compileSdk 37**, targetSdk 36, minSdk 26 | Current AndroidX/OkHttp releases require compileSdk 37. Runtime behaviour stays at API 36. |
| Android static analysis | ktlint + detekt | ktlint only | detekt 1.23 does not support Kotlin 2.2+, and detekt 2 is still alpha. To be revisited when detekt 2 is stable. |
| Out-of-zone / no-GPS punches | Blocking policies in sprint 3 | Accepted and **flagged** (`OUT_OF_ZONE`, `GPS_UNAVAILABLE`, `MOCK_LOCATION`) | Matches the default `ACCEPT_WITH_ANOMALY` behaviour; `BLOCK`/`REFUSE` arrive with the rule sets. |
| Mobile status | From attendance days | Provisional rule from the last punch (24 h window) | Attendance days are introduced in sprint 2. |
| Demo emails | — | `*.example` domains | Reserved for documentation (RFC 2606); the `.local`/`.test` domains are rejected by e-mail validation. |

## 5. Open actions

| # | Action | Owner |
|---|---|---|
| 1 | Create the private GitHub repository, push, protect `main` (required checks: backend, web, android), and create the Projects board, labels and Daily log discussion (SDP §5.1). | Intern |
| 2 | Tag `v0.1.0` once CI is green on GitHub; attach the debug APK. | Intern |
| 3 | Real GPS coordinates and radius for at least one H-B site (A5); replace the seed coordinates. | H-B PO |
| 4 | Answers to the SRS §10.4 open points (premiums, radius per site type, manager corrections, 12/24 h guard shifts, religious holidays). These are needed before the sprint 2 engine work. | H-B PO / HR |
| 5 | Test a punch on a physical Android phone (A4). So far the chain has been tested on the emulator only. | Intern |

## 6. Risks update

- **R6 (late integration): reduced.** The three apps already work together end to end.
- **R3 (Kotlin/Compose learning curve): reduced.** The app skeleton, DI and networking are in place. Auto-exit is still the hard part (R2).
- **R1 (scope): unchanged.** Sprint 2 (engine) is the densest sprint. The descoping decision stays at M2.
