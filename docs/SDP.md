# Software Development Plan (SDP)

## Attendance & Presence System — "Système de Pointage & Présence"

| Item | Value |
|---|---|
| Client | H-B PREMIUM COPRO (Morocco) |
| Document | SDP — structured after ISO/IEC/IEEE 16326:2019 (project management plans) |
| Version | 1.0 (draft for review) |
| Date | 2026-09-30 |
| Project window | **Mon 2026-10-05 → Fri 2026-11-27** (8 weeks, 4 two-week Scrum sprints) |
| Related documents | [SRS](./SRS.md) · [SDD](./SDD.md) · [RTM](./RTM.md)|

---

## Table of contents

1. [Overview](#1-overview)
2. [Project organisation](#2-project-organisation)
3. [Start-up plan: estimates, capacity and resources](#3-start-up-plan-estimates-capacity-and-resources)
4. [Work plan: WBS, schedule and sprint backlog](#4-work-plan-wbs-schedule-and-sprint-backlog)
5. [Control plan: tracking, metrics and reporting](#5-control-plan-tracking-metrics-and-reporting)
6. [Risk management plan](#6-risk-management-plan)
7. [Technical process](#7-technical-process)
8. [Supporting processes](#8-supporting-processes)
9. [Closeout plan](#9-closeout-plan)
10. [Appendices](#10-appendices)

---

## 1. Overview

### 1.1 Purpose

This plan describes **how** the attendance system specified in the [SRS](../srs/SRS.md) and designed in the [SDD](../sdd/SDD.md) will be delivered: who does what, in which order, with which tools, how progress and quality are controlled, and how risks are handled. Its readers are the intern, the H-B company supervisor, the academic supervisor and the PFA jury.

### 1.2 Project summary

H-B PREMIUM COPRO needs a centralised attendance system for its staff across its sites and managed residences. The system has three parts: an **Android app** for GPS punching (with automatic exit and offline mode), a **Web platform** for admin, HR and managers, and a **FastAPI + PostgreSQL** back end with a configurable calculation engine. The full scope is defined by the SRS: about 90 functional requirements and 21 acceptance tests (T01–T21).

### 1.3 Deliverables

| # | Deliverable ([R1] §10) | Due | Milestone |
|---|---|---|---|
| D1 | SRS, SDD, RTM, SDP (analysis & design, phase 1) | 2026-10-05 (baseline) | M0 |
| D2 | Versioned source code (GitHub monorepo) with launch instructions (README) | continuous; final 2026-11-27 | M1–M4 |
| D3 | Documented API (OpenAPI) and database (Alembic migrations + ER diagram) | 2026-11-27 | M4 |
| D4 | Install / initialisation scripts (`docker compose up`, seed script) | 2026-10-16 (first); final 2026-11-27 | M1, M4 |
| D5 | Moroccan demonstration dataset (SRS §9) | 2026-10-30 | M2 |
| D6 | Functional Android application (signed demo APK) | 2026-11-13 (feature-complete); final 2026-11-27 | M3, M4 |
| D7 | Functional Web application | 2026-11-27 | M4 |
| D8 | Test suites with expected results (T01–T21) and test report | 2026-11-27 | M4 |
| D9 | Technical documentation and user guide (HR, manager, employee) | 2026-11-27 | M4 |
| D10 | Final demonstration | 2026-11-27 | M4 |

### 1.4 Assumptions and constraints

| ID | Assumption / constraint |
|---|---|
| A1 | Team: **one full-time intern**, 5 days/week, 8 h/day. The start date 2026-10-05 is assumed and can be shifted without changing the plan's structure. |
| A2 | Moroccan public holidays fall inside the window: **Green March (Thu 2026-11-06)** and **Independence Day (Wed 2026-11-18)**. They are excluded from capacity. |
| A3 | The SRS/SDD v1.0 are approved at kick-off and become the **baseline**. Later changes follow the change-control process (§8.4). |
| A4 | The intern provides a development laptop. At least **one physical Android device** (Android 8+) is available for GPS testing, in addition to the emulator. |
| A5 | H-B provides, in week 1, the GPS coordinates of at least one real site for field testing and answers the open points in SRS §10.4. |
| A6 | Writing the academic internship report (rapport de PFA) is **outside** this plan's capacity, except where the technical documentation can be reused for it. |
| A7 | The stack is fixed by the SDD: FastAPI, React + TypeScript, PostgreSQL, Kotlin/Compose, Docker Compose, GitHub + Actions. |

### 1.5 Plan evolution

This SDP is reviewed at every sprint review. Updates (re-estimates, descoping decisions, new risks) produce a new minor version (1.1, 1.2, …) recorded in the [revision history](#103-revision-history).

---

## 2. Project organisation

### 2.1 Roles

Because the team is a single person, the Scrum roles are distributed across the intern and the supervisors:

| Role | Person | Responsibilities |
|---|---|---|
| **Product Owner (PO)** | H-B company supervisor *[name]* | Owns priorities and the backlog order, answers business questions, accepts increments at sprint reviews, approves change requests. |
| **Key user / business expert** | H-B HR manager *[name]* | Validates calculation rules and premium percentages, tests the Web HR flows, takes part in reviews. |
| **Development team + Scrum Master** | Intern *[name]* | Analysis, design, implementation, tests, documentation, deployment. Facilitates the ceremonies, keeps the board and metrics up to date, raises impediments. |
| **Academic supervisor** | *[name]*, school | Reviews method and documentation quality; bi-weekly progress follow-up. |
| **Field testers** | 1–2 H-B employees (guard / technician) | Try the Android app on a real site during sprint 3. |

### 2.2 RACI matrix

R = Responsible · A = Accountable · C = Consulted · I = Informed

| Activity | Intern | Company supervisor (PO) | HR key user | Academic supervisor |
|---|:-:|:-:|:-:|:-:|
| Backlog prioritisation | R | A | C | I |
| SRS / SDD / SDP maintenance | R, A | C | C | C |
| Implementation & unit tests | R, A | I | – | I |
| Business-rule validation (premiums, OT policy) | R | A | C | – |
| Sprint review / increment acceptance | R | A | C | I |
| Field test on site | R | A | C | – |
| Change requests | R | A | C | I |
| Final demonstration | R | A | C | C |

### 2.3 Communication plan

| Event | When | Participants | Output |
|---|---|---|---|
| Kick-off | Mon 2026-10-05, 1 h 30 | Intern, PO, HR, academic supervisor | Baseline approval, answers to the open points, board walkthrough |
| Sprint planning | First day of each sprint, 1 h | Intern + PO | Sprint goal, committed backlog |
| Daily log | Every day, 10 min | Intern (written) | "Done / Next / Blockers" entry in the GitHub Discussion "Daily log" |
| Weekly check-in | Every Thursday, 30 min | Intern + PO | Progress, blockers, business questions |
| Sprint review (demo) | Last day of each sprint, 1 h | Intern, PO, HR (+ academic supervisor if available) | Accepted items, feedback turned into issues, recorded demo video |
| Retrospective | Last day of each sprint, 30 min | Intern (written, shared with the PO) | 1–3 improvement actions for the next sprint |
| Academic follow-up | Every 2 weeks (after the review) | Intern + academic supervisor | Progress email with the sprint report and a link to the release |
| Escalation | As needed | Intern → PO (same day) | Decision recorded in the related issue |

---

## 3. Start-up plan: estimates, capacity and resources

### 3.1 Capacity

| Sprint | Dates | Working days | Capacity (h) |
|---|---|---|---|
| Sprint 1 | 2026-10-05 → 2026-10-16 | 10 | 80 |
| Sprint 2 | 2026-10-19 → 2026-10-30 | 10 | 80 |
| Sprint 3 | 2026-11-02 → 2026-11-13 | 9 (Nov 6 holiday) | 72 |
| Sprint 4 | 2026-11-16 → 2026-11-27 | 9 (Nov 18 holiday) | 72 |
| **Total** | | **38** | **304** |

### 3.2 Effort estimate by work package

Estimates were made bottom-up from the SRS requirements and SDD components, using a three-point average rounded to whole hours.

| WP | Work package | SRS / SDD scope | Estimate (h) |
|---|---|---|---|
| WP0 | Project management & ceremonies | §2.3 | 16 |
| WP1 | Kick-off, open points, environment set-up (repo, CI, Docker, DB skeleton) | NFR-MNT-03, NFR-PRT-01 | 16 |
| WP2 | Auth & organisation API | FR-AUT-*, FR-ORG-* · DE-API-01/02 | 24 |
| WP3 | Web shell & organisation screens | DE-WEB-01/03 | 20 |
| WP4 | Planning & rules API + schedule resolver | FR-PLN-* · DE-API-03/04, DE-ENG-01 | 24 |
| WP5 | Calculation engine + unit / property tests | FR-CAL-*, BR-* · DE-ENG-02…07 | 28 |
| WP6 | Attendance service, recalculation queue | FR-CAL-07/08 · DE-API-06, DE-JOB-02 | 8 |
| WP7 | Web planning & rules screens | DE-WEB-04/05 | 12 |
| WP8 | Punch API (ingestion, geofence, coherence, sync batch) + safety close job | FR-PNT-*, FR-SYN-03…05, FR-EXT-05/06 · DE-API-05, DE-JOB-01 | 20 |
| WP9 | Android: walking skeleton + core app (login, home, punch, history, schedule, permissions) | FR-MOB-*, FR-PNT-01/02 · DE-AND-01…03, 08, 09 | 32 |
| WP10 | Android: automatic exit | FR-EXT-01…04 · DE-AND-06/07 | 16 |
| WP11 | Android: offline queue & sync | FR-SYN-01/02/06 · DE-AND-04/05 | 10 |
| WP12 | Anomalies & corrections (API + Web) | FR-ANO-* · DE-API-07/10, DE-WEB-08 | 12 |
| WP13 | Overtime validation workflow (API + Web) | FR-VAL-* · DE-API-08, DE-WEB-09 | 8 |
| WP14 | Dashboard, attendance grid, employee history | FR-DSH-* · DE-API-09, DE-WEB-02/06/07 | 10 |
| WP15 | Exports PDF / XLSX / CSV | FR-EXP-* · DE-WEB-10 | 10 |
| WP16 | Demo dataset + scenario tests T01–T21, bug fixing | SRS §8–9 · SDD §12 | 18 |
| WP17 | Documentation (README, technical doc, user guide), demo preparation | D3, D9, D10 | 14 |
| | **Total estimated** | | **298** |
| | **Capacity** | | **304** |
| | **Buffer** | | **6 h (≈ 2 %)** |

> ⚠️ **The schedule is tight.** A 2 % buffer is well below the usual 15–20 %. The plan remains feasible because (1) the analysis and design phase is already complete, (2) all "Should"/"Could" requirements are pre-identified as **descoping candidates worth about 37 h** (§4.5), and (3) a formal descoping decision point is set at the end of sprint 2 (§5.3). Risk R1 (§6) tracks this.

### 3.3 Resources and tools

| Resource | Use |
|---|---|
| Laptop (Linux), Android Studio, VS Code | Development |
| Physical Android phone (API 26+), Android emulator with mock locations | Punch and auto-exit testing |
| GitHub (private repo, Issues, Projects, Discussions, Releases) | Code, backlog, daily log, releases |
| GitHub Actions | CI (tests, lint, build) and CD for the demo |
| Docker / Docker Compose | Local environment and demo deployment |
| A small VPS (demo environment), from sprint 2 | Field testing over mobile network; jury demo |
| Mermaid, pandoc | Diagrams, document export |

---

## 4. Work plan: WBS, schedule and sprint backlog

### 4.1 Mapping of the PDF phases to sprints

The six phases of [R1] §10 are compressed into four sprints. Phase 1 is delivered before the start (SRS/SDD).

| [R1] phase | Content | Sprint |
|---|---|---|
| 1 | Analysis, use cases, data model | Done (M0) |
| 2 | API, authentication, companies, sites, employees | Sprint 1 |
| 3 | Schedules and calculation rules | Sprint 2 |
| 4 | Android application and GPS punches | Sprint 3 (walking skeleton in sprint 1) |
| 5 | Web: tracking, calculations, anomalies, dashboards | Sprint 4 (engine in sprint 2) |
| 6 | Tests, exports, documentation, final demo | Sprint 4 (unit tests continuously from sprint 1) |

**Walking skeleton first.** Sprint 1 ends with a minimal Android → API → DB punch. This retires the riskiest integration (GPS, auth, network) in week 2 instead of week 5.

### 4.2 Work breakdown structure

```mermaid
flowchart TB
    P["Attendance System<br/>298 h"]
    P --> M["1. Management<br/>WP0, WP1 · 32 h"]
    P --> B["2. Back end<br/>WP2, 4, 5, 6, 8 · 104 h"]
    P --> W["3. Web<br/>WP3, 7, 12-15 · 72 h"]
    P --> A["4. Android<br/>WP9-11 · 58 h"]
    P --> Q["5. Quality & delivery<br/>WP16, 17 · 32 h"]
    B --> B1["Auth & org API"]
    B --> B2["Planning, rules, resolver"]
    B --> B3["Calculation engine"]
    B --> B4["Attendance & recalculation"]
    B --> B5["Punch API, sync, safety close"]
    W --> W1["Shell & org screens"]
    W --> W2["Planning & rules screens"]
    W --> W3["Anomalies & validation"]
    W --> W4["Dashboard & exports"]
    A --> A1["Skeleton & core app"]
    A --> A2["Auto-exit"]
    A --> A3["Offline sync"]
    Q --> Q1["Dataset & T01-T21"]
    Q --> Q2["Docs & demo"]
```

The "Web" branch includes the API parts of WP12–WP15 (anomalies, validation, dashboard, exports), because each of these is a vertical slice.

### 4.3 Schedule

```mermaid
gantt
    title H-B Attendance System - 8-week plan
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    excludes weekends, 2026-11-06, 2026-11-18

    section Sprint 1 Foundations
    Kick-off and open points          :s1a, 2026-10-05, 1d
    Repo, CI, Docker, DB skeleton     :s1b, after s1a, 2d
    Auth and org API                  :s1c, after s1b, 3d
    Web shell and org screens         :s1d, after s1c, 2d
    Android walking skeleton          :s1e, after s1d, 2d
    M1 Skeleton v0.1.0                :milestone, m1, 2026-10-16, 0d

    section Sprint 2 Planning and engine
    Planning and rules API, resolver  :s2a, 2026-10-19, 3d
    Calculation engine and tests      :s2b, after s2a, 4d
    Attendance service, recalculation :s2c, after s2b, 1d
    Web planning and rules, seed data :s2d, after s2c, 2d
    M2 Engine v0.2.0, demo env        :milestone, m2, 2026-10-30, 0d

    section Sprint 3 Android punching
    Punch API, sync, safety close     :s3a, 2026-11-02, 3d
    Android core app                  :s3b, after s3a, 2d
    Auto-exit                         :s3c, after s3b, 2d
    Offline queue and field test      :s3d, after s3c, 2d
    M3 Android v0.3.0                 :milestone, m3, 2026-11-13, 0d

    section Sprint 4 Web tracking and delivery
    Anomalies, corrections, validation :s4a, 2026-11-16, 3d
    Dashboard and exports             :s4b, after s4a, 2d
    Feature freeze                    :milestone, ff, 2026-11-24, 0d
    Scenario tests T01-T21, fixes     :s4c, after s4b, 2d
    Docs and demo rehearsal           :s4d, after s4c, 2d
    M4 Final demo v1.0.0              :milestone, m4, 2026-11-27, 0d
```

### 4.4 Milestones

| ID | Date | Milestone | Exit criteria |
|---|---|---|---|
| M0 | 2026-10-05 | Baseline approved | SRS, SDD, RTM, SDP v1.0 accepted at kick-off; open points assigned an owner. |
| M1 | 2026-10-16 | **Walking skeleton** — `v0.1.0` | `docker compose up` works; login; CRUD of companies, sites and employees (API + Web); an Android login plus GPS punch is stored in the DB; CI green. |
| M2 | 2026-10-30 | **Engine ready** — `v0.2.0` | Schedules (all 5 types) and rule sets editable; engine passes the **T13 golden test** plus T01–T04, T10, T11 and T20 unit scenarios; demo dataset seeded; demo environment online. **Descoping decision** taken (§5.3). |
| M3 | 2026-11-13 | **Android feature-complete** — `v0.3.0` | Punch in/out with server geofence policies; auto-exit with grace delay; safety close job; offline queue plus sync; field test done at a real site; T05–T09, T12, T14, T15 pass. |
| FF | 2026-11-24 | Feature freeze | No new features; only fixes, tests and docs. |
| M4 | 2026-11-27 | **Final delivery** — `v1.0.0` | All "Must" requirements implemented (per the RTM); T01–T21 pass; no open critical/major bugs; D1–D10 delivered; final demo done. |

### 4.5 Sprint backlog

Each item becomes a GitHub issue titled `[REQ-ID] summary` and labelled with its area and priority.

#### Sprint 1 — Foundations (goal: *"An employee created on the Web can punch from Android, and the punch is stored."*)

| Item | Requirements | Est. (h) |
|---|---|---|
| Kick-off, board set-up, collect open points and site GPS data | SRS §10.4 | 4 |
| Monorepo, Docker Compose (db, api, web), Alembic, FastAPI skeleton, React/Vite skeleton, CI workflows | NFR-MNT-02/03, NFR-PRT-01 | 12 |
| Auth: web + mobile login, JWT/refresh, roles, scope filter | FR-AUT-01…04, 06, 07 | 10 |
| Org API: companies, sites (geofence), employees, teams, assignments (overlap constraint), users | FR-ORG-01…08 | 14 |
| Web: login, layout, role guard, org CRUD screens, site map picker | DE-WEB-01/03 | 20 |
| Android skeleton: project, Hilt, Retrofit, login screen, one-shot GPS, minimal `POST /punches` | FR-MOB-01, FR-PNT-01 | 14 |
| Ceremonies | — | 4 |
| **Total** | | **78** |

#### Sprint 2 — Planning & engine (goal: *"Given punches and a schedule, the system calculates a correct attendance day."*)

| Item | Requirements | Est. (h) |
|---|---|---|
| Schedules, schedule days, schedule assignments, exceptions, absences, holidays API | FR-PLN-01…07 | 14 |
| Rule sets (versioned) and premium categories API | FR-CAL-03…06 | 4 |
| Schedule resolver incl. shifts and midnight crossing | FR-PLN-03/05, BR-12 | 6 |
| Engine: pairing, calculator, categorizer, aggregator, geo, time utilities + unit/property tests (T13 golden) | FR-CAL-01/02/04/05/09/10, BR-01…25 | 28 |
| Attendance service, recalculation queue, `input_hash` | FR-CAL-07/08 | 8 |
| Web: schedule editor, assignments, holidays calendar, rule-set editor | DE-WEB-04/05 | 12 |
| Demo dataset seed (SRS §9) + deploy the demo environment | D5 | 4 |
| Ceremonies (+ descoping decision) | — | 4 |
| **Total** | | **80** |

#### Sprint 3 — Android punching (goal: *"Employees punch on a real site, including automatic exit and offline mode."*)

| Item | Requirements | Est. (h) |
|---|---|---|
| Punch API: server geofence, policies, coherence BR-20…23, idempotency, rejected attempts, `/me/*` endpoints | FR-PNT-03…10, FR-MOB-02/03/05/06 | 12 |
| Sync batch endpoint + event-time estimation | FR-SYN-03…05, BR-24 | 4 |
| Safety close job | FR-EXT-05/06/08 | 4 |
| Android core: home (status, schedule), punch in/out flows, history, schedule, permissions and consent | FR-MOB-02…08, FR-PNT-02/08/11, NFR-LEG-03 | 18 |
| Android auto-exit: geofence registration, grace sampler, backstop worker | FR-EXT-01…04, 07 | 16 |
| Android offline queue (Room/SQLCipher) + SyncWorker | FR-SYN-01/02/06 | 10 |
| Field test at an H-B site with 1–2 employees; issues logged | T06, T07 | (inside the items above) |
| Ceremonies | — | 4 |
| **Total** | | **68** |

#### Sprint 4 — Web tracking & delivery (goal: *"HR can review, correct, validate and export a month, and the jury sees the full chain."*)

| Item | Requirements | Est. (h) |
|---|---|---|
| Anomaly queue, corrections with audit, day detail | FR-ANO-01…06 | 12 |
| Overtime validation workflow (Manager → HR) | FR-VAL-01…07 | 8 |
| Dashboard (today KPIs, filters, totals), attendance grid, employee history, raw punches | FR-DSH-01…06 | 10 |
| Exports PDF / XLSX / CSV | FR-EXP-01…04 | 10 |
| Scenario tests T01–T21 on the seeded dataset; bug fixing | SRS §8.2 | 14 |
| README, technical documentation, user guide, demo script and rehearsal | D3, D9, D10 | 14 |
| Ceremonies, final retrospective | — | 4 |
| **Total** | | **72** |

#### Descoping candidates (in order; applied only if needed)

If velocity falls behind, these "Should"/"Could" items are dropped or simplified, starting from the top. The decision is made by the PO at a sprint review.

| # | Item | Requirement | Saves (h) |
|---|---|---|---|
| 1 | Manager corrections needing HR confirmation | FR-VAL-06 (C) | 2 |
| 2 | Configurable validation levels (keep two levels fixed) | FR-VAL-04 (S) | 2 |
| 3 | Export metadata header | FR-EXP-04 (S) | 1 |
| 4 | Correction revert | FR-ANO-05 (S) | 3 |
| 5 | Resolved-schedule calendar preview | FR-PLN-08 (S) | 4 |
| 6 | Payroll period lock/unlock | FR-CAL-11 (S) | 4 |
| 7 | Map views of punches (keep tables) | FR-DSH-06 (map part) | 6 |
| 8 | Device binding (keep device ID logging only) | FR-AUT-05 (S) | 4 |
| 9 | Mock-location detection | FR-PNT-11 (S) | 3 |
| 10 | 7-day offline context cache (use the last known context only) | FR-SYN-06 (S) | 4 |
| 11 | Safety-close exit-time policies other than `PLANNED_END` | FR-EXT-06 (S) | 2 |
| 12 | Rejected punch attempts log view | FR-PNT-10 (S) | 2 |
| | **Total recoverable** | | **≈ 37** |

"Must" requirements are never descoped without a documented change request (§8.4).

---

## 5. Control plan: tracking, metrics and reporting

### 5.1 Tracking tools

- **GitHub Projects board** with the columns `Backlog → Sprint → In progress → In review → Done`. Each sprint is an **Iteration** field, and each issue carries an estimate in hours.
- **Labels:**
  - area: `api`, `web`, `android`, `engine`, `infra`, `docs`
  - type: `feature`, `bug`, `chore`, `change-request`, `spike`
  - priority: `must`, `should`, `could`
  - severity (bugs only): `critical`, `major`, `minor`
- **Daily log** in a GitHub Discussion thread (done / next / blockers).

### 5.2 Metrics

| Metric | Target | Source | Reviewed |
|---|---|---|---|
| Sprint burndown (remaining hours) | Trend reaches 0 at sprint end | Projects board | Daily |
| Velocity (hours of Done items per sprint) vs plan | ≥ 90 % of committed | Board | Sprint review |
| Must-requirement completion | 25 % M1 · 55 % M2 · 80 % M3 · 100 % M4 | RTM status column | Sprint review |
| Acceptance tests passing (T01–T21) | 0 at M1 · 8 at M2 · 16 at M3 · 21 at M4 | CI scenario job | Sprint review |
| Engine test coverage | ≥ 90 % lines | CI coverage report | Every PR |
| Back-end overall coverage | ≥ 70 % | CI | Weekly |
| CI success on `main` | 100 % (a broken `main` is fixed first) | GitHub Actions | Continuous |
| Open bugs by severity | 0 critical anytime; 0 major at M4 | Issues | Weekly |

### 5.3 Decision points

| When | Decision | Rule |
|---|---|---|
| End of each sprint | Accept / reject increment | The PO accepts an item if it meets the Definition of Done (§7.3) and the demo works. |
| **End of sprint 2 (M2)** | **Descoping** | If sprint 1–2 velocity is below 90 % of plan, drop descoping candidates until the remaining estimate fits the remaining capacity. |
| End of sprint 3 (M3) | Freeze scope for sprint 4 | Any Must item still open is either carried into sprint 4 with an explicit trade-off, or escalated. |
| 2026-11-24 | Feature freeze | After this date, only fixes, tests and docs. |

### 5.4 Reporting

- **Sprint report** (a short Markdown file in `docs/sprints/sprint-N.md`): goal, done vs committed, burndown snapshot, metrics table, risks updated, retrospective actions, link to the release and demo video. It is sent to the PO and the academic supervisor.
- **Release notes** are generated from merged PRs on each tag (`v0.1.0`, `v0.2.0`, `v0.3.0`, `v1.0.0`).

---

## 6. Risk management plan

### 6.1 Process

Risks are identified at kick-off and at every retrospective, and tracked as issues labelled `risk`. Each risk is scored as Probability × Impact (1–3 each) and reviewed at each sprint review. Owner: the intern, unless stated otherwise.

### 6.2 Risk register

| ID | Risk | P | I | Score | Mitigation | Contingency / trigger |
|---|---|:-:|:-:|:-:|---|---|
| R1 | **Scope too large for a solo 8-week project** (2 % buffer) | 3 | 3 | **9** | Must-first ordering; walking skeleton; pre-listed descoping (~37 h); no gold-plating; velocity tracked daily. | Velocity < 90 % at M2 → apply descoping list; beyond that, ask the PO to move Must items to a post-internship backlog. |
| R2 | **Android background location limits** make auto-exit unreliable | 3 | 2 | 6 | Geofencing API + foreground service during the grace window; server safety close as a guaranteed fallback (ADR-04); test early on a real device. | If device detection is unreliable, rely on the safety close + anomaly flag (still satisfies T05) and document the limitation. |
| R3 | Learning curve on Kotlin / Compose / WorkManager | 2 | 2 | 4 | Skeleton in sprint 1; follow the official architecture samples; keep the UI minimal. | Simplify the UI (fewer screens) before cutting punch features. |
| R4 | **Business rules not validated** by H-B (premium %, OT policy, tolerances) | 2 | 3 | 6 | Everything configurable (ADR-03); open points raised at kick-off; HR key user at reviews. | Ship with the documented defaults, clearly marked "to be validated". |
| R5 | GPS inaccuracy indoors or in dense urban areas → false refusals | 2 | 2 | 4 | Configurable radius and max accuracy per site; `ACCEPT_WITH_ANOMALY` policy; field test in sprint 3. | Increase the default radius / accuracy thresholds for residences. |
| R6 | Late integration issues between the three apps | 2 | 3 | 6 | Walking skeleton at M1; OpenAPI-generated TS client; demo environment from M2. | Dedicate the first day of the next sprint to integration. |
| R7 | Supervisor / PO unavailable for reviews or decisions | 2 | 2 | 4 | Fixed recurring slots; recorded demo videos; decisions made asynchronously in issues. | Decisions with no answer within 3 days → apply the intern's documented default and log it. |
| R8 | Time-zone / Ramadan offset and midnight-crossing bugs | 2 | 2 | 4 | `zoneinfo` + UTC storage; dedicated unit tests (T10, DST cases). | — |
| R9 | Loss of work (hardware failure) | 1 | 3 | 3 | Push to GitHub at least daily; CI builds artefacts. | Restore from GitHub on another machine within 1 day. |
| R10 | Personal-data / privacy concerns (location tracking) | 1 | 2 | 2 | Fictitious demo data; privacy by design (DE-SEC-08); consent screen. | Disable auto-exit by default for the demo if H-B requests it. |
| R11 | Intern unavailable (illness, exams) | 1 | 3 | 3 | Buffer via the descoping list; the plan is kept up to date so the loss can be assessed quickly. | Re-plan at the next weekly check-in. |

---

## 7. Technical process

### 7.1 Methodology: Scrum adapted to a single developer

- **4 sprints × 2 weeks**, each with a sprint goal (§4.5).
- **Ceremonies:** planning, a written daily log, a weekly PO check-in, the review with a live demo, and a written retrospective (§2.3).
- **Backlog:** derived from the SRS. Each user-visible story references one or more requirement IDs. Technical tasks reference DE IDs from the SDD.
- **Vertical slices:** each feature is delivered through API + UI + tests in the same sprint, so every review is demoable.

### 7.2 Engineering practices

| Practice | Rule |
|---|---|
| Repository | One GitHub **monorepo** (`backend/`, `web/`, `android/`, `docs/`), following SDD §3.2. |
| Branching | **GitHub Flow**: `main` is protected and always deployable. Branches are named `feat/<issue>-<slug>`, `fix/<issue>-<slug>` or `docs/<slug>`. |
| Commits | [Conventional Commits](https://www.conventionalcommits.org/) (`feat(api): …`, `fix(android): …`) referencing the issue (`#42`). |
| Pull requests | One PR per issue. CI must be green. The self-review checklist (DoD, §7.3) is ticked. The PR description lists the requirement IDs covered. Squash-merge. |
| Versioning | SemVer tags at each milestone (`v0.1.0` … `v1.0.0`) with GitHub Releases (release notes, APK, Docker image tags). |
| Code style | Python: `ruff` (lint + format), `mypy` (strict on `engine/`). TypeScript: `eslint`, `prettier`, `tsc --noEmit`. Kotlin: `ktlint`, `detekt`. |
| Testing | Test-first for the engine (golden and property tests before the implementation); integration tests for each endpoint group; scenario tests T01–T21 from sprint 2 onwards (SDD §12). |
| API contract | FastAPI OpenAPI is the source of truth. The web TypeScript client is regenerated from it in CI (`openapi-typescript`), and a mismatch fails the build. |
| DB changes | Alembic migrations only, reviewed in PRs; the seed script is kept in sync. |
| Secrets | Never committed. Local values go in `.env` (git-ignored, with an `.env.example` provided); CI and demo secrets go in GitHub Actions secrets. |

### 7.3 Definition of Done

An item is **Done** when:

1. The code is merged into `main` through a PR, with CI green.
2. New logic has automated tests, and engine code keeps ≥ 90 % coverage.
3. The acceptance criteria / related T-tests pass.
4. The API changes appear in the OpenAPI doc, and a DB change ships with its migration and seed update.
5. The UI text is externalised (FR), and the feature works on the demo environment.
6. The requirement IDs are listed in the PR; the RTM status is updated if the item completes a requirement.
7. The item has been demoed (or is demoable) at the sprint review.

### 7.4 CI/CD pipeline (GitHub Actions)

```mermaid
flowchart LR
    PR["Push / Pull request"] --> F{"Changed paths"}
    F -->|backend/**| BE["backend job<br/>ruff, mypy, pytest with Postgres service,<br/>coverage gate engine >= 90%"]
    F -->|web/**| FE["web job<br/>eslint, tsc, vitest, vite build,<br/>OpenAPI client drift check"]
    F -->|android/**| AN["android job<br/>ktlint, detekt, unit tests,<br/>assembleDebug APK artefact"]
    F -->|docs/**| DC["docs job<br/>mermaid render check"]
    BE & FE & AN & DC --> G["All required checks green"]
    G --> MERGE["Squash-merge to main"]
    MERGE --> SC["scenario job on main<br/>seed + T01-T21"]
    TAG["Tag vX.Y.Z"] --> REL["release job<br/>build Docker images to GHCR,<br/>signed APK, GitHub Release"]
    REL --> DEP["deploy job<br/>ssh to demo VPS,<br/>docker compose pull and up"]
```

| Workflow | Trigger | Required for merge |
|---|---|---|
| `backend.yml` | PR / push touching `backend/**` | ✔ |
| `web.yml` | PR / push touching `web/**` | ✔ |
| `android.yml` | PR / push touching `android/**` | ✔ |
| `docs.yml` | PR touching `docs/**` | – |
| `scenarios.yml` | push to `main`, nightly | – (a failure opens a bug) |
| `release.yml` | tag `v*` | – |

### 7.5 Environments

| Env | Available from | Hosting | Data | Purpose |
|---|---|---|---|---|
| `dev` | Sprint 1 | Intern laptop, Docker Compose | Seed + ad hoc | Development |
| `ci` | Sprint 1 | GitHub Actions runners | Ephemeral Postgres | Automated tests |
| `demo` | **M2** (2026-10-30) | Small VPS, Caddy (TLS), Docker Compose | Demo dataset (SRS §9) | Field test (sprint 3), reviews, final demo |

---

## 8. Supporting processes

### 8.1 Configuration management

| Item | Managed in | Identification |
|---|---|---|
| Source code (API, Web, Android) | GitHub monorepo | Git SHA + SemVer tag |
| Documents (SRS, SDD, SDP, RTM, user guide) | `docs/` in the same repo | Version in the document header + revision history |
| Database schema | Alembic migrations | Migration revision ID |
| Calculation parameters | `rule_set` rows (versioned) | `company_id` + `version` |
| Build artefacts (Docker images, APK) | GHCR, GitHub Releases | Tag |
| Configuration / secrets | `.env.example` (in repo), GitHub secrets | — |

**Baselines:** the documents at M0; code and documents at each milestone tag.

### 8.2 Verification and validation

| Activity | What | When | Evidence |
|---|---|---|---|
| Document review | SRS/SDD/SDP reviewed by the PO, HR and the academic supervisor | M0; on each change | Approved PR / review comments |
| Code review | Self-review against the DoD checklist; the PO or academic supervisor may review key PRs (engine, security) | Every PR | PR history |
| Automated testing | Unit, integration, scenario and UI tests (SDD §12) | Every PR / nightly | CI reports, coverage |
| Traceability check | RTM updated: every Must requirement → design → test | Each sprint review | RTM status column |
| Field validation | Real-site punch test with H-B employees | Sprint 3 | Field-test report (issues logged) |
| Business validation | HR checks the calculations on the demo dataset against hand-calculated values (incl. §8 case) | Sprint 2 and sprint 4 reviews | Signed-off checklist |
| Acceptance | T01–T21 + end-to-end demo (SRS §8.3) | M4 | Test report, demo |

### 8.3 Documentation plan

| Document | Audience | Produced | Format |
|---|---|---|---|
| SRS, SDD, RTM, SDP | Supervisors, jury, dev | M0, updated per change | Markdown + Mermaid (pandoc export to PDF/DOCX) |
| README (install, run, seed, test) | Developers, jury | Sprint 1, finalised M4 | Markdown |
| API reference | Developers | Continuous (auto) | OpenAPI / Swagger UI |
| Technical documentation (architecture recap, deployment, operations, backups) | IT / maintainers | Sprint 4 | Markdown |
| User guide (HR/Admin, Manager, Employee app) | End users | Sprint 4 | Markdown → PDF, with screenshots |
| Sprint reports | PO, academic supervisor | End of each sprint | Markdown |
| Test report (T01–T21 results, coverage) | Jury, PO | M4 | Markdown generated from CI |

### 8.4 Change control

1. Any request that changes the baseline scope (a new requirement, a changed Must, a changed business rule) is opened as an issue labelled `change-request`.
2. The intern writes an **impact analysis**: affected requirements, design elements and tests (using the RTM), effort, and schedule impact.
3. The **PO decides**: accept (possibly swapping out items of equal effort), defer, or reject. The decision is recorded in the issue.
4. Accepted changes update the SRS/SDD/RTM (version bump + revision history) and the backlog.

Pure business-parameter changes (percentages, tolerances, radius) are **not** change requests. They are configuration handled through the rule-set UI.

### 8.5 Problem resolution

Bugs are GitHub issues with a severity:

| Severity | Definition | Response |
|---|---|---|
| Critical | Data loss or corruption, punches rejected for everyone, security flaw | Fixed before any other work |
| Major | Wrong calculation, broken main flow, T-test failing | Fixed within the current sprint |
| Minor | Cosmetic, workaround exists | Prioritised in the backlog |

Each fixed bug gets a regression test.

### 8.6 Security and privacy process

- Dependency scanning with Dependabot plus `pip-audit` and `npm audit` in CI.
- Secrets are never in the repo.
- Only fictitious personal data is used in `dev`/`demo` (SRS §9).
- The privacy checklist (NFR-LEG-01…05) is reviewed in sprint 3.

---

## 9. Closeout plan

| Step | Date | Content |
|---|---|---|
| Final regression | 2026-11-24/25 | Full T01–T21 run on the demo environment; fixes. |
| Demo rehearsal | 2026-11-26 | Dry run of the demo script (SRS §8.3 chain) with the PO. |
| Final demonstration | 2026-11-27 | Web set-up → assignments → Android punches (incl. offline and auto-exit) → sync → calculation → anomaly correction → OT validation → dashboard → export. |
| Handover package | 2026-11-27 | Tag `v1.0.0`: repo access, README, `docker-compose.yml`, seed scripts, signed APK, OpenAPI doc, technical documentation, user guide, test report, SRS/SDD/RTM/SDP final versions. |
| Project retrospective | 2026-11-27 | What worked, what to change, lessons learned (input for the PFA report). |
| Post-project backlog | 2026-11-27 | Descoped items + out-of-scope options (notifications, QR/NFC, payroll integration) handed over as GitHub issues. |

---

## 10. Appendices

### 10.1 References

| Ref | Document |
|---|---|
| [R1] | Projet.pdf — "Système de POINTAGE & PRÉSENCE" specification |
| [R2] | [SRS v1.0](../srs/SRS.md) |
| [R3] | [SDD v1.0](../sdd/SDD.md) |
| [R4] | [RTM v1.0](../traceability/RTM.md) |
| [R5] | ISO/IEC/IEEE 16326:2019 — Project management |
| [R6] | The Scrum Guide (2020) |

### 10.2 Acronyms

| Term | Meaning |
|---|---|
| SDP | Software Development Plan |
| PO | Product Owner |
| WBS / WP | Work Breakdown Structure / Work Package |
| DoD | Definition of Done |
| CI/CD | Continuous Integration / Continuous Delivery |
| GHCR | GitHub Container Registry |
| RACI | Responsible, Accountable, Consulted, Informed |
| MoSCoW | Must, Should, Could, Won't |

### 10.3 Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 2026-09-30 | Intern | Initial plan: 8 weeks, solo, Scrum 2-week sprints, GitHub + Actions. |
| 1.1 | 2026-09-30 | Intern | Sprint 2 implemented. Deviations: queue + worker recalculation, demo environment delivered as configuration only (VPS pending), `/me/today` switch moved to sprint 3, demo month August 2026. See [sprint 2 report](sprints/sprint-2.md). |
| 1.2 | 2026-09-30 | Intern | Sprint 3 implemented. No descoping. Deviations: safety-close policies renamed (`LAST_KNOWN_INSIDE`, `NONE`; SRS FR-EXT-06 amended), sync contract extended with `sync_device_time`, field test and on-device auto-exit test still pending. See [sprint 3 report](sprints/sprint-3.md). |
| 1.3 | 2026-10-01 | Intern | Sprint 4 implemented; `v1.0.0` ready to tag. No descoping (FR-AUT-05 stays at device-ID logging, FR-PLN-07 partial). Deviations: OT validation final states named `APPROVED`/`REJECTED` (SRS FR-VAL-01 amended), rule-set versions may apply from a date (FR-CAL-07 amended, T18), daily day creation and position retention jobs added, Playwright smoke test replaced by the demo script, user guide in English. Open: demo VPS, field test (T06/T07), CNDP declaration. See [sprint 4 report](sprints/sprint-4.md). |
