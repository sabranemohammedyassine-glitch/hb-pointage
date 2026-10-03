# Sprint 4 report — Web tracking & delivery

| Item | Value |
|---|---|
| Sprint | 4 of 4 (planned 2026-11-16 → 2026-11-27, feature freeze 2026-11-24) |
| Goal | *"HR can review, correct, validate and export a month, and the jury sees the full chain."* |
| Milestone | M4 — Final delivery, `v1.0.0` |
| Outcome | **Goal met in code.** HR reviews the anomaly queue, corrects days without touching raw punches, validates overtime on two levels, locks a payroll month and exports it in PDF, Excel and CSV; the dashboard follows the day. **Open:** the demo VPS, the field test, the signed APK and the final demo itself (§5). |

## 1. M4 exit criteria

| Criterion (SDP §4.4) | Result | Evidence |
|---|---|---|
| All Must requirements implemented (RTM) | ✔ | RTM §4 "Final status". Should items left: FR-AUT-05 (not started, descoping candidate #8) and FR-PLN-07 (partial). |
| T01–T21 pass | ✔ (T06 at unit level) | Every T has a `test_tNN_*` test; `tests/test_acceptance_index.py` checks it. Added this sprint: T16, T17, T18, T19 (renamed), T21 (corrections, validation, exports). |
| No open critical or major bug | ✔ | The bugs found during the sprint are fixed (§4). |
| D1–D10 delivered | ◐ | D1–D5, D7–D9 delivered. D6: debug APK only (the release signing key is not set up). D10: the demo script is written; the demo itself is on 2026-11-27. |
| Final demo done | ☐ | Script in [DEMO_SCRIPT.md](../DEMO_SCRIPT.md); a rehearsal on the demo server is pending (§5). |

## 2. Delivered

- **Backend** (migration `0005`: `correction`, `ot_validation`, `attendance_day.ot_retained_by_category`, `DISMISSED` and `MANAGER_REJECTED` states, `anonymise_positions()`):
  - **Corrections** (FR-ANO-03…06, ADR-19): add, adjust or neutralise a punch, change the site, mark an absence, dismiss an anomaly, each with a mandatory reason and an audit entry. The engine reads the effective punches (`engine/corrections.py`); raw punches are never changed. Revert, and manager corrections confirmed by HR (FR-VAL-06).
  - **Overtime validation** (FR-VAL-01…07): one or two levels per rule set, manager adjustment, HR confirmation or override with a reason; the retained minutes are spread over the categories (ADR-21).
  - **Period lock** (FR-CAL-11): lock/unlock of a month with a reason, refused while days need review unless forced; rule-set versions may apply from a date and re-queue the days since (FR-CAL-07, ADR-22).
  - **Reporting**: report filters shared by every list (company, site, team, department, employee, period); `GET /dashboard/today` and `/dashboard/totals`; employee history; day detail with raw and effective punches, map data, corrections, validations and audit.
  - **Exports** (FR-EXP-01…04, ADR-20): daily and monthly reports in PDF (reportlab), XLSX (openpyxl, real durations) and CSV (UTF-8 BOM, `;`), with their metadata; audited.
  - **Jobs**: expected days created at 02:00 and at start-up, scheduled days expired to absent every 15 min, weekly position retention (NFR-LEG-04). The engine now computes lateness while the employee is still present.
  - Raw punch listings carry employee and site names and new filters (simulated position, offline).
- **Web**: dashboard with tiles refreshed every minute, anomaly days and period chart; anomaly queue and "waiting for HR" tab; day detail drawer with map, corrections (dialog with per-action fields), revert, confirm/reject; overtime validation lists for managers and HR; attendance grid with the SRS §4.13 columns and the month lock; raw punches (table, map, refused attempts); report builder; employee history tab; *Applicable à partir du* on rule versions. Filters live in the URL. French strings are checked by a test.
- **Operations**: `backup` service in the demo stack (daily `pg_dump`, 30-day rotation, `restore.sh`), copied by the deploy workflow. **Restore drill:** a dump of the development database was restored into a scratch database; the row counts matched (382 attendance days).
- **Demo dataset**: two validation levels and manager corrections in the demo rule set; the seeded safety close now carries its `UNCLOSED` flags, and a forgotten exit (`EMP-002`, 19/08) gives HR a day to correct.
- **Docs**: [user guide](../USER_GUIDE.md) (English, with screenshots, and its PDF), [technical documentation](../TECHNICAL.md), [demo script](../DEMO_SCRIPT.md), README; SDD 1.1 (as built: §5.5, §6.2, §8.2, §8.3, §10.3, §12, ADR-19…22); SRS FR-VAL-01 and FR-CAL-07 amended; RTM §4; SDP 1.3.

## 3. Metrics

| Metric | Target | Actual |
|---|---|---|
| Backend tests | — | 238 (42 added), all passing |
| Backend coverage | ≥ 70 % | 93 % |
| Engine coverage (`app/engine`) | ≥ 90 % | 100 % |
| Web tests | — | 31 (11 added), all passing; lint, type-check and build clean |
| Android unit tests | — | 36, unchanged this sprint |
| Acceptance tests | T01–T21 | All automated and passing (T06 at unit level) |
| Must requirements done | 100 % at M4 | 100 % (RTM §4) |

## 4. Decisions, deviations and bugs

| Topic | Plan / spec | What was done | Reason |
|---|---|---|---|
| Descoping | Candidates #1–#12 if needed | None applied | Decided at sprint planning. |
| Correction storage | SDD §5.5 `anomaly.service.effective_punches(day)` | Pure `engine.corrections` applied before day attachment; an added punch is an `HR_CORRECTION` row (ADR-19) | Punches are insert-only; anomalies need a real punch id; an adjusted time may change the day. |
| Validation state names | `HR_APPROVED` / `HR_REJECTED` | `APPROVED` / `REJECTED` kept from sprint 2, `MANAGER_REJECTED` added; SRS amended | No data migration for a rename. |
| Rule change and past days (T18) | "Changing `overtime_mode` recalculates the open period" | Rule versions take an optional `effective_from` date (ADR-22) | Versions applied only from their creation, so a rule change never reached the open month. |
| Day detail endpoint | Extend `GET /attendance-days/{id}` | New `GET /attendance-days/{id}/detail` | Keeps the list and single-day contract unchanged for the existing clients. |
| Expected days (DE-JOB-03) | Nightly job | Daily queueing at 02:00 + expiry every 15 min | Without them, absent employees never showed on the dashboard. |
| Anomaly severity | Configurable per rule set (SDD §8.2) | Fixed in the engine | Not needed by H-B; documented. |
| Playwright smoke test | SDD §12 | Replaced by the manual demo script | Needs a running backend in Web CI; time went to the scenario tests. |
| User guide | Markdown → PDF with screenshots | English, PDF rendered with Chromium | Language chosen at sprint planning; pandoc is not available on the build machine. |
| Bug: validation list returned 422 | — | `?level=2` was not coerced into `Literal[1, 2]`; fixed and tested | Found on the screens. |
| Bug: lateness of present employees | — | Computed only once the day was closed; now computed at arrival | The dashboard counted no late arrivals. |
| Bug: day drawer header under the app bar; a French strings section broken | — | Fixed; a test now checks every translation key | Found on the screens. |

## 5. Open actions

| # | Action | Owner |
|---|---|---|
| 1 | Provision the demo VPS, set the `demo` secrets and run `deploy-demo` with a fresh demo dataset (carried over since sprint 2). | Intern |
| 2 | Field test at an H-B site with 1–2 employees and a physical phone (T06, T07), and the on-device auto-exit test. | Intern / H-B PO |
| 3 | Rehearse the demo on the demo server, record the fallback video, run the final demo (D10). | Intern |
| 4 | Create the release signing key and build the signed demo APK (D6). | Intern |
| 5 | Merge `develop` into `main`, tag `v0.3.0` (sprint 3) and `v1.0.0`. | Intern |
| 6 | CNDP declaration for employee geolocation (NFR-LEG-01); answers to SRS §10.4; confirm the 2026 religious holidays. | H-B PO / HR |
| 7 | Business validation: HR checks the August calculations against hand-calculated values (SDP §7). | H-B HR |

## 6. Final retrospective

- **Worked well:** the pure engine with golden and property tests absorbed every new rule (corrections, dismissals, lateness while present) without regressions; vertical slices (API + Web + tests) kept every feature demoable; the acceptance-test index makes the T01–T21 status visible at a glance.
- **To improve:** the demo environment and the field test slipped from sprint to sprint because they depend on external access; they should have been booked with H-B at kick-off. Screen checks found three bugs that the tests missed: a browser smoke test in CI would catch them earlier.
- **For a next phase:** device binding (FR-AUT-05), schedule-grid versioning (FR-PLN-07), configurable anomaly severity, a Playwright smoke test, and code-splitting of the Web bundle.
