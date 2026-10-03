# Technical documentation — Pointage & Présence

**Version 1.0 (`v1.0.0`) — for the IT staff and the developers who deploy, run and maintain the system.**

The design is described in the [SDD](SDD.md), the requirements in the [SRS](SRS.md). This document is the operational view: what runs where, how to configure, deploy, back up, restore and upgrade it.

---

## 1. Architecture recap

```mermaid
flowchart LR
    APP["Android app<br/>Kotlin, Room + SQLCipher"] -->|HTTPS, JWT| CADDY
    BROWSER["Web SPA<br/>React + MUI"] -->|HTTPS| CADDY
    CADDY["Caddy<br/>TLS, reverse proxy"] -->|/api| API["API<br/>FastAPI (uvicorn)"]
    CADDY -->|/| WEB["web<br/>static SPA (nginx)"]
    API --> DB[("PostgreSQL 16")]
    WORKER["worker<br/>APScheduler jobs"] --> DB
    BACKUP["backup<br/>pg_dump daily"] --> DB
```

| Container | Image | Role |
|---|---|---|
| `db` | `postgres:16-alpine` | All data. The API connects as `pointage_app` (member of `app_rw`), which has no `UPDATE`/`DELETE` on `punch` and `audit_log` (DE-SEC-06). |
| `api` | `pointage-api` | REST API under `/api/v1`. Runs `alembic upgrade head` at start, then uvicorn. |
| `worker` | `pointage-api` (`python -m app.jobs.runner`) | Background jobs (§4). Several workers may run: each job takes a PostgreSQL advisory lock. |
| `web` | `pointage-web` | The built SPA served by nginx. |
| `caddy` | `caddy:2-alpine` | HTTPS with Let's Encrypt, security headers, routes `/api/*` to the API and the rest to `web`. |
| `backup` | `postgres:16-alpine` | Daily `pg_dump` with 30-day rotation (§5). |

Back-end code layout: `app/core` (configuration, DB, security, scope, errors), `app/engine` (pure calculation functions, 100 % covered), `app/modules/*` (one package per domain: `org`, `auth`, `planning`, `rules`, `punch`, `attendance`, `anomalies`, `validation`, `reporting`, `exports`, `me`, `audit`), `app/jobs` (worker).

---

## 2. Configuration

### 2.1 Environment variables

| Variable | Used by | Meaning | Default |
|---|---|---|---|
| `ENV` | api, worker | `dev`, `demo` or `prod`. Swagger UI (`/docs`) is off in `prod`. | `dev` |
| `DATABASE_URL` | api, worker | Connection of the least-privileged role. | — |
| `MIGRATIONS_DATABASE_URL` | api | Schema-owner connection used by Alembic and the seeds. | `DATABASE_URL` |
| `JWT_SECRET` | api | Signing key of access tokens; at least 48 random characters. | — |
| `CORS_ORIGINS` | api | JSON list of allowed Web origins. | `["http://localhost:5173"]` |
| `DEFAULT_TZ` | api, worker | Time zone of business dates and of the daily jobs. | `Africa/Casablanca` |
| `POSITION_RETENTION_MONTHS` | worker | Raw positions are anonymised after this many months (NFR-LEG-04). | `12` |
| `LOG_LEVEL` | api, worker | Python log level. | `INFO` |
| `SEED_PASSWORD`, `SEED_PIN` | seeds | Demo account secrets. | `ChangeMe123!`, `123456` |
| `POSTGRES_PASSWORD`, `APP_DB_PASSWORD` | db, backup | Passwords of the owner and the API role. | — |
| `DEMO_DOMAIN`, `ACME_EMAIL` | caddy | Public host name and Let's Encrypt contact. | — |
| `IMAGE_PREFIX`, `TAG` | demo stack | Image registry prefix and tag. | —, `latest` |

Business parameters (thresholds, premiums, policies, validation levels…) are **not** environment variables: they live in the versioned rule sets, edited in *Règles de calcul* (NFR-LEG-05).

### 2.2 Time zones

All instants are stored in UTC. Business dates use the company or site time zone (`Africa/Casablanca`, which follows Morocco's Ramadan clock changes through `zoneinfo`). The daily jobs run on `DEFAULT_TZ`. The Web app shows and enters times in the site time zone, whatever the browser's.

---

## 3. Deployment

### 3.1 Development

```bash
cp .env.example .env          # set JWT_SECRET; change host ports if they are taken
docker compose up -d          # db, api (migrates), worker, web dev server
docker compose exec api python -m seeds.seed_demo
```

The API and the worker mount `./backend`. After a change to `backend/pyproject.toml`, rebuild them: `docker compose build api worker && docker compose up -d api worker`.

### 3.2 Demo or production server

Requirements: a Linux VPS with Docker and Compose v2, ports 80 and 443 open, a DNS name pointing to it.

1. Create the deploy directory (e.g. `/opt/pointage`) and an `.env` copied from `infra/demo/.env.example` with real secrets.
2. Set the GitHub `demo` environment secrets: `DEMO_HOST`, `DEMO_USER`, `DEMO_SSH_KEY`, `DEMO_PATH`.
3. Push a `v*` tag (or run **deploy-demo** by hand). The workflow builds and pushes both images to GHCR, copies `docker-compose.prod.yml`, `Caddyfile`, `10-app-role.sh`, `backup.sh` and `restore.sh` to the server, and runs `docker compose pull && docker compose up -d`.
4. Once, load the reference data: `docker compose -f docker-compose.prod.yml exec api python -m seeds.seed_demo` (demo), or create the company, sites and users from the Web app (production).

The first start of `db` runs `10-app-role.sh`, which creates the `pointage_app` login. Migrations run at every API start; they are idempotent.

### 3.3 Upgrades

1. Read the release notes (sprint report) for migrations and configuration changes.
2. Take a backup: `docker compose exec backup /backup/backup.sh once`.
3. Deploy the new tag (§3.2 step 3). The API applies the migrations at start.
4. Check `GET /api/v1/health` and the worker logs.

To roll back, deploy the previous tag and restore the backup taken in step 2. Every migration also has a `downgrade` (CI checks that the models match the migrations with `alembic check`); `alembic downgrade -1` may be used instead of a restore when no data was written since the upgrade.

---

## 4. Scheduled jobs (worker)

| Job | When | What it does |
|---|---|---|
| `drain_recalc_queue` (DE-JOB-02) | every minute | Recalculates the days queued by schedule, assignment, absence, holiday and rule changes. Days whose inputs did not change are skipped (`input_hash`). |
| `safety_close` (DE-JOB-01) | every 15 min | Closes days still open past their limit, per the rule set's `safety_close_policy`, and sends them to review. Idempotent. |
| `expire_scheduled` (DE-JOB-03) | every 15 min | Queues the scheduled days whose planned end has passed; they become *Absent*. |
| `nightly_close_day` (DE-JOB-03) | 02:00 local, and at worker start | Queues yesterday and today for every active employee, so today's expected days exist for the dashboard. |
| `retention` (DE-JOB-04) | Sundays 03:30 local | Clears the latitude, longitude and accuracy of punches and refused attempts older than `POSITION_RETENTION_MONTHS`. Uses the `anonymise_positions()` database function, because the API role cannot update punches. Audited. |
| `backup` (DE-JOB-05) | 03:00 local, `backup` container | See §5. |

Recalculation can also be requested by HR (*Recalculer la période*) or through `POST /api/v1/attendance/recalculate`. Days of a **locked month** are never recalculated.

---

## 5. Backups and restore (NFR-REL-03)

The `backup` container runs `infra/backup/backup.sh`: every day at 03:00 (Africa/Casablanca) it writes `pointage-YYYYMMDD-HHMMSS.dump` (PostgreSQL custom format, compressed) into the `backups` volume and deletes dumps older than 30 days (`KEEP_DAYS`).

**Copy the dumps off the server** (e.g. a nightly `rsync` of `/var/lib/docker/volumes/pointage-demo_backups/_data`), since a volume on the same disk does not protect against the loss of the server.

On-demand backup:

```bash
docker compose -f docker-compose.prod.yml exec backup /backup/backup.sh once
```

Restore (drops and recreates the objects of the `pointage` database):

```bash
docker compose -f docker-compose.prod.yml stop api worker
docker compose -f docker-compose.prod.yml exec backup ls -1t /backups      # pick a dump
docker compose -f docker-compose.prod.yml exec backup /backup/restore.sh /backups/pointage-20261127-030000.dump
docker compose -f docker-compose.prod.yml start api worker
```

The restore runs in a single transaction and stops at the first error, so a failed restore leaves the database unchanged. The procedure was tested during sprint 4 by restoring a dump into a scratch database and comparing the row counts.

---

## 6. Data protection (Law 09-08)

- Positions are collected only at punch time and during the automatic-exit window (NFR-LEG-02); the app shows a privacy notice and records consent (`device.consent_at`).
- Raw positions are anonymised after the retention period (§4). Punches, attendance results and the audit log are kept.
- The client must file the CNDP declaration for employee geolocation before production use (NFR-LEG-01).
- Every sensitive change (corrections, validations, period locks, rule versions, exports, user and role changes) is written to `audit_log`, which the API cannot modify.

---

## 7. Monitoring and troubleshooting

- **Health**: `GET /api/v1/health` returns `{"status": "ok", "db": "ok"}`, or 503 when the database is unreachable. The compose health checks use it.
- **Logs**: the API and the worker write one JSON line per event to stdout (`docker compose logs -f api worker`). Each API request line carries a `request_id`, also returned in the `X-Request-ID` header.
- **The dashboard shows no expected employees**: check that the worker runs (`nightly_close_day` at start-up queues today).
- **Days are not recalculated**: check the worker logs and the `recalc_queue` table; locked months are skipped on purpose.
- **Export refused with `TOO_MANY_ROWS`**: the selection exceeds 20 000 days; narrow the filters.
- **Phones cannot reach the API**: check the HTTPS certificate (Caddy logs) and that the app was built with the right `pointage.apiBaseUrl`.

---

## 8. Development and tests

| Part | Commands |
|---|---|
| Back end | `uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest --cov` (needs a PostgreSQL server; creates `<db>_test`) |
| Web | `npm run lint && npm run typecheck && npm test && npm run build` |
| API types | after an API change: `npm run gen:api:spec && npm run gen:api` (CI fails if they are stale) |
| Android | `./gradlew ktlintCheck testDebugUnitTest assembleDebug` |

The acceptance tests T01–T21 (SRS §8.2) are automated as `test_tNN_*` tests; `tests/test_acceptance_index.py` fails if one is missing (T06 is the Android `GraceSamplerTest`).

The user guide PDF (`docs/USER_GUIDE.pdf`) is generated from `docs/USER_GUIDE.md` (any Markdown-to-PDF tool, e.g. `pandoc USER_GUIDE.md -o USER_GUIDE.pdf` from `docs/`).
