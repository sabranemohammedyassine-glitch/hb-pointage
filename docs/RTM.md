# Requirements Traceability Matrix (RTM)

Attendance & Presence System, H-B PREMIUM COPRO. Version 1.0, 2026-09-30.

This matrix links **source** (project specification sections, client decisions `CD`) to **requirements** ([SRS](./SRS.md)), then to **design elements** ([SDD](./SDD.md)), then to **tests**.

---

## 1. Source coverage (specification → SRS)

Every bullet of the source specification maps to at least one requirement.

| Spec § | Source item | SRS requirement(s) |
|---|---|---|
| p.2 Objectives | Digitise IN/OUT punches from Android | FR-MOB-04, FR-PNT-01…04 |
| p.2 | Centralise punches of all sites in one Web app | FR-DSH-06, FR-ORG-02 |
| p.2 | Associate punch with employee, site, date, time, GPS | FR-PNT-01, FR-PNT-04, FR-PNT-05 |
| p.2 | Automatic exit detection | FR-EXT-01…09 |
| p.2 | Schedules per employee, team or site | FR-PLN-01, FR-PLN-04, FR-PLN-05 |
| p.2 | Lateness, early departure, presence, worked time, OT | FR-CAL-02, BR-01…11 |
| p.2 | Daily and monthly reports | FR-EXP-01…04, FR-CAL-09 |
| p.2 | Parameterised logic, Moroccan context, no hard-coding | FR-CAL-03, CON-3, NFR-LEG-05, BR-15 |
| p.2 Result | End-to-end prototype | SRS §8.3 |
| §1 Mobile | Authentication | FR-AUT-02, FR-MOB-01 |
| §1 Mobile | Show site and schedule of the day | FR-MOB-02 |
| §1 Mobile | Punch IN with date/time and GPS | FR-MOB-04, FR-PNT-01…07 |
| §1 Mobile | Manual punch OUT | FR-PNT-08 |
| §1 Mobile | Auto-exit detection by configuration | FR-EXT-01…09 |
| §1 Mobile | Current status (not punched / present / exited / anomaly) | FR-MOB-03 |
| §1 Mobile | Recent punch history | FR-MOB-05 |
| §1 Mobile | Simple schedule view | FR-MOB-06 |
| §1 Web | Company and sites management | FR-ORG-01, FR-ORG-02 |
| §1 Web | Employees and assignments | FR-ORG-03…05 |
| §1 Web | Schedules, hours, breaks, tolerances | FR-PLN-01, FR-PLN-02 |
| §1 Web | View mobile punches | FR-DSH-06 |
| §1 Web | Controlled correction/validation of anomalies with traceability | FR-ANO-01…06, FR-VAL-* |
| §1 Web | Daily and monthly time calculation | FR-CAL-01, FR-CAL-09 |
| §1 Web | Presence dashboard | FR-DSH-01…05 |
| §1 Web | PDF / Excel / CSV exports | FR-EXP-01 |
| §1 Tech | Clear architecture: API, DB, admin UI | CON-1, NFR-MNT-01/02 |
| §2 | Company has one or more sites | FR-ORG-01, FR-ORG-02 |
| §2 | Principal site + temporary assignments | FR-ORG-04 |
| §2 | Site: city, type, indicative hours, configurable GPS radius | FR-ORG-02 |
| §2 Employee | Matricule, name, job, service | FR-ORG-03 |
| §2 Employee | Principal site | FR-ORG-03, FR-ORG-04 |
| §2 Employee | Schedule or schedule group | FR-ORG-03, FR-PLN-04 |
| §2 Employee | Active/inactive | FR-ORG-03, FR-AUT-06 |
| §2 Employee | Mobile login identifier | FR-ORG-03, FR-AUT-02 |
| §2 Employee | Hire date and HR info | FR-ORG-03 |
| §2 Employee | Assignment history for past-punch consistency | FR-ORG-05 |
| §3 | Moroccan demo dataset (8 employees) | SRS §9.2 |
| §3 | Varied data (admin, field, team, multi-site, different hours) | SRS §9.1, §9.2 |
| §3 Scenarios | Normal day | SRS §9.3, T01 |
| §3 Scenarios | A few minutes late | T02 |
| §3 Scenarios | Early departure | T03 |
| §3 Scenarios | Hours after schedule end | T04 |
| §3 Scenarios | Forgotten exit + automatic exit | T05 |
| §3 Scenarios | Punch attempt outside zone | T07 |
| §3 Scenarios | Employee without schedule | T20, FR-CAL-10 |
| §3 Scenarios | Authorised work on another site | T12, FR-ORG-04 |
| §4 Types | Fixed, variable, team, site, exception | FR-PLN-01 |
| §4 Params | Working days | FR-PLN-02 |
| §4 Params | Expected IN/OUT | FR-PLN-02 |
| §4 Params | Break duration / rule | FR-PLN-02, BR-04 |
| §4 Params | Lateness tolerance | FR-PLN-02, BR-01 |
| §4 Params | Early-departure tolerance | FR-PLN-02, BR-02 |
| §4 Params | OT threshold | FR-PLN-02, BR-10 |
| §4 Params | Max auto-close time | FR-PLN-02, FR-EXT-05 |
| §4 Params | OT validation rule (auto / HR-manager) | FR-CAL-06, FR-VAL-01…04 |
| §4 Important | No hard-coded hours; same engine for all sites/teams | CON-3, FR-CAL-03 |
| §5 Scenario | Steps 1–7 of punch IN | SRS §4.5, UC-01 |
| §5 | Manual OUT | FR-PNT-08 |
| §5 | Auto-exit for forgotten or real exit | FR-EXT-01, FR-EXT-05 |
| §5 Auto-exit | Detect leaving GPS zone | FR-EXT-01 |
| §5 Auto-exit | Configurable grace delay | FR-EXT-02 |
| §5 Auto-exit | Confirmation by successive positions | FR-EXT-03 |
| §5 Auto-exit | Safety close at max time | FR-EXT-05, FR-EXT-06 |
| §5 Auto-exit | "Automatic exit" indicator | FR-EXT-07 |
| §5 Auto-exit | Flag day as anomaly when uncertain | FR-EXT-08 |
| §5 Auto-exit | Android background limits → server fallback | CON-4, FR-EXT-05 |
| §5 Data | Employee, type, server time, device time, lat, lng, accuracy, site, source, device, validation status, comment/anomaly | FR-PNT-04 |
| §6 | Entity list (Societe … AuditLog) | SRS §7.1 |
| §6 | Raw punches never replaced by results | CON-6, DR-01, DR-02 |
| §6 | JourneePresence recalculable after schedule/rule change | FR-CAL-07 |
| §6 | Correction keeps original, new value, user, date, reason | FR-ANO-04 |
| §7 | 44 h/week, ~191 h/month, configurable | BR-15, FR-CAL-09 |
| §7 | Lateness, early departure, gross, net, normal, surplus, OT, anomaly formulas | BR-01…11, FR-ANO-01 |
| §7 | Categories day/night/rest/holiday with admin-configurable % | FR-CAL-05, BR-13, BR-14 |
| §8 | Reference case | SRS §4.14.2, T13 |
| §8 | Define and parameterise the OT policy explicitly | FR-CAL-04 |
| §8 | Web result columns | SRS §4.13, FR-DSH-05 |
| §9 | T01–T12 | SRS §8.2 |
| §9 Controls | OUT not before IN | BR-20 |
| §9 Controls | New IN accounts for open day | BR-21 |
| §9 Controls | Reproducible calculations | BR-25, FR-CAL-08 |
| §9 Controls | Server-consistent time despite phone clock drift | BR-24, CON-5 |
| §10 Dashboard | Present / absent / late / exited today | FR-DSH-01 |
| §10 Dashboard | Filters: company, site, service, employee, period | FR-DSH-02 |
| §10 Dashboard | Anomaly days to process | FR-DSH-03, FR-ANO-02 |
| §10 Dashboard | Normal and OT totals per period | FR-DSH-04 |
| §10 Dashboard | Employee history with daily detail | FR-DSH-05 |
| §10 Dashboard | Exports PDF/Excel/CSV | FR-EXP-01 |
| §10 Deliverables | Android app, Web app, documented API + DB, install scripts, demo dataset, docs, tests, versioned code | NFR-MNT-02/03, NFR-PRT-01, SRS §9, SDD §12 |
| §10 Optional | Offline mode + deferred sync (**selected**) | FR-SYN-01…06 |
| §10 Optional | Manager validation (**selected**) | FR-VAL-01…07 |
| §10 Optional | Notifications, QR/NFC, payroll export, advanced stats, biometrics | Out of scope (SRS §1.3) |

---

## 2. Requirements → design → tests

### 2.1 Functional requirements

| Requirement | Design element(s) | Test(s) |
|---|---|---|
| FR-AUT-01 | DE-API-01, DE-SEC-01/02, DE-WEB-01 | API auth tests |
| FR-AUT-02 | DE-API-01, DE-AND-01 | Android login test |
| FR-AUT-03 | DE-SEC-03, DE-WEB (RequireRole) | T21 |
| FR-AUT-04 | DE-SEC-03 (repository scope filter) | T21 |
| FR-AUT-05 | DE-SEC-04, DE-DB (`device`) | API device-binding test |
| FR-AUT-06 | DE-API-01, DE-API-05 | API inactive-employee test |
| FR-AUT-07 | DE-API-02 | API test |
| FR-ORG-01…03 | DE-API-02, DE-WEB-03, DE-DB-01 | API CRUD tests |
| FR-ORG-04 | DE-API-02, DE-DB-02 (exclusion constraint) | T12 |
| FR-ORG-05 | DE-DB-02, DE-ENG-01 (date-valid lookup) | T12 |
| FR-ORG-06/07 | DE-API-02, DE-DB (`team`, `user_scope`) | T21 |
| FR-ORG-08 | DE-DB-00 (soft deactivation), FK `RESTRICT` | API test |
| FR-PLN-01 | DE-ENG-01, DE-DB (`schedule`, `schedule_day`) | Engine unit tests |
| FR-PLN-02 | DE-DB (`schedule_day`), DE-WEB-04 | Engine unit tests |
| FR-PLN-03 | DE-ENG-01 (`build`), DE-ENG-07, DE-DB-03 | T10 |
| FR-PLN-04/05 | DE-ENG-01, DE-DB (`schedule_assignment`, `schedule_exception`) | Resolver unit tests, T12 |
| FR-PLN-06 | DE-DB (`absence`, `holiday`), DE-ENG-01 | T11 |
| FR-PLN-07 | DE-DB (`schedule.version`, `rule_set.version`), ADR-07 | T18 |
| FR-PLN-08 | `GET /schedules/resolve`, DE-WEB-04 | API test |
| FR-MOB-01…03 | DE-AND-01/02, `GET /me/today` | Android UI tests |
| FR-MOB-04 | DE-AND-02/04, `POST /punches` | T01 |
| FR-MOB-05/06 | DE-AND-08, `GET /me/punches`, `GET /me/schedule` | Android UI tests |
| FR-MOB-07 | DE-AND-09 | Manual check |
| FR-MOB-08 | DE-AND-02 | Android UI tests |
| FR-MOB-09 | DE-WEB i18n, Android string resources | Review |
| FR-PNT-01/02 | DE-AND-03/04, DE-ENG-06 | Android unit tests |
| FR-PNT-03 | DE-API-05, DE-ENG-06 | T07 |
| FR-PNT-04 | DE-DB (`punch`) | T01 |
| FR-PNT-05 | DE-API-05 (assignment at date) | T12 |
| FR-PNT-06 | DE-ENG-06, SDD §9.6 policy mapping | T07 |
| FR-PNT-07 | DE-ENG-06 | T08 |
| FR-PNT-08 | DE-API-05 | T03, T17 |
| FR-PNT-09 | DE-DB-02 (`client_uuid` unique), DE-ENG-02 | T09 |
| FR-PNT-10 | `rejected_punch_attempt` table | T07 |
| FR-PNT-11 | DE-AND-03, DE-SEC-05 | T19 |
| FR-EXT-01…04 | DE-AND-06/07, SDD §9.4 | T06, Android mock-location test |
| FR-EXT-05/06 | DE-JOB-01, SDD §9.5 | T05 |
| FR-EXT-07 | `punch.source`, DE-WEB-06/07, DE-AND-08 | T05 |
| FR-EXT-08 | SDD §9.4 server handling, DE-API-07 | T05 |
| FR-EXT-09 | `rule_set.auto_exit_enabled` | API test |
| FR-SYN-01/02 | DE-AND-04/05 | T14, Android sync test |
| FR-SYN-03 | DE-DB-02 (`client_uuid`) | T09, T14 |
| FR-SYN-04 | DE-ENG-07, SDD §9.7 | T14, T15 |
| FR-SYN-05 | DE-API-05 | T14 |
| FR-SYN-06 | `GET /me/context-cache`, Room cache | Android test |
| FR-CAL-01/02 | DE-API-06, DE-ENG-03 | T01–T04, T13 |
| FR-CAL-03 | DE-DB (`rule_set`), ADR-03 | T18 |
| FR-CAL-04 | DE-ENG-03 (`overtime_mode`), ADR-06 | T13, T18 |
| FR-CAL-05 | DE-ENG-04, DE-DB (`premium_category`) | T11 |
| FR-CAL-06 | DE-API-08 | T04, T16 |
| FR-CAL-07 | SDD §7.7, DE-JOB-02 | T17, T18 |
| FR-CAL-08 | `attendance_day.rule_set_version`, `input_hash` | Property tests, T18 |
| FR-CAL-09 | DE-ENG-05 | Engine unit tests |
| FR-CAL-10 | DE-ENG-03 (`rd is None`) | T20 |
| FR-CAL-11 | `period_lock`, DE-API-06 | T18 |
| FR-ANO-01 | DE-ENG-02/03, DE-API-05/07 | T05, T07–T09, T19, T20 |
| FR-ANO-02 | `GET /anomalies`, DE-WEB-08 | Web test |
| FR-ANO-03/04 | DE-API-07/10, DE-DB-04, ADR-08 | T17 |
| FR-ANO-05 | `POST /corrections/{id}/revert` | API test |
| FR-ANO-06 | SDD §8.1, §8.2 | T17 |
| FR-VAL-01…05 | DE-API-08, SDD §8.3 | T16 |
| FR-VAL-06 | Configuration flag in `rule_set` | API test |
| FR-VAL-07 | DE-API-10 | T16 |
| FR-DSH-01…04 | DE-API-09, DE-WEB-02 | Web / API tests |
| FR-DSH-05/06 | DE-WEB-06/07 | Web test |
| FR-EXP-01…04 | DE-API-09, DE-WEB-10 | Export tests (row counts, totals match DB) |

### 2.2 Business rules

| Rule | Design element | Test(s) |
|---|---|---|
| BR-01, BR-02 | DE-ENG-03 (`retained`) | T02, T03, T13 |
| BR-03…BR-09 | DE-ENG-03 | T01, T04, T13 |
| BR-10, BR-11 | DE-ENG-03, DE-API-08 | T04, T13, T16 |
| BR-12 | DE-ENG-07, SDD §9.2 | T10 |
| BR-13, BR-14 | DE-ENG-04 | T11 |
| BR-15 | DE-ENG-05, `rule_set.weekly_base_min` | Engine unit tests |
| BR-20…BR-23 | DE-ENG-02 | T09, pairing unit tests |
| BR-24 | DE-ENG-07, SDD §9.7 | T14, T15 |
| BR-25 | ADR-02/03, `input_hash` | Property tests |

### 2.3 Non-functional requirements

| Requirement | Design element(s) | Verification |
|---|---|---|
| NFR-PERF-01…03 | DE-ARC-02 (stateless API), DE-DB-02 indexes | Load test (Locust, 100 concurrent punches) |
| NFR-SEC-01 | Reverse proxy TLS | Config review |
| NFR-SEC-02 | DE-SEC-01/02 | Unit tests |
| NFR-SEC-03 | DE-SEC-03 | T21 |
| NFR-SEC-04 | DE-SEC-06 | DB permission test |
| NFR-SEC-05 | DE-SEC-05 | T15, T19 |
| NFR-SEC-06 | DE-SEC-07 | Review |
| NFR-SEC-07 | DE-SEC-02 | API test |
| NFR-REL-01 | DE-AND-04/05 (Room, WorkManager) | T14, reboot test |
| NFR-REL-02 | ADR-02/03 | Property tests |
| NFR-REL-03 | DE-JOB-05 | Restore drill |
| NFR-REL-04 | Advisory locks, deterministic UUIDs (SDD §9.5) | Job re-run test |
| NFR-USA-01…04 | DE-AND-02, DE-WEB-*, i18n | Usability walkthrough with HR |
| NFR-MNT-01 | DE-API-00, DE-ENG | Coverage report ≥ 90 % (engine) |
| NFR-MNT-02/03 | OpenAPI, Alembic, Git, README | Review |
| NFR-PRT-01/02 | Docker Compose, Android minSdk 26 | Clean-machine install |
| NFR-LEG-01…05 | DE-SEC-08, DE-JOB-04, rule sets in DB | Privacy review, CNDP checklist |

---

## 3. Tests → requirements (reverse view)

| Test | Situation | Requirements covered |
|---|---|---|
| T01 | Normal IN/OUT | FR-MOB-04, FR-PNT-04, FR-CAL-01/02, BR-03…07 |
| T02 | Late IN | BR-01 |
| T03 | Early OUT | BR-02, FR-PNT-08 |
| T04 | OUT after schedule | BR-08…11, FR-CAL-06 |
| T05 | Forgotten OUT | FR-EXT-05…08, FR-ANO-01 |
| T06 | Temporary GPS exit | FR-EXT-02/03 |
| T07 | Out-of-zone punch | FR-PNT-03/06/10 |
| T08 | GPS unavailable | FR-PNT-07 |
| T09 | Double punch | FR-PNT-09, FR-SYN-03, BR-21 |
| T10 | Night shift | FR-PLN-03, BR-12 |
| T11 | Holiday / rest day | FR-PLN-06, FR-CAL-05, BR-13/14 |
| T12 | Site change | FR-ORG-04/05, FR-PNT-05, FR-PLN-05 |
| T13 | §8 golden case | FR-CAL-02/04, BR-01…10 |
| T14 | Offline sync | FR-SYN-01…05, BR-24, NFR-REL-01 |
| T15 | Clock drift | BR-24, CON-5, NFR-SEC-05 |
| T16 | Two-level OT validation | FR-VAL-01…07, BR-11 |
| T17 | HR correction | FR-ANO-03…06, FR-CAL-07 |
| T18 | Rule change and recalculation | FR-CAL-03/07/08/11, FR-PLN-07 |
| T19 | Mock location | FR-PNT-11, NFR-SEC-05 |
| T20 | No schedule | FR-CAL-10 |
| T21 | RBAC scope | FR-AUT-03/04, NFR-SEC-03 |

---

## 4. Implementation status

Updated at each sprint review (SDP §8.2). **Done** = implemented, merged and covered by automated tests; **Partial** = the sprint delivered part of the requirement, and the rest is scheduled.

### Sprint 1 — Foundations (`v0.1.0`)

| Requirement | Status | Evidence (tests) | Notes |
|---|---|---|---|
| FR-AUT-01 | Done | `backend/tests/integration/test_auth.py`, `web/src/auth/auth.test.tsx` | Access JWT 15 min; refresh in an httpOnly cookie, rotated, with reuse detection. |
| FR-AUT-02 | Done | `test_auth.py::test_mobile_login_*`, Android `LoginViewModelTest` | Login with mobile identifier + PIN; device ID logged. |
| FR-AUT-03 | Done | `test_org.py` (role checks), `RequireRole` tests | Enforced server-side on every endpoint; the web guard mirrors it. |
| FR-AUT-04 | Done | `test_org.py::test_manager_sees_only_scoped_*`, `test_manager_scope_via_team` | Company scope + manager site/team scope in the repository layer (early T21 slice). |
| FR-AUT-05 | Not started | — | Descoping candidate #8: device ID is only logged. |
| FR-AUT-06 | Done | `test_auth.py::test_inactive_employee_cannot_login_or_use_token` | Checked on every request; sessions revoked on deactivation. |
| FR-AUT-07 | Done | `test_org.py::test_reset_credentials_admin_only` | New PIN shown once; all sessions revoked. |
| FR-ORG-01…03 | Done | `test_org.py` | API + Web CRUD; site map picker with radius. |
| FR-ORG-04 | Done | `test_org.py::test_overlapping_principal_assignment_rejected_temporary_allowed` | `EXCLUDE` constraint on principal periods. |
| FR-ORG-05 | Partial | same | History kept; the site used by past punches is stored on the punch. T12 is completed in sprint 3. |
| FR-ORG-06/07 | Done | `test_org.py::test_team_membership_overlap`, `test_company_admin_manages_users_*` | Teams with dated membership; manager scopes. |
| FR-ORG-08 | Done | `test_org.py::test_no_delete_endpoints` | No `DELETE` routes; FKs are `RESTRICT`. |
| FR-MOB-01 | Done | Android `LoginViewModelTest` | Encrypted token store; refresh on 401; logout. |
| FR-MOB-02/03 | Partial | `test_punch.py::test_me_today_status_follows_punches` | Site and provisional status only; the schedule is added in sprint 2. |
| FR-MOB-04 | Done | Android `HomeUiStateTest` | Buttons enabled according to status. |
| FR-PNT-01 | Done | Android `PunchRequestFactoryTest` | Lat/lng/accuracy, device time, monotonic clock, boot count, device ID, client UUID. |
| FR-PNT-04 | Done | `test_punch.py::test_punch_in_is_stored_with_server_time_and_distance` | Full punch record; server time is authoritative. |
| FR-PNT-05 | Partial | `test_punch.py`, `tests/unit/test_geo.py` | Site of the assignment valid at the date, nearest site in zone. |
| FR-PNT-06/07 | Partial | `test_punch.py::test_out_of_zone_*`, `test_no_gps_is_flagged` | Flagged as anomalies; the configurable `BLOCK`/`REFUSE` policies are in sprint 3. |
| FR-PNT-09 | Partial | `test_punch.py::test_replay_is_idempotent` | Idempotent on client UUID; coherence rules BR-20…23 are in sprint 3. |
| NFR-SEC-02/07 | Done | `test_auth.py` | Argon2id; 5 login attempts per 5 min per login + IP. |
| NFR-SEC-04, DR-01 | Done | `test_punch.py::test_punch_table_is_append_only_for_app_role` | `app_rw` role has no UPDATE/DELETE on `punch`/`audit_log`. |
| NFR-SEC-06 | Partial | — | Tokens in EncryptedSharedPreferences; the SQLCipher offline queue is in sprint 3. |
| NFR-MNT-02/03 | Done | CI `backend.yml` (OpenAPI drift, `alembic check`) | OpenAPI-generated TS client; README. |
| NFR-PRT-01 | Done | Manual: `docker compose up` | db + api + web. |

### Sprint 2 — Planning & engine (`v0.2.0`)

| Requirement | Status | Evidence (tests) | Notes |
|---|---|---|---|
| FR-PLN-01/02 | Done | `tests/integration/test_planning.py`, `tests/unit/engine/test_resolver.py`, `web/.../ScheduleDaysForm.test.tsx` | The 5 types; per-weekday grid (per rotation slot for SHIFT). |
| FR-PLN-03, BR-12 | Done | `tests/scenarios/test_engine_scenarios.py::test_t10_*`, `test_attendance.py::test_night_shift_day_is_the_start_date`, `test_timeutil.py` | T10. |
| FR-PLN-04/05 | Done | `test_resolver.py::test_precedence_*`, `test_planning.py::test_overlapping_assignment_conflicts` | DR-04 via `EXCLUDE` constraint. |
| FR-PLN-06 | Done | `test_engine_scenarios.py::test_t11_*`, `test_planning.py::test_hr_records_absence_*`, `test_holidays_copy_year` | T11; absences give `EXCUSED` days. |
| FR-PLN-07 | Partial | `test_attendance.py::test_schedule_change_is_recalculated_by_the_queue` | History through assignment periods and `schedule.version`; the day grid of an old version is kept in the audit log only. |
| FR-PLN-08 | Done | `test_attendance.py::test_resolve_preview` | `GET /schedules/resolve` and the Web preview tab. |
| FR-CAL-01/02 | Done | `test_engine_scenarios.py`, `test_calculator.py`, `test_attendance.py::test_t13_end_to_end` | T01–T04, T13 golden. |
| FR-CAL-03 | Done | `test_rules.py` | All thresholds from the rule set and schedule. |
| FR-CAL-04 | Done | `test_t13_after_scheduled_end_mode` | Both values always stored. |
| FR-CAL-05 | Done | `test_categorizer.py`, `test_t11_*` | 6 categories; night band 21:00–06:00. |
| FR-CAL-06 | Done | `test_t13_automatic_validation_retains_ot`, `test_decided_validation_survives_same_candidate` | Validation screens in sprint 4. |
| FR-CAL-07 | Done | `test_planning.py::test_replace_days_bumps_version_and_enqueues`, `test_attendance.py::test_recalculate_endpoint_queues_the_period` | Queue + worker (ADR-12). |
| FR-CAL-08, BR-25 | Done | `test_properties.py` (reproducibility), `test_unchanged_inputs_are_skipped` | Rule-set and schedule versions stored per day. |
| FR-CAL-09 | Done | `test_aggregator.py`, `test_totals_by_week_and_month` | ISO weeks, calendar months, 44 h / 191 h. |
| FR-CAL-10 | Done | `test_t20_*` | T20. |
| FR-CAL-11 | Not started | — | `period_lock` table exists; endpoints in sprint 4. |
| BR-01…11, BR-13…15 | Done | `tests/unit/engine/*`, `test_properties.py` | Engine coverage 100 %. |
| BR-20…23 | Partial | `test_pairing.py` | Enforced by the engine when pairing; rejection at punch time is in sprint 3. |
| FR-MOB-02/03 | Partial | `test_attendance.py::test_punch_returns_its_attendance_day` | The punch response carries the day status; `/me/today` on attendance days moves to sprint 3. |

### Sprint 3 — Android punching (`v0.3.0`)

| Requirement | Status | Evidence (tests) | Notes |
|---|---|---|---|
| FR-MOB-02/03 | Done | `test_me.py::test_today_carries_schedule_settings_and_status`, `test_out_without_in_shows_anomaly` | Status from the attendance day (SDD §8.1 projection); schedule of the day on Home. |
| FR-MOB-05/06 | Done | `test_me.py::test_history`, `test_schedule_two_weeks`, Android `HistoryUiStateTest` | History with source and sync badges; current and next week. |
| FR-MOB-07 | Done | Android `PermissionStepsTest`; manual check on emulator | Rationale → fine → background (auto-exit only) → notifications; each step can be postponed. |
| FR-MOB-08 | Done | Android `PunchRepositoryTest` | Accepted / refused (reason) / queued offline feedback. |
| FR-PNT-02 | Done | Android `GeoTest` | Local pre-check; an IN the server would refuse asks for confirmation. |
| FR-PNT-03, FR-PNT-06 | Done | `test_punch_policies.py::test_t07_*` | T07: `BLOCK` refuses and logs; site policy overrides the rule set. |
| FR-PNT-05, FR-ORG-05 | Done | `test_punch_policies.py::test_t12_site_follows_the_assignment_of_the_event_date` | T12. |
| FR-PNT-07 | Done | `test_punch_policies.py::test_t08_*` | T08: `REFUSE` and anomaly modes. |
| FR-PNT-08 | Done | `test_t07_out_of_zone_exit_is_accepted_even_when_blocking` | An OUT is never refused by the GPS or zone policies. |
| FR-PNT-09, BR-20…23 | Done | `test_t09_*`, `tests/unit/engine/test_ingest.py` | T09: debounced duplicate not stored; `INCOHERENT_SEQUENCE`, `MISSING_IN`. |
| FR-PNT-10 | Done | `test_t07_block_refuses_*`, `test_t08_refuse_mode`, `test_raw_and_rejected_listings_are_scoped` | Every refusal logged; `GET /punches/rejected`. Web page in sprint 4. |
| FR-PNT-11 | Done | `test_t19_mock_location_is_an_anomaly_on_the_day` (renamed in sprint 4) | Punch flags become day anomalies (ADR-14). |
| FR-EXT-01…04 | Done | Android `GraceSamplerTest` (T06); `test_certain_auto_exit_is_dated_at_the_first_out_fix` | Geofence + grace sampler + backstop (ADR-17). **T06 still to be confirmed at the field test.** |
| FR-EXT-05/06 | Done | `test_safety_close.py::test_t05_*` | T05 with `PLANNED_END`, `LAST_KNOWN_INSIDE`, `NONE` (ADR-16, SRS amended). |
| FR-EXT-07 | Done | Android History/Home source labels | Web raw-punch view in sprint 4. |
| FR-EXT-08 | Done | `test_uncertain_auto_exit_is_flagged`, `test_offline_auto_exit_is_uncertain`, `test_t05_planned_end` | |
| FR-SYN-01/02 | Done | Android `SyncProcessorTest`, `PunchRepositoryTest`, instrumented `PointageDbTest` | Room + SQLCipher (ADR-18); verified end to end on the emulator (airplane mode). |
| FR-SYN-03…05, BR-24 | Done | `test_sync.py` (T14), `test_punch_policies.py::test_t15_*`, `tests/unit/engine/test_eventtime.py` | T14, T15. |
| FR-SYN-06 | Done | `test_me.py::test_context_cache` | 7 days of sites, schedules and settings cached per employee. |
| NFR-LEG-03 | Done | `test_me.py::test_consent_is_recorded_once` | Consent screen; `device.consent_at` (migration `0004`), audited. |
| NFR-SEC-06 | Done | instrumented `PointageDbTest` | SQLCipher offline queue. |
| FR-AUT-05 | Not started | — | Descoping candidate #8 kept: device ID logged only. |

### Sprint 4 — Web tracking & delivery (`v1.0.0`)

| Requirement | Status | Evidence (tests) | Notes |
|---|---|---|---|
| FR-ANO-01 | Done | `test_corrections.py`, `test_engine_scenarios.py` | All codes stored with severity and lifecycle (`OPEN`, `RESOLVED`, `DISMISSED`, `AUTO_CLEARED`). Severity per code fixed in the engine (SDD §8.2). |
| FR-ANO-02 | Done | `test_corrections.py::test_anomaly_queue_filters`, `test_t21_manager_cannot_correct_outside_scope` | Queue of days, filters by company, site, team, department, employee, code, severity, status and period. Web *Anomalies*. |
| FR-ANO-03 | Done | `test_corrections.py` (every action), `CorrectionDialog.test.tsx` | Add, adjust, neutralise, change site, mark absence, dismiss; reason mandatory (API and database check). |
| FR-ANO-04 | Done | `test_t17_hr_adds_a_missing_exit` | **T17.** Raw punch unchanged; correction and audit hold old/new value, user, date and reason (ADR-19). |
| FR-ANO-05 | Done | `test_adjust_then_revert`, `test_dismiss_a_blocking_anomaly_then_revert` | Revert with a reason, audited; the anomaly reopens. |
| FR-ANO-06 | Done | `test_t17_*`, `test_dismiss_*`, `test_dismissed_blocking_anomaly_no_longer_blocks` | Resolving or dismissing every blocking anomaly gives `VALID` or `PENDING_VALIDATION`. |
| FR-VAL-01…03 | Done | `test_validation.py::test_t16_two_level_validation`, `test_comments_and_bounds`, `validation.test.tsx` | **T16.** Manager adjusts 45 of 66, HR approves, retained 45. HR overrides only with a comment. State names amended in the SRS. |
| FR-VAL-04 | Done | `test_single_level_hr_only` | One or two levels per rule set. |
| FR-VAL-05 | Done | `test_t16_*`, `test_pending_overtime_is_not_retained`, `test_exports.py::test_daily_csv` | Only automatic or HR-approved overtime is retained in totals and exports; per category in `ot_retained_by_category` (ADR-21). |
| FR-VAL-06 | Done | `test_manager_correction_waits_for_hr` | Manager corrections stored `PENDING_HR`, applied on HR confirmation (`manager_can_correct`). |
| FR-VAL-07 | Done | `test_t16_*` (audit rows per level) | |
| FR-CAL-07 | Done | `test_periods.py::test_t18_*` | Rule versions apply from a date and re-queue the days since (ADR-22). |
| FR-CAL-11 | Done | `test_periods.py` | **T18.** Lock refused while days need review (unless forced), locked days never recalculated, corrected or validated; unlock audited and re-queued. |
| FR-DSH-01 | Done | `test_reporting.py::test_dashboard_today`, `DashboardPage.test.tsx` | Present / exited / late / absent / not arrived / anomaly / excused; polled every 60 s. Lateness is now known while the employee is present. |
| FR-DSH-02 | Done | `test_reporting.py` (site filter, manager scope), `ReportFilterBar.test.tsx` | Shared filter bar kept in the URL. |
| FR-DSH-03 | Done | `test_dashboard_today` | Latest anomaly days on the dashboard. |
| FR-DSH-04 | Done | `test_dashboard_totals_and_history` | Normal hours, candidate / retained / pending overtime per category with premiums, daily chart. |
| FR-DSH-05 | Done | `test_dashboard_totals_and_history`, `test_corrections.py` (detail) | Employee history tab; day detail with raw and effective punches, map, corrections and audit. |
| FR-DSH-06 | Done | `test_punch_listing_carries_names` | Raw punch table with full metadata and a map view; refused attempts tab. |
| FR-EXP-01…03 | Done | `test_exports.py` | Daily and monthly reports in PDF, XLSX and CSV, within filters and scope (T21) (ADR-20). |
| FR-EXP-04 | Done | `test_daily_csv`, `test_monthly_xlsx` | Generation time, user, filters, period, rule-set versions. |
| FR-PNT-11 | Done | `test_t19_mock_location_is_an_anomaly_on_the_day` | **T19.** |
| FR-AUT-03/04, NFR-SEC-03 | Done | `test_t21_manager_cannot_correct_outside_scope`, `test_t21_manager_cannot_validate_outside_scope`, `test_exports_respect_scope_and_filters` | **T21** completed on corrections, validation and exports. |
| NFR-REL-03 | Done | Restore drill (sprint 4 report §2) | `backup` container: daily `pg_dump`, 30-day rotation, `restore.sh`. |
| NFR-LEG-04 | Done | `test_retention_anonymises_old_positions` | Weekly anonymisation through `anonymise_positions()` (DE-JOB-04). |
| NFR-USA-04 | Done | `web/src/i18n/keys.test.ts` | Every static translation key used by the Web app exists in `fr.json`. |
| FR-AUT-05 | Not started | — | Descoping candidate #8, kept as decided in sprint 1: device ID logged only. |

### Final status (`v1.0.0`)

- **Must requirements:** all implemented and covered by automated tests. FR-ORG-05, FR-MOB-02/03, FR-PNT-05…07/09 and BR-20…23, shown as *Partial* in the sprint 1 and 2 tables, were completed in sprint 3.
- **Should/Could requirements:** all implemented except:
  - FR-AUT-05 (device binding): not started, descoping candidate #8;
  - FR-PLN-07 (schedule versioning): partial. Changes are dated through assignment periods, and recalculating a past period uses the assignment valid at that date; but editing the day grid of a schedule in place changes it for past days too (the old grid stays in the audit log). Workaround: create a new schedule and assign it from the change date.
- **Acceptance tests T01–T21:** all automated (`backend/tests/test_acceptance_index.py`); T06 at unit level on Android. **T06 and T07 still have to be confirmed by the field test** on a real H-B site (SDP §7, sprint 4 report §5).

