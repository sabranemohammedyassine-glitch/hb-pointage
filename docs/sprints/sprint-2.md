# Sprint 2 report — Planning & engine

| Item | Value |
|---|---|
| Sprint | 2 of 4 (planned 2026-10-19 → 2026-10-30) |
| Goal | *"Given punches and a schedule, the system calculates a correct attendance day."* |
| Milestone | M2 — engine ready, `v0.2.0` |
| Outcome | **Goal met in code.** The chain works end to end: schedule and rule set on the Web → punches → engine → stored attendance day. The demo VPS is not online yet (see §5). |

## 1. M2 exit criteria

| Criterion (SDP §4.4) | Result | Evidence |
|---|---|---|
| All 5 schedule types and rule sets editable | ✔ | API and Web: schedules with a day or rotation grid, assignments, exceptions, absences, holidays, and versioned rule sets. |
| Engine passes T13 golden + T01–T04, T10, T11, T20 | ✔ | `tests/scenarios/test_engine_scenarios.py` (17 cases), plus T13 end to end through the DB in `test_attendance.py`. |
| Demo dataset seeded | ✔ | `python -m seeds.seed_demo`: 6 sites, 11 employees, 386 punches (August 2026), 341 days calculated. Only the 9 scenario days are pending validation. |
| Demo environment online | ◐ | Configuration delivered: `infra/demo/` (Caddy HTTPS) and the `deploy-demo` workflow. The VPS itself is not provisioned yet. |
| Descoping decision taken | ☐ | To be taken by the PO at the sprint review (§6). |

## 2. Delivered

- **Database** (migration `0003`):
  - Rule sets and premium categories.
  - Schedules and their days, schedule assignments, exceptions, absences and holidays.
  - Attendance days, anomalies, the recalculation queue and period locks.
  - `EXCLUDE` constraints stop overlapping schedule assignments and absences.
- **API:**
  - `/rule-sets`: every change inserts the next version.
  - `/schedules`, including `PUT /schedules/{id}/days` and `GET /schedules/resolve`.
  - `/schedule-assignments`, `/schedule-exceptions`, `/absences`, `/holidays` (with `copy-year`).
  - `/attendance-days`, `/attendance/recalculate`, `/attendance/totals`.
  - All of it is audited and scoped. There are still no `DELETE` routes.
- **Engine** (`app/engine`, pure, mypy strict):
  - Resolver: absence > exception > employee > team > site > site default; SHIFT rotations.
  - Punch-to-day attachment (BR-12), pairing (BR-20…23), calculator (BR-01…11, FR-CAL-10).
  - Categorizer (BR-13/14) and weekly/monthly aggregator (FR-CAL-09).
- **Attendance service:**
  - `recompute_day` upserts the day, keeps `input_hash`, and syncs anomalies.
  - A validation decision is kept while the overtime candidate does not change.
  - A punch recalculates its day inline and returns it in `PunchOut.day`.
  - A `worker` service (APScheduler) drains the queue every minute.
- **Web (French):**
  - Plannings: list, day grid, assignments and resolved preview.
  - Absences & exceptions, jours fériés, règles de calcul (with version history).
  - A read-only view of attendance days.
- **Delivery:**
  - `seeds/seed_demo.py`.
  - `infra/demo/docker-compose.prod.yml`, `Caddyfile` and `.github/workflows/deploy-demo.yml`.
  - README, RTM §4, SDP 1.1 and SDD ADR-10…13.

## 3. Metrics

| Metric | Target | Actual |
|---|---|---|
| Backend tests | — | 147 passed (86 added) |
| Backend coverage | ≥ 70 % | 91 % |
| Engine coverage (`app/engine`) | ≥ 90 % | 100 % |
| Property tests | — | 400 generated days per run: `net ≤ gross`, `normal + surplus = net`, category minutes = candidate, reproducibility |
| Web tests | — | 17 passed (8 added); lint, type-check and build clean |
| Acceptance tests at engine level | T01–T04, T10, T11, T13, T20 | All pass |

## 4. Decisions, deviations and assumptions

| Topic | Plan / spec | What was done | Reason |
|---|---|---|---|
| Minutes | Rounding not specified | Instants floored to the minute; engine arithmetic in UTC | The Ramadan clock change on 2026-02-15 made wall-clock arithmetic wrong (ADR-10). |
| Weekdays | Not specified | ISO numbering, 1 = Monday … 7 = Sunday | Matches `date.isoweekday()` and the Web grid. |
| Pairing | SDD §9.2 pseudocode | Corrected (ADR-13) | The pseudocode could not detect BR-21 and used `.seconds`. |
| Holiday on a working day | Not specified | Not worked unless a date exception says so; worked time is holiday overtime | BR-14. |
| Schedule versioning (FR-PLN-07) | Dated schedules | Assignment periods + `schedule.version`; old grids kept in the audit log | Simpler; covers "recalculate with the schedule valid at the date" whenever a change of schedule is done by a new assignment. |
| Schema | SDD §5.2 | Extra columns (ADR-11) | Needed by SRS rules that the ER model did not cover. |
| Recalculation | Inline if ≤ 50 items, else job | Inline for punches; queue + `worker` for everything else; 62-day horizon unless requested | Keeps API requests fast (ADR-12). |
| Aggregator | Not specified | ISO weeks, calendar months; excess over the legal bases is reported, never written back into the days | Keeps each day reproducible (BR-25). |
| `/me/today` on attendance days | Stretch goal | Moved to sprint 3 with the other `/me/*` work | The punch response already carries the day status. |
| Demo month | "One month" | August 2026 | It contains public holidays (14, 20, 21 Aug), which the §9.3 scenarios need. The seed start date moved to 2026-08-01, and `seed_demo` back-dates sprint 1 rows. |
| Demo OT threshold | — | 15 min in the demo schedules | Otherwise the random ±4 min jitter marks most days "pending validation". |
| Demo environment | VPS online | Configuration only | VPS not provisioned (user decision). |

**Open points SRS §10.4, applied as documented defaults (SDP R7).** All are rule-set parameters, editable on the "Règles de calcul" screen.

| Point | Default applied |
|---|---|
| Premiums | Workday +25 % day / +50 % night; rest day and holiday +50 % day / +100 % night |
| Night band | 21:00–06:00 |
| Weekly rest | Sunday |
| Legal bases | 44 h / 191 h |
| Below the OT threshold | Dropped |
| Day without a schedule | Surplus pending validation |
| Manager corrections | Not allowed (`manager_can_correct = false`) |
| Maximum shift | 16 h, which also covers 12 h guard shifts; a 24 h shift is supported by an end equal to its start |
| Religious holidays | Seeded as estimates and flagged for yearly confirmation |

## 5. Open actions

| # | Action | Owner |
|---|---|---|
| 1 | Provision the demo VPS, set the `demo` environment secrets, run `deploy-demo`, then seed. | Intern |
| 2 | Answers to SRS §10.4 (the defaults above apply until then). | H-B PO / HR |
| 3 | Confirm the 2026 religious holiday dates. | H-B HR |
| 4 | Sprint 1 actions still open: GitHub repository and CI run, `v0.1.0` tag, real site coordinates, physical phone test. | Intern / H-B PO |
| 5 | Remove the tracked `__pycache__/` files and `backend/.coverage` from git and ignore them. | Intern |

## 6. Descoping decision (SDP §5.3)

To be recorded here at the sprint review. Sprint 2 scope was delivered in full, except the demo VPS (configuration only) and the optional `/me/today` switch. Velocity should therefore be compared with the plan on the hours actually logged.
