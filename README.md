# Pointage & Présence — H-B PREMIUM COPRO

An attendance system with three parts: an **Android app** for GPS punching, a **Web platform** for admin/HR/managers, and a **FastAPI + PostgreSQL API**.
Specification and design: [SRS](docs/SRS.md) · [SDD](docs/SDD.md) · [RTM](docs/RTM.md) · [SDP](docs/SDP.md).

**Status: `v1.0.0` — final delivery (sprint 4).** The system covers:

- auth (web and mobile), companies, sites with a map geofence, employees, assignments, teams, users and manager scopes
- schedules (5 types), holidays, absences, versioned rule sets (a version may apply from a past date) and the calculation engine
- punching with server-side geofence and GPS policies, coherence checks, offline sync and a log of refused attempts
- the Android app: status and schedule of the day, history, 2-week schedule, offline queue, automatic exit with a grace delay, consent and permission screens
- a server safety close for days left open, daily creation of the expected days, position retention and daily backups
- on the Web: a dashboard refreshed every minute, the anomaly queue, day detail with map and audit, corrections with revert (manager corrections confirmed by HR), two-level overtime validation, payroll month lock, raw punches on a map, employee history, and daily/monthly exports in PDF, Excel and CSV

Documentation: [user guide](docs/USER_GUIDE.md) ([PDF](docs/USER_GUIDE.pdf)) · [technical documentation](docs/TECHNICAL.md) · [demo script](docs/DEMO_SCRIPT.md) · [sprint reports](docs/sprints/).

```
backend/   FastAPI app (app/core, app/modules/*, app/engine), Alembic migrations, seeds, tests
web/       React 18 + TypeScript + MUI (Vite), typed client generated from OpenAPI
android/   Kotlin + Jetpack Compose + Hilt + Retrofit (package ma.hbpremium.pointage)
docs/      SRS, SDD, RTM, SDP, user guide, technical documentation, demo script, sprint reports
infra/db/  Postgres init script (creates the least-privileged API login)
infra/demo/   demo/production stack (Caddy, images from GHCR)
infra/backup/ daily pg_dump and restore scripts
```

## Quick start (Docker)

Requires Docker with Compose v2.

```bash
cp .env.example .env            # then set JWT_SECRET (and host ports if 5432/8000/5173 are taken)
docker compose up -d            # db + api (runs migrations) + worker + web dev server
docker compose exec api python -m seeds.seed_demo  # demo dataset (idempotent, see below)
```

| What | URL (default ports) |
|---|---|
| Web app | http://localhost:5173 |
| API health | http://localhost:8000/api/v1/health |
| Swagger UI (dev only) | http://localhost:8000/docs |
| OpenAPI JSON | http://localhost:8000/api/v1/openapi.json |

### Demo accounts (created by the seed; dev only)

| Account | Login | Secret |
|---|---|---|
| Super-Admin | `superadmin@pointage.example` | `SEED_PASSWORD` (default `ChangeMe123!`) |
| Company Admin | `admin@hb.example` | same |
| HR | `rh@hb.example` | same |
| Manager (Unité Meknès) | `manager.meknes@hb.example` | same |
| Employees (Android) | `EMP-001` … `EMP-011` | PIN `SEED_PIN` (default `123456`) |

`seeds.seed_min` creates only the accounts, 3 sites and 3 employees. `seeds.seed_demo` runs it, then adds the SRS §9 dataset:
- the 6 sites, 10 employees and a trainee without a schedule (`EMP-011`);
- all schedules and the default rule set;
- the 2026 holidays;
- one month of punches (August 2026) covering the §9.3 scenarios. The §8 reference case (T13) is `EMP-009` on 2026-08-11. Two days wait for HR review: a forgotten exit (`EMP-002`, 2026-08-19) and a safety-closed day (`EMP-007`, 2026-08-13).

The seed then calculates the attendance days. The demo rule set uses two overtime validation levels (the Meknès manager first, then HR) and lets managers correct days under HR confirmation.

The seed is idempotent but does not rewrite existing data: to get the sprint 4 scenarios on a database seeded earlier, start from an empty database (`docker compose down -v`, which deletes all local data).

The seed sites use approximate public coordinates. Replace them with the GPS points supplied by H-B before any field test. Religious holidays are estimates to confirm every year.

### Attendance recalculation and jobs

A punch or a correction recalculates its attendance day at once. Other changes (schedules, assignments, absences, holidays, rule sets, `POST /attendance/recalculate`) add the days they affect to `recalc_queue`. The `worker` service (`python -m app.jobs.runner`) runs:

- the recalculation queue, every minute;
- the **safety close**, every 15 minutes: a day still open past its limit gets an `AUTO_SAFETY_CLOSE` OUT, following the rule set's `safety_close_policy` (FR-EXT-05/06);
- the expiry of scheduled days past their end (they become absent), every 15 minutes;
- the creation of yesterday's and today's expected days, at 02:00 and at start-up;
- the anonymisation of positions older than 12 months, weekly.

Days of a locked payroll month are never recalculated. See the [technical documentation](docs/TECHNICAL.md) §4.

### Database roles

The API connects as `pointage_app`, a member of `app_rw`. This role has **no `UPDATE`/`DELETE` on `punch` and `audit_log`** (DE-SEC-06). Migrations and seeds run as the schema owner (`MIGRATIONS_DATABASE_URL`).

## Backend (without Docker)

Requires [uv](https://docs.astral.sh/uv/) and a PostgreSQL 16 server.

```bash
cd backend
uv sync
export DATABASE_URL=postgresql+psycopg://pointage:pointage@localhost:5432/pointage
uv run alembic upgrade head
uv run python -m seeds.seed_demo
uv run uvicorn app.main:app --reload
uv run python -m app.jobs.runner      # in another terminal: recalculation worker
```

Checks (the same ones CI runs):

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy app
uv run pytest --cov          # creates and migrates a throw-away <db>_test database
```

## Web

```bash
cd web
npm ci
VITE_API_PROXY_TARGET=http://localhost:8000 npm run dev   # proxies /api to the API
npm run lint && npm run typecheck && npm test && npm run build
```

The API client (`src/api/schema.d.ts`) is **generated** from the OpenAPI document. After any API change:

```bash
npm run gen:api:spec   # dump backend OpenAPI → src/api/openapi.json (uses uv)
npm run gen:api        # regenerate the TypeScript types
```

CI fails if either file is out of date.

## Android

Requires JDK 17 and the Android SDK (`local.properties` with `sdk.dir=…`, or `ANDROID_HOME`).

```bash
cd android
./gradlew testDebugUnitTest ktlintCheck
./gradlew assembleDebug                                   # app/build/outputs/apk/debug/
./gradlew installDebug                                    # to a running emulator/device
```

The API address is compiled into the app as `BuildConfig.API_BASE_URL`. The default is `http://10.0.2.2:8000/api/v1/`, which reaches the host machine from the emulator. To override it:

```bash
./gradlew installDebug -Ppointage.apiBaseUrl=http://192.168.1.20:8000/api/v1/   # phone on the LAN
```

Debug builds allow plain HTTP; release builds are HTTPS-only.

**What the app does in the background:**

- **Offline punches:** a punch that cannot reach the server is stored in an encrypted local database (Room + SQLCipher). WorkManager sends it when the network returns, and the server dates it from the phone's monotonic clock (BR-24).
- **Automatic exit:** while the employee is *Présent*, the app watches the site geofence. On an exit it runs a foreground service ("Vérification du départ") for the grace delay, then sends an automatic OUT. This needs background location ("Toujours"), which is requested on first launch only if the rule set enables auto-exit.

To try the offline mode on an emulator, punch in, turn on airplane mode, punch out (the home screen shows "1 pointage en attente de synchronisation"), then turn airplane mode off.

**Emulator punch test:**

1. In the emulator, open *Extended controls → Location* and set a point inside a seeded site (e.g. Siège Rabat, `34.020882, -6.841650`).
2. Log in as `EMP-001` / `123456`.
3. Tap **Pointer l'entrée**.

## Demo environment

`infra/demo/` holds the demo deployment (SDD §10.3): Postgres, API, worker and web behind Caddy with automatic HTTPS. The images come from GHCR.

1. On the VPS (Docker installed, ports 80/443 open, DNS pointing to it), create the deploy directory, e.g. `/opt/pointage`.
2. Put an `.env` there, copied from `infra/demo/.env.example`, with real secrets.
3. In GitHub, set the `demo` environment secrets: `DEMO_HOST`, `DEMO_USER`, `DEMO_SSH_KEY` and `DEMO_PATH`.
4. Push a `v*` tag or run **deploy-demo** by hand. The workflow builds and pushes both images, copies the compose files and restarts the stack.
5. Once, seed the data: `docker compose -f docker-compose.prod.yml exec api python -m seeds.seed_demo`.

The stack includes a `backup` service: a `pg_dump` every day at 03:00, kept 30 days, with a restore script. See the [technical documentation](docs/TECHNICAL.md) §5.

## Repository conventions (SDP §7.2)

- GitHub Flow: `main` is protected; branches are named `feat/<issue>-<slug>`, `fix/<issue>-<slug>`.
- Commits follow Conventional Commits; one PR per issue, with the requirement IDs in the description; squash-merge.
- Migrations only through Alembic. No secrets in the repo (`.env` is git-ignored).
