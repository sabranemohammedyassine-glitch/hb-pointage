# Software Requirements Specification (SRS)

## Attendance & Presence System — "Système de Pointage & Présence"

| Item | Value |
|---|---|
| Client | H-B PREMIUM COPRO (Morocco) |
| Product | Android attendance app + Web HR / multi-site platform |
| Document | SRS — conforms to ISO/IEC/IEEE 29148:2018 |
| Version | 1.0 (draft for review) |
| Date | 2026-09-30 |
| Companion documents | [SDD](./SDD.md), [Traceability matrix](./RTM.md), [Development plan](./SDP.md) |

---

## Table of contents

1. [Introduction](#1-introduction)
2. [Stakeholders and users](#2-stakeholders-and-users)
3. [Product perspective](#3-product-perspective)
4. [Functional requirements](#4-functional-requirements)
5. [Use cases](#5-use-cases)
6. [Non-functional requirements](#6-non-functional-requirements)
7. [Data requirements](#7-data-requirements)
8. [Coherence controls and acceptance criteria](#8-coherence-controls-and-acceptance-criteria)
9. [Demonstration dataset](#9-demonstration-dataset)
10. [Appendices](#10-appendices)

---

## 1. Introduction

### 1.1 Purpose

This document specifies the requirements of the attendance and presence system ("pointage") commissioned by **H-B PREMIUM COPRO**. It is the reference for design ([SDD](../sdd/SDD.md)), implementation, testing and acceptance. Its readers are the development team, the internship supervisor (encadrant), H-B's management and HR, and the PFA jury.

### 1.2 Business context

H-B PREMIUM COPRO is a Moroccan **syndic** (co-ownership manager). It administers residential buildings and copropriétés, collects co-ownership fees, coordinates the maintenance of common areas, and provides **security, guarding and surveillance** services. Its workforce is therefore spread over many locations: head office, managed residences, and client sites where guards, cleaners and maintenance technicians work, often in shifts and sometimes at night.

H-B currently has no reliable, centralised way to know who is present on which site, when they arrived and left, or how many normal and overtime hours to pay. This affects payroll, invoicing of guarding services to co-owners, and service-level commitments to residences.

### 1.3 Scope

The product is a **centralised attendance system** made up of:

- an **Android mobile application** that employees use to punch in and out with a timestamp and GPS position, including automatic exit detection;
- a **Web platform** for administration and HR, used to manage companies, sites, employees, schedules and calculation rules, and to review punches, handle anomalies, validate overtime, consult dashboards and export reports;
- a **REST API and database** that store raw punches, calculate daily results with a **configurable engine**, and keep a full audit trail.

The engine is generic. It supports several companies, each with several sites of any type (head office, agency, depot, construction site, production unit, **managed residence**). The Moroccan legal context (44 h/week, overtime premiums, public holidays) is provided as **configuration, never hard-coded**.

**In scope:** everything in Projet.pdf §1–§10, plus two optional improvements selected by the client: **manager validation** and **offline mode with deferred synchronisation**.

**Out of scope for this release:** push notifications, QR code / NFC punching, biometrics, direct payroll-software integration (the generic Excel/CSV exports remain in scope), and iOS.

### 1.4 Product objectives

| ID | Objective | Source |
|---|---|---|
| OBJ-1 | Digitise employee entry/exit punches from Android. | PDF p.2 |
| OBJ-2 | Centralise punches from all sites in a single Web application. | PDF p.2 |
| OBJ-3 | Associate each punch with an employee, site, date, time and GPS position. | PDF p.2 |
| OBJ-4 | Automatically detect an exit when configured conditions are met. | PDF p.2, §5 |
| OBJ-5 | Manage schedules per employee, team or site. | PDF §4 |
| OBJ-6 | Calculate lateness, early departure, presence time, worked time and overtime. | PDF §7, §8 |
| OBJ-7 | Produce daily and monthly reports usable by HR and payroll. | PDF §10 |
| OBJ-8 | Provide a parameterised calculation logic for the Moroccan context, with no hard-coded rules. | PDF p.2, §4, §7 |

### 1.5 Definitions, acronyms and glossary

French domain terms from the source specification are kept as entity names in the design. Their English meaning is given here.

| Term (FR) | English | Definition |
|---|---|---|
| Pointage | Punch / clock event | A raw IN or OUT event sent by the mobile app (or created by the server for an automatic close). It is immutable. |
| Pointage Entrée / Sortie | Punch-in / Punch-out | Start / end of presence on a site. |
| Sortie automatique | Automatic exit | Punch-out created by the system (geofence exit or safety close), flagged `AUTO`. |
| Journée de présence (JourneePresence) | Attendance day | Calculated result for one employee and one working day. It can be recalculated. |
| Planning | Schedule | Reusable definition of expected working hours. |
| PlanningJour | Schedule day | Hours, break and tolerances for one weekday of a schedule. |
| Affectation | Assignment | Link between an employee and a site over a validity period. |
| Équipe | Team / shift crew | Group of employees sharing a rotating shift schedule. |
| Retard | Lateness | Minutes of arrival after the expected start, minus the tolerance. |
| Départ anticipé | Early departure | Minutes of departure before the expected end, minus the tolerance. |
| Présence brute | Gross presence | Actual exit − actual entry. |
| Temps net | Net worked time | Gross presence − applicable break. |
| Dépassement | Surplus | Net time beyond the target duration, or time after the scheduled end, depending on policy. |
| Heures supplémentaires (HS) | Overtime (OT) | Surplus retained after threshold and/or validation. |
| Majoration | Premium rate | Percentage added to overtime by category (day, night, rest day, holiday). |
| Jour férié | Public holiday | Official non-working day. |
| Anomalie | Anomaly | Missing, out-of-zone, incoherent or unclosed punch that needs review. |
| Syndic / Copropriété | Property manager / Condominium | H-B's core business; a managed residence is a "site". |
| Geofence | — | Circle (site GPS centre + radius) inside which punching is authorised. |
| RBAC | — | Role-Based Access Control. |
| MoSCoW | — | Priority scale: **M**ust, **S**hould, **C**ould, **W**on't (this release). |
| CNDP | — | Commission Nationale de contrôle de la protection des Données à caractère Personnel (Moroccan data-protection authority). |

### 1.6 References

| Ref | Document |
|---|---|
| [R1] | Projet.pdf — "Système de POINTAGE & PRÉSENCE", internship specification (12 pages). |
| [R2] | company.txt — H-B PREMIUM COPRO company profile. |
| [R3] | ISO/IEC/IEEE 29148:2018 — Requirements engineering. |
| [R4] | IEEE 1016-2009 — Software Design Descriptions. |
| [R5] | Moroccan Labour Code, Law 65-99 — normal working time 44 h/week (2 288 h/year, ≈191 h/month), overtime and night work provisions. |
| [R6] | Moroccan Law 09-08 — protection of individuals with regard to the processing of personal data. |

### 1.7 Document conventions

- Requirements use **"shall"** for mandatory behaviour, **"should"** for recommended behaviour and **"may"** for optional behaviour.
- IDs are stable and referenced by the [SDD](../sdd/SDD.md) and [RTM](../traceability/RTM.md):
  - `FR-<AREA>-nn` functional requirements, with areas `AUT, ORG, PLN, MOB, PNT, EXT, SYN, CAL, ANO, VAL, DSH, EXP`
  - `BR-nn` business rules (formulas, coherence controls)
  - `NFR-<CAT>-nn` non-functional requirements, with categories `PERF, SEC, REL, USA, MNT, PRT, LEG`
  - `UC-nn` use cases; `T01–T12` acceptance tests from [R1] §9, and `T13+` added tests
- The **Source** column cites [R1] sections (e.g. `§5`) or the client decision `CD` taken during analysis.

---

## 2. Stakeholders and users

### 2.1 Stakeholders

| Stakeholder | Interest |
|---|---|
| H-B management | Reliable presence on managed residences, fewer disputes with co-owners, labour-cost control. |
| HR / payroll | Accurate normal and overtime hours, traceable corrections, monthly exports. |
| Site / team managers | Real-time view of their crew, validation of overtime and anomalies. |
| Field employees (guards, cleaners, technicians) | Fast, simple punching; fair and transparent calculation. |
| Office employees | Same as field employees, with a fixed schedule. |
| Residence co-owners (indirect) | Proof that contracted guarding/cleaning hours were delivered. |
| Internship supervisor / jury | A working end-to-end prototype, with documented analysis, design and tests. |

### 2.2 User classes and personas

| Role | Persona | Main tasks | Channel | Frequency |
|---|---|---|---|---|
| **Super-Admin** | Platform owner (IT) | Create companies, global settings, company admins. | Web | Rare |
| **Company Admin** | H-B operations lead | Manage sites, employees, teams, schedules, rules, users. | Web | Weekly |
| **HR** | Khadija Zahraoui, HR manager | Review attendance days, correct anomalies, give final approval to overtime, export monthly reports. | Web | Daily |
| **Manager** | Omar Chraibi, supervisor at Unité Meknès; residence security chief | Monitor their site/team, first-level validation of overtime and anomalies. | Web (responsive) | Daily |
| **Employee** | Mehdi Alaoui, field agent; night guard at a residence | Punch in/out, see today's schedule and status, see recent history. | Android | Twice per shift |

A user may hold several roles, for example a Manager who is also an Employee who punches.

---

## 3. Product perspective

### 3.1 System context

```mermaid
flowchart LR
    EMP([Employee]) -- punches IN/OUT<br/>views schedule --> AND[Android App]
    AND -- HTTPS / JSON --> API[Attendance API<br/>FastAPI]
    MGR([Manager]) --> WEB[Web Platform<br/>React SPA]
    HR([HR]) --> WEB
    ADM([Company Admin /<br/>Super-Admin]) --> WEB
    WEB -- HTTPS / JSON --> API
    API --> DB[(PostgreSQL)]
    SCH[Scheduler jobs<br/>auto-close, recalculation] --> API
    GPS{{Android Location<br/>Services}} --> AND
    API -- PDF / XLSX / CSV --> HR
```

### 3.2 Product functions (summary)

1. Authentication and role-based access.
2. Management of companies, sites (with a GPS geofence), employees, teams and assignments with history.
3. Schedules: fixed, variable, team shifts, site default and date exceptions.
4. Mobile punching with GPS validation, manual exit, automatic exit detection and offline queueing.
5. A configurable daily calculation engine with Moroccan defaults.
6. Detection, correction and audit of anomalies.
7. Two-level validation (Manager → HR) of overtime and corrections.
8. Real-time dashboard, history and exports.

### 3.3 Operating environment

| Component | Environment |
|---|---|
| Mobile | Android 8.0 (API 26) or later, GPS-capable device; developed and tested up to the latest stable Android. |
| Web | Latest two versions of Chrome, Firefox and Edge; responsive down to 360 px wide for managers on phones. |
| Server | Linux, Docker Compose; Python 3.12 / FastAPI; PostgreSQL 15 or later. |
| Time zone | Business times are interpreted in the **site time zone** (default `Africa/Casablanca`, which follows Morocco's Ramadan offset changes). Timestamps are stored in UTC. |

### 3.4 Design and implementation constraints

| ID | Constraint |
|---|---|
| CON-1 | Web stack: **FastAPI** (API), **React + TypeScript** (SPA), **PostgreSQL** (DB). The architecture must be clear, with an API, a database and an admin UI ([R1] §1). |
| CON-2 | Mobile: native Android (**Kotlin**). |
| CON-3 | Calculation rules come from schedules and rule parameters, **never from hard-coded hours** ([R1] §4, §7). |
| CON-4 | Android restricts background location. Auto-exit **shall not rely solely on permanent GPS**, and the server shall provide a fallback ([R1] §5). |
| CON-5 | The phone clock is not trusted. The server time is authoritative ([R1] §9). |
| CON-6 | Raw punches shall never be overwritten by calculated results ([R1] §6). |

### 3.5 Assumptions and dependencies

- Each employee who punches has a personal Android smartphone or a company device, with mobile data most of the time.
- Site GPS coordinates and radius are provided by H-B.
- Premium percentages and legal thresholds are **validated by H-B's HR/legal team**. The values given in this SRS are seed defaults ([R1] §7).
- Public holidays with variable dates (religious holidays) are entered or confirmed yearly by an admin.

---

## 4. Functional requirements

Priority uses MoSCoW: **M** = Must, **S** = Should, **C** = Could.

### 4.1 Authentication and roles — `FR-AUT`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-AUT-01 | The system shall authenticate Web users with login and password and issue short-lived access tokens plus refresh tokens. | M | §1 |
| FR-AUT-02 | The system shall authenticate employees on Android with their **mobile login identifier** (e.g. matricule) and password/PIN. | M | §1, §2 |
| FR-AUT-03 | The system shall enforce role-based access for the roles Super-Admin, Company Admin, HR, Manager and Employee, as defined in the [RBAC matrix](#101-rbac-matrix). | M | CD |
| FR-AUT-04 | Data shall be scoped by company. Managers shall only see the sites and teams they are responsible for. | M | §2, CD |
| FR-AUT-05 | The system should bind an employee account to a registered device. A new device requires admin/HR approval or re-activation. | S | §5 ("appareil") |
| FR-AUT-06 | Inactive employees shall not be able to log in or punch. | M | §2 |
| FR-AUT-07 | An admin shall be able to reset an employee's mobile credentials. | M | CD |

### 4.2 Organisation: companies, sites, employees, assignments — `FR-ORG`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-ORG-01 | The Super-Admin shall create, edit and deactivate **companies** (name, legal identifiers, default time zone, default rule set). | M | §1, §2 |
| FR-ORG-02 | A Company Admin shall create, edit and deactivate **sites** with: name, city, address, type (head office, agency, depot/field, construction site, operational unit, **residence**), GPS centre (lat/lng), **authorised radius in metres**, time zone, default schedule, and optional out-of-zone policy. | M | §2 |
| FR-ORG-03 | A Company Admin shall create, edit and deactivate **employees** with: internal matricule (unique per company), last name, first name, job title, department/service, principal site, schedule or schedule group/team, active/inactive status, mobile login identifier, hire date, and HR fields needed by the project. | M | §2 |
| FR-ORG-04 | The system shall manage **assignments** (employee ↔ site) with a validity period (`from`, `to`) and a type (`PRINCIPAL`, `TEMPORARY`). An employee can hold one principal assignment plus temporary assignments to other sites. | M | §2 |
| FR-ORG-05 | The system shall keep the **full history** of assignments. Changing an assignment shall never alter the interpretation of past punches. | M | §2, T12 |
| FR-ORG-06 | A Company Admin shall manage **teams** (name, site, members with validity periods) for shift work. | M | §4 |
| FR-ORG-07 | A Company Admin shall assign Manager users to sites and/or teams. | M | CD |
| FR-ORG-08 | The system shall prevent the deletion of entities referenced by punches. Deactivation is used instead. | M | §6 |

### 4.3 Schedules — `FR-PLN`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-PLN-01 | The system shall support the schedule types **FIXED** (same hours on working days), **VARIABLE** (allowed arrival window plus target duration), **SHIFT** (team rotation, e.g. 06–14 / 14–22 / 22–06), **SITE DEFAULT** (the site's own hours) and **EXCEPTION** (one-off schedule for a given date, e.g. training or travel). | M | §4 |
| FR-PLN-02 | For each schedule and weekday, an admin shall configure: working day yes/no, expected start and end (or an arrival window for VARIABLE), target duration, break duration or break rule, lateness tolerance, early-departure tolerance, overtime threshold, and **maximum auto-close time** for an unclosed day. | M | §4 |
| FR-PLN-03 | The system shall support shifts that **cross midnight** (e.g. 22:00–06:00, 14:00–22:00). The attendance day is attached to the date of the shift start (see BR-12). | M | §4, T10 |
| FR-PLN-04 | A schedule shall be assignable to an **employee**, a **team** or a **site**, with a validity period. | M | §4, §6 |
| FR-PLN-05 | For a given employee and date, the system shall resolve the applicable schedule with this precedence: **date exception > employee assignment > team assignment > site default**. If nothing applies, the employee is "without schedule" for that day. | M | §4, T12 |
| FR-PLN-06 | The system shall record **absences** (leave, sickness, mission, etc.) and **public holidays** per company, and use them in the calculation. | M | §6, T11 |
| FR-PLN-07 | Schedules shall be versioned, or changes shall be dated, so that a recalculation of a past period uses the schedule valid at that date. | S | §6, §9 |
| FR-PLN-08 | The admin UI should provide a calendar preview of the resolved schedule for an employee, team or site over a period. | S | §1 |

### 4.4 Android application — `FR-MOB`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-MOB-01 | The app shall let the employee log in and stay logged in securely (token refresh), with an explicit logout. | M | §1 |
| FR-MOB-02 | The home screen shall display the **site and schedule expected today** (site name, expected start/end, break), resolved by the server. | M | §1 |
| FR-MOB-03 | The home screen shall display the **current status**: `NOT_PUNCHED`, `PRESENT`, `EXITED` or `ANOMALY`. | M | §1 |
| FR-MOB-04 | The app shall provide a **Punch In** action and a **Punch Out** action, enabled according to the current status. | M | §1, §5 |
| FR-MOB-05 | The app shall display the **recent punches** (at least the last 7 days) with type, time, site, source (manual/auto) and validation status. | M | §1 |
| FR-MOB-06 | The app shall display the employee's **schedule** for the current and next week (read-only). | M | §1 |
| FR-MOB-07 | The app shall request location permission (including background location when auto-exit is enabled), with a clear explanation screen. | M | §5, NFR-LEG |
| FR-MOB-08 | The app shall show clear feedback for each attempt: accepted, refused (reason), or queued offline. | M | §5 |
| FR-MOB-09 | The UI shall be ready for localisation, with French as the default and Arabic as a possible later addition. | S | CD |

### 4.5 Punching — `FR-PNT`

**Punch-in scenario** ([R1] §5):

1. The employee logs in to the Android app.
2. The app retrieves the applicable site and schedule.
3. The app acquires a GPS position and its accuracy.
4. The app checks that the employee is inside the authorised radius of the site.
5. If this check passes, a **Punch In** is sent to the server.
6. The server records the **server time, device time, position and source**.
7. The employee's status becomes **Present**.

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-PNT-01 | The app shall capture latitude, longitude, accuracy (m), device timestamp, a monotonic clock reading, device ID and a client-generated unique punch ID for each punch. | M | §5 |
| FR-PNT-02 | The app shall perform a **local geofence pre-check** (distance to the site centre ≤ radius and accuracy ≤ configured max) before sending. | M | §5 |
| FR-PNT-03 | The server shall **re-validate** the geofence and accuracy and shall not rely only on the client check. | M | §5, NFR-SEC |
| FR-PNT-04 | The server shall store, for each punch: employee, type (IN/OUT), server timestamp, device timestamp, lat, lng, accuracy, resolved site, source (`MANUAL`, `AUTO_GEOFENCE`, `AUTO_SAFETY_CLOSE`, `HR_CORRECTION`), device, validation status, comment/anomaly code, and an offline flag. | M | §5 |
| FR-PNT-05 | The site used for validation shall be the site of the employee's **assignment valid at the punch date** (principal or authorised temporary). If several are valid, the nearest site within its radius is chosen. | M | §2, T12 |
| FR-PNT-06 | **Out-of-zone punch:** the behaviour shall follow the configured policy — `BLOCK` (refuse, record a rejected attempt) or `ACCEPT_WITH_ANOMALY` (accept and flag `OUT_OF_ZONE`). | M | §5, T07 |
| FR-PNT-07 | **GPS unavailable / poor accuracy:** the behaviour shall follow the configured policy — `REFUSE` (controlled refusal with message) or `ACCEPT_WITH_ANOMALY` (flag `GPS_UNAVAILABLE`/`GPS_INACCURATE`). | M | T08 |
| FR-PNT-08 | **Manual Punch Out** shall be possible from the app. The same GPS capture applies. An out-of-zone exit is accepted but flagged, because the employee may already have left. | M | §5 |
| FR-PNT-09 | The system shall prevent **duplicate or incoherent punches** (see BR-20…BR-23). Retries with the same client punch ID are idempotent. | M | T09 |
| FR-PNT-10 | Rejected punch attempts shall be logged (who, when, where, reason) for audit, without creating an attendance event. | S | §5 |
| FR-PNT-11 | The app should detect mock/fake GPS locations and send a flag. The server then marks the punch as an anomaly. | S | NFR-SEC |

### 4.6 Automatic exit — `FR-EXT`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-EXT-01 | While the employee is `PRESENT`, the app shall monitor **departure from the site geofence** using Android geofencing plus periodic background checks, within OS limits. | M | §5 |
| FR-EXT-02 | A **configurable grace delay** (default 10 min) shall apply before an exit is concluded, so that a brief excursion out of the zone does not trigger a false exit. | M | §5, T06 |
| FR-EXT-03 | When possible, the exit shall be **confirmed by N consecutive positions** outside the zone (default N = 3, each with accuracy ≤ max accuracy). | M | §5 |
| FR-EXT-04 | On confirmation, the app shall send an OUT punch with source `AUTO_GEOFENCE`. Its time is the **first confirmed out-of-zone position**, not the time the exit was confirmed. | M | §5 |
| FR-EXT-05 | The server shall run a **safety close** job. Any day still open after the schedule's **maximum auto-close time** (or a default max duration) shall receive an OUT punch with source `AUTO_SAFETY_CLOSE`, and the day shall be flagged `UNCLOSED` for review. | M | §5, T05 |
| FR-EXT-06 | The exit time used by a safety close shall follow a configurable policy: `PLANNED_END` (default), `LAST_KNOWN_INSIDE` (time of the last punch located inside the zone) or `NONE` (no automatic OUT; the day is only flagged for review). | S | §5 |
| FR-EXT-07 | Automatic exits shall carry an indicator distinct from manual punches, visible in the Web and mobile apps. | M | §5 |
| FR-EXT-08 | When an automatic exit is **uncertain** (few or inaccurate positions, safety close, or device offline), the day shall be flagged as an anomaly `AUTO_EXIT_UNCERTAIN`. | M | §5 |
| FR-EXT-09 | Auto-exit shall be enabled or disabled per company, site or rule set. | S | §5 |

### 4.7 Offline mode and deferred synchronisation — `FR-SYN`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-SYN-01 | When the network is unavailable, the app shall **store punches locally** (encrypted) with all fields of FR-PNT-01 and show them as "pending sync". | M | §10 (optional selected), CD |
| FR-SYN-02 | The app shall automatically synchronise queued punches when connectivity returns, in chronological order, with retry and back-off. | M | CD |
| FR-SYN-03 | Synchronisation shall be **idempotent**, based on the client punch ID. | M | T09 |
| FR-SYN-04 | For offline punches, the server shall estimate the real event time from the monotonic clock delta (see BR-24). It shall keep both the device time and the estimated time, and flag the punch `OFFLINE`. | M | §9 |
| FR-SYN-05 | Offline punches shall be subject to the same geofence and coherence checks when received. They shall be flagged as anomalies if they are inconsistent or older than a configurable maximum age (default 72 h). | M | §9 |
| FR-SYN-06 | The app shall cache the resolved schedule and site geofences for the next 7 days, so that it can pre-check punches offline. | S | CD |

### 4.8 Calculation engine — `FR-CAL`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-CAL-01 | The system shall compute an **attendance day** (JourneePresence) per employee and working day from the **raw punches**, the **applicable schedule**, absences/holidays and the **rule set** (RegleCalcul). | M | §6, §7 |
| FR-CAL-02 | The computed values shall include: expected entry/exit, actual entry/exit, lateness, early departure, gross presence, break applied, net time, target (planned net) duration, normal hours, surplus (net), time after scheduled end, overtime retained, overtime by category, status and anomalies. | M | §8 |
| FR-CAL-03 | All thresholds and percentages shall come from the rule set and schedule, following BR-01…BR-15. | M | §4, §7 |
| FR-CAL-04 | The overtime policy shall be selectable in the rule set: `NET_SURPLUS` (**default**: lateness is compensated by extra time) or `AFTER_SCHEDULED_END` (all time worked after the scheduled end). **Both values shall always be computed and stored** so that the result is never ambiguous. | M | §8 |
| FR-CAL-05 | Overtime shall be split into configurable **categories**: day, night, weekly rest/Sunday, public holiday. Each category has an admin-configurable premium percentage and time band. | M | §7, T11 |
| FR-CAL-06 | The overtime validation rule shall be configurable: `AUTOMATIC` (retained immediately) or `REQUIRES_VALIDATION` (retained only after the validation workflow, see FR-VAL). | M | §4 |
| FR-CAL-07 | The engine shall recalculate a day **automatically** whenever an input changes: new punch, correction, schedule or rule change for the period, absence, or holiday. An admin/HR user shall also be able to trigger a recalculation for a period. A new rule-set version may apply from a chosen date; the days from that date are then recalculated. *(Date added in sprint 4.)* | M | §6 |
| FR-CAL-08 | Calculations shall be **deterministic and reproducible** from raw punches, corrections, the schedule and the rule-set version. Each JourneePresence stores the rule-set version and schedule used. | M | §9 |
| FR-CAL-09 | The engine shall aggregate **weekly and monthly totals** (normal hours, overtime per category, lateness, absences), compared with the configurable legal base (default 44 h/week, 191 h/month). | M | §7, §10 |
| FR-CAL-10 | A day **without a schedule** that has punches shall be calculated as fully "unscheduled time". Its category comes from the rules (default: all counted as surplus pending validation) and it is flagged `NO_SCHEDULE`. | M | §3, T12 |
| FR-CAL-11 | A locked (closed) payroll period shall not be recalculated without explicit HR reopening, which is audited. | S | CD |

### 4.9 Anomalies and corrections — `FR-ANO`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-ANO-01 | The system shall detect and store anomalies with these codes: `MISSING_IN`, `MISSING_OUT`, `UNCLOSED`, `OUT_OF_ZONE`, `GPS_UNAVAILABLE`, `GPS_INACCURATE`, `MOCK_LOCATION`, `DUPLICATE`, `INCOHERENT_SEQUENCE`, `AUTO_EXIT_UNCERTAIN`, `NO_SCHEDULE`, `CLOCK_DRIFT`, `OFFLINE_LATE_SYNC`, `ABSENT` (scheduled but no punch). | M | §7, §9 |
| FR-ANO-02 | HR (and Managers, for their scope) shall see a **queue of days with anomalies to process**, filterable by company, site, team, employee, code and period. | M | §10 |
| FR-ANO-03 | HR shall be able to **correct** a day: add a missing punch, adjust a punch time, change the site, mark as absence, or dismiss an anomaly. A reason is **mandatory**. | M | §1, §6 |
| FR-ANO-04 | A correction shall **never modify the raw punch**. It shall create a correction record and an audit entry holding the **original value, new value, user, timestamp and reason**. The calculation then uses the corrected view. | M | §6 |
| FR-ANO-05 | The full correction history of a day shall be viewable, and a correction can be reverted (the revert is itself audited). | S | §6 |
| FR-ANO-06 | Resolving all blocking anomalies shall move the day to status `VALID` (or `PENDING_VALIDATION` if overtime needs validation). | M | §1 |

### 4.10 Manager validation — `FR-VAL`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-VAL-01 | When the rule requires validation, overtime of a day shall enter a **validation workflow**: `PENDING` → `MANAGER_APPROVED` / `MANAGER_REJECTED` → `APPROVED` / `REJECTED` (final, by HR). *(Amended in sprint 4: the final states were named `HR_APPROVED` / `HR_REJECTED`.)* | M | §4, §10 (selected) |
| FR-VAL-02 | A Manager shall approve or reject (fully, or by adjusting the retained minutes) the overtime of employees in their scope, with an optional comment. A comment is mandatory on rejection or adjustment. | M | CD |
| FR-VAL-03 | HR shall give final approval. HR can override a manager decision, with a mandatory reason. | M | CD |
| FR-VAL-04 | The rule set may configure a single level (HR only) or two levels (Manager + HR). | S | CD |
| FR-VAL-05 | Only `HR_APPROVED` overtime (or `AUTOMATIC` overtime) is counted as **retained overtime** in exports. | M | §7 |
| FR-VAL-06 | Corrections made by a Manager may require HR confirmation, depending on configuration. | C | CD |
| FR-VAL-07 | All validation actions shall be recorded in the audit log. | M | §6 |

### 4.11 Dashboard and consultation — `FR-DSH`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-DSH-01 | The dashboard shall show today's counts of **present / absent / late / exited / in anomaly**, refreshed at least every minute. | M | §10 |
| FR-DSH-02 | All dashboard and list views shall be **filterable by company, site, department/service, team, employee and period**. | M | §10 |
| FR-DSH-03 | The dashboard shall show the **list of anomaly days to process** (link to FR-ANO-02). | M | §10 |
| FR-DSH-04 | The dashboard shall show **totals of normal hours and overtime** (per category) for the selected period. | M | §10 |
| FR-DSH-05 | An **employee history** view shall show the daily detail with the columns of §4.13 and access to the raw punches, map positions and correction history. | M | §8, §10 |
| FR-DSH-06 | A **raw punches** view shall list the punches received from mobile devices with their full metadata, and optionally show them on a map around the site geofence. | M | §1 |

### 4.12 Exports — `FR-EXP`

| ID | Requirement | Pri | Source |
|---|---|---|---|
| FR-EXP-01 | HR shall export the **daily report** (one row per employee-day) and the **monthly report** (one row per employee with totals) in **PDF, Excel (XLSX) and CSV**. | M | §1, §10 |
| FR-EXP-02 | Exports shall respect the active filters and the user's data scope. | M | §10 |
| FR-EXP-03 | Monthly exports shall include normal hours, retained overtime per category with premium %, lateness, early departures, absences, and unresolved anomalies count. | M | §7, §10 |
| FR-EXP-04 | Each export shall include a generation timestamp, the user, the filters, and the rule-set version used. | S | §9 |

### 4.13 Daily result columns (Web)

For each attendance day, the Web platform shall display ([R1] §8):

> expected entry · actual entry · expected exit · actual exit · lateness · early departure · gross time · break · net time · normal hours · surplus · retained overtime · status · anomaly

### 4.14 Business rules — `BR`

#### 4.14.1 Calculation formulas ([R1] §7)

All durations are in minutes. `tol_late`, `tol_early`, `break`, `ot_threshold` and the category bands come from the resolved schedule day and rule set.

| ID | Indicator | Rule |
|---|---|---|
| BR-01 | Lateness | `late = max(0, actual_in − expected_in)`. If `late ≤ tol_late` then `late_retained = 0`, else `late_retained = late` (default: full lateness counts once the tolerance is exceeded; configurable `late_mode = FULL \| MINUS_TOLERANCE`). |
| BR-02 | Early departure | `early = max(0, expected_out − actual_out)`, with the same tolerance logic (`tol_early`). |
| BR-03 | Gross presence | `gross = actual_out − actual_in`. |
| BR-04 | Break applied | `FIXED` break = the configured break minutes. A `RULE` break applies a break of *x* min only if `gross ≥ y` min (configurable). The break is never larger than `gross`. |
| BR-05 | Net time | `net = gross − break_applied`. |
| BR-06 | Target (planned net) | `target = (expected_out − expected_in) − planned_break`. For VARIABLE schedules, `target` is the configured target duration. |
| BR-07 | Normal hours | `normal = min(net, target)`, capped by the rules (daily and weekly legal ceilings). |
| BR-08 | Surplus (net) | `surplus_net = max(0, net − target)`. |
| BR-09 | Time after scheduled end | `after_end = max(0, actual_out − expected_out)`. |
| BR-10 | Overtime candidate | `ot_candidate = surplus_net` if `overtime_mode = NET_SURPLUS` (default), else `after_end`. If `ot_candidate < ot_threshold` then `ot_candidate = 0` (configurable: below-threshold time is dropped or kept as "untracked surplus"). |
| BR-11 | Retained overtime | `ot_retained = ot_candidate` if validation is `AUTOMATIC`, else the approved minutes after the FR-VAL workflow. |
| BR-12 | Day attachment | An attendance day belongs to the **date of the scheduled shift start**. Without a schedule, it belongs to the local date of the IN punch. A night shift 22:00–06:00 that starts on 12 May belongs to 12 May. |
| BR-13 | Categories | Each overtime minute is classified by time band and day type: **day** or **night** (default night band 21:00–06:00), **weekly rest day** (per schedule, default Sunday), **public holiday**. Premium % per category is a parameter. |
| BR-14 | Holiday / rest work | On a public holiday or rest day with no schedule, all net time is overtime of the holiday/rest category (or "worked holiday" if the rules say so), subject to validation. |
| BR-15 | Legal bases | `weekly_base = 44 h`, `monthly_base = 191 h` (defaults, configurable per company or contract). |

**Default premium seed values** (to be validated by H-B, per [R5]; configurable):

| Category | Default premium |
|---|---|
| Day OT on a normal working day (06:00–21:00) | +25 % |
| Night OT on a normal working day (21:00–06:00) | +50 % |
| Day OT on the weekly rest day / public holiday | +50 % |
| Night OT on the weekly rest day / public holiday | +100 % |

#### 4.14.2 Reference case ([R1] §8)

| Element | Value |
|---|---|
| Employee | Idrissi Youssef |
| Schedule | 08:30 – 16:30, break 30 min |
| Actual entry / exit | 08:42 / 17:48 |

| Indicator | Result | Rule |
|---|---|---|
| Lateness (before tolerance) | **12 min** | BR-01 |
| Gross presence | **9 h 06** (17:48 − 08:42) | BR-03 |
| Net time | **8 h 36** (9 h 06 − 30 min) | BR-05 |
| Target (planned net) | **7 h 30** (8 h − 30 min) | BR-06 |
| Normal hours | 7 h 30 | BR-07 |
| Surplus net (`NET_SURPLUS`, default) | **1 h 06** | BR-08 |
| Time after scheduled end (`AFTER_SCHEDULED_END`) | **1 h 18** (17:48 − 16:30) | BR-09 |
| Overtime candidate (default policy, threshold 0) | 1 h 06, day category | BR-10, BR-13 |

With a lateness tolerance of 10 min, lateness is retained as 12 min (`FULL`) or 2 min (`MINUS_TOLERANCE`). With a tolerance of 15 min, retained lateness is 0. This case is the **golden test** T13.

#### 4.14.3 Coherence rules ([R1] §9)

| ID | Rule |
|---|---|
| BR-20 | An OUT shall never precede its matching IN. |
| BR-21 | A new IN while a day is already open is rejected (`DUPLICATE`) if it falls within the debounce window (default 2 min). Otherwise the open day must be closed first, or the IN is accepted and flagged `INCOHERENT_SEQUENCE` (configurable). |
| BR-22 | An OUT without an open day is recorded and flagged `MISSING_IN`. |
| BR-23 | Several IN/OUT pairs on the same day (e.g. a lunch exit) are allowed if the schedule permits it. Gross presence is then the sum of the pairs. |
| BR-24 | **Server time is authoritative.** Online punches use the server reception time. For offline punches, `event_time = server_receipt_time − (mono_at_sync − mono_at_punch)` when no reboot occurred in between. Otherwise the device time is used, corrected by the measured drift, and flagged `CLOCK_DRIFT` if the drift exceeds the threshold (default 5 min). |
| BR-25 | Calculations shall be reproducible: recalculating a day with unchanged inputs yields identical results. |

---

## 5. Use cases

### 5.1 Use-case overview

```mermaid
flowchart LR
    EMP([Employee])
    MGR([Manager])
    HR([HR])
    ADM([Company Admin])
    SA([Super-Admin])
    SYS([Scheduler / System])

    subgraph MOBILE["Android App"]
      UC01((UC-01 Punch in))
      UC02((UC-02 Punch out manually))
      UC03((UC-03 Auto-exit detection))
      UC04((UC-04 View status, schedule & history))
      UC05((UC-05 Sync offline punches))
    end

    subgraph WEBP["Web Platform"]
      UC06((UC-06 Manage org:<br/>companies, sites, employees, teams))
      UC07((UC-07 Manage schedules & rules))
      UC08((UC-08 Monitor dashboard))
      UC09((UC-09 Process anomaly / correct day))
      UC10((UC-10 Validate overtime))
      UC11((UC-11 Export reports))
      UC12((UC-12 Safety close & recalculation))
    end

    EMP --> UC01 & UC02 & UC04
    EMP -.-> UC03 & UC05
    MGR --> UC08 & UC09 & UC10
    HR --> UC08 & UC09 & UC10 & UC11
    ADM --> UC06 & UC07
    SA --> UC06
    SYS --> UC12
```

### 5.2 Detailed use cases

#### UC-01 — Punch in

| Field | Content |
|---|---|
| Actor | Employee |
| Preconditions | Employee active and logged in; location permission granted; status `NOT_PUNCHED` or `EXITED`. |
| Trigger | The employee taps **Punch In**. |
| Main flow | 1. The app shows today's site and schedule (cached or fetched). 2. The app acquires a GPS fix (timeout 20 s) and reads its accuracy. 3. The app computes the distance to the site(s) of the valid assignment(s). 4. Inside the radius with accuracy ≤ max: the app sends the punch (client UUID, device time, monotonic time, lat/lng/accuracy, device ID, mock flag). 5. The server authenticates, resolves the assignment and site for the date, re-checks the geofence and coherence (BR-20…23), and stores the punch with server time. 6. The server opens or updates the attendance day and returns the new status. 7. The app shows **Present** with the server time. |
| Alternatives | **A1 Out of zone:** the policy is `BLOCK` → refusal message, rejected attempt logged (T07); or `ACCEPT_WITH_ANOMALY` → accepted and flagged. **A2 GPS unavailable / inaccurate:** handled per policy (T08). **A3 No network:** the punch is queued (UC-05) and the status is shown as "Present (pending sync)". **A4 Already open day:** duplicate handling per BR-21 (T09). **A5 No schedule today:** accepted if the employee has a valid assignment; the day is flagged `NO_SCHEDULE`. **A6 Temporary site:** the site comes from the temporary assignment valid today (T12). |
| Postconditions | A raw IN punch is stored and the day status is `PRESENT`. |
| Requirements | FR-MOB-04, FR-PNT-01…07, FR-PNT-09, BR-21, BR-24 |

#### UC-02 — Punch out manually

| Field | Content |
|---|---|
| Actor | Employee |
| Preconditions | Status `PRESENT`. |
| Main flow | Same as UC-01 with type OUT. The server closes the day and triggers the calculation, and the app shows **Exited** with the computed gross time. |
| Alternatives | **A1 Out of zone:** accepted and flagged `OUT_OF_ZONE` (the employee may already have left). **A2 Offline:** queued. **A3 No open day:** flagged `MISSING_IN` (BR-22). |
| Requirements | FR-PNT-08, FR-CAL-01, FR-CAL-07 |

#### UC-03 — Automatic exit detection

| Field | Content |
|---|---|
| Actor | System (Android background service); Employee is passive |
| Preconditions | Status `PRESENT`; auto-exit enabled; background location permission granted. |
| Main flow | 1. The OS geofence reports an EXIT transition for the site. 2. The app starts the grace timer (default 10 min) and collects positions. 3. If N consecutive accurate positions are outside the zone and the grace delay has elapsed, the app sends an OUT with source `AUTO_GEOFENCE` and time = first out-of-zone position. 4. The server records it, closes the day and recalculates. |
| Alternatives | **A1 The employee re-enters before the grace delay ends:** the timer is cancelled and no exit is recorded (T06). **A2 Inaccurate or insufficient positions:** the exit is sent flagged `AUTO_EXIT_UNCERTAIN`. **A3 The OS kills the app or background location is denied:** the server fallback UC-12 applies (T05). |
| Requirements | FR-EXT-01…09 |

#### UC-04 — View status, schedule and history

The employee opens the app and sees the site and schedule of the day, the current status, the recent punches (with the manual/auto indicator and sync status) and the week's schedule. — FR-MOB-02, 03, 05, 06.

#### UC-05 — Synchronise offline punches

| Field | Content |
|---|---|
| Actor | System (Android) |
| Trigger | Connectivity restored, or the app is opened, while punches are pending. |
| Main flow | 1. The app sends the pending punches in chronological order in one batch. 2. The server processes each punch idempotently (client UUID), computes the event time per BR-24, validates it and stores it. 3. The server returns a per-item result (`ACCEPTED`, `ACCEPTED_WITH_ANOMALY`, `DUPLICATE`, `REJECTED` + reason). 4. The app updates the local state. |
| Alternatives | **A1 Too old** (> max age): accepted and flagged `OFFLINE_LATE_SYNC`. **A2 Device rebooted in between:** device time + drift is used and flagged if it exceeds the threshold. |
| Requirements | FR-SYN-01…06, BR-24 |

#### UC-06 — Manage organisation

The Admin creates or edits companies (Super-Admin), sites with their geofence on a map, employees, teams, assignments (with validity periods) and user accounts/roles. Deletion is blocked for referenced entities. — FR-ORG-01…08, FR-AUT-03…07.

#### UC-07 — Manage schedules and calculation rules

The Admin creates a schedule (type, per-weekday hours, breaks, tolerances, OT threshold, max close time) and assigns it to employees, teams or sites with validity periods. The Admin edits the rule set (overtime mode, categories and premiums, legal bases, policies for out-of-zone, GPS, auto-exit and validation levels). Saving a change that affects past days triggers the recalculation of the impacted open (non-locked) period after confirmation. — FR-PLN-*, FR-CAL-03…06.

#### UC-08 — Monitor dashboard

The Manager or HR user opens the dashboard, applies filters and sees today's counts, the anomaly queue and the period totals, and can drill down into an employee's history. — FR-DSH-*.

#### UC-09 — Process an anomaly / correct a day

| Field | Content |
|---|---|
| Actor | HR (Manager within scope, if allowed) |
| Main flow | 1. The user opens the anomaly queue and selects a day. 2. The system shows the raw punches, map, schedule and computed values. 3. The user applies a correction (add/adjust punch, change site, mark absence, dismiss anomaly) and enters a **mandatory reason**. 4. The system stores the correction and an audit entry (original value, new value, user, date, reason), then recalculates the day. 5. The day status is updated. |
| Requirements | FR-ANO-01…06, FR-CAL-07 |

#### UC-10 — Validate overtime

| Field | Content |
|---|---|
| Actors | Manager (level 1), HR (final) |
| Main flow | 1. The Manager opens the "Overtime to validate" list for their scope. 2. The Manager approves, rejects or adjusts the minutes, with a comment where required. 3. HR reviews the manager-approved items and gives final approval or rejection. 4. The retained overtime is updated and audited. |
| Requirements | FR-VAL-01…07, BR-11 |

#### UC-11 — Export reports

HR selects a period and filters, then a format (PDF/XLSX/CSV) and a report (daily/monthly). The system generates the file, which includes its metadata. — FR-EXP-*.

#### UC-12 — Safety close and scheduled recalculation

| Field | Content |
|---|---|
| Actor | Scheduler |
| Main flow | Every 15 min, the scheduler finds open days whose maximum close time has passed. It creates an `AUTO_SAFETY_CLOSE` OUT (time per FR-EXT-06), flags `UNCLOSED` / `AUTO_EXIT_UNCERTAIN` and recalculates. Nightly, it marks scheduled-but-absent employees as `ABSENT` and recalculates the previous day. |
| Requirements | FR-EXT-05, FR-EXT-06, FR-ANO-01, FR-CAL-07 |

---

## 6. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-PERF-01 | Performance | The punch endpoint shall respond in **< 500 ms at p95** under 100 concurrent punches (a shift-change peak). |
| NFR-PERF-02 | Performance | From tapping the button to seeing the result, a punch shall take **< 5 s** when a GPS fix is available (excluding the GPS acquisition timeout). |
| NFR-PERF-03 | Performance | Dashboard queries shall return in < 2 s for 500 employees and 1 month of data. The monthly export shall take < 30 s. |
| NFR-SEC-01 | Security | All traffic shall use HTTPS (TLS 1.2+). |
| NFR-SEC-02 | Security | Passwords shall be hashed with a modern algorithm (Argon2id or bcrypt). Tokens shall be short-lived (access ≤ 15 min) with refresh rotation. |
| NFR-SEC-03 | Security | Authorisation shall be enforced **server-side** on every endpoint (role + company scope + manager scope). |
| NFR-SEC-04 | Security | The audit log shall be append-only. No UI or API shall allow editing or deleting audit entries. |
| NFR-SEC-05 | Security | The server shall not trust client time, client geofence results or client identifiers without verification. Mock location shall be detected and flagged. |
| NFR-SEC-06 | Security | Local data on the device (tokens, offline queue) shall be encrypted (Android Keystore / EncryptedSharedPreferences / SQLCipher or equivalent). |
| NFR-SEC-07 | Security | Login attempts shall be rate-limited. |
| NFR-REL-01 | Reliability | No accepted punch shall be lost. Offline punches shall persist across app restarts and device reboots. |
| NFR-REL-02 | Reliability | Calculations shall be reproducible (BR-25) and recalculation shall be idempotent. |
| NFR-REL-03 | Reliability | Daily automated database backups shall be taken, with 30-day retention. The restore procedure shall be documented. |
| NFR-REL-04 | Reliability | Scheduler jobs shall be safe to re-run and shall not create duplicate automatic punches. |
| NFR-USA-01 | Usability | Punching shall take at most **2 taps** from the home screen. Buttons shall be large, statuses colour-coded and readable outdoors. |
| NFR-USA-02 | Usability | Every refusal shall display a clear, actionable reason in French. |
| NFR-USA-03 | Usability | The Web UI shall be usable by HR without training beyond the user guide. It shall be responsive for managers on phones. |
| NFR-USA-04 | Usability | UI texts shall be externalised for localisation (FR default, AR/EN possible). |
| NFR-MNT-01 | Maintainability | The code shall be layered (API / service / repository) and the calculation engine shall be a pure, unit-testable module with ≥ 90 % line coverage. |
| NFR-MNT-02 | Maintainability | The API shall be documented through OpenAPI (auto-generated). The DB schema shall be managed through migrations. |
| NFR-MNT-03 | Maintainability | Source code shall be versioned in Git, with README launch instructions and install/seed scripts. |
| NFR-PRT-01 | Portability | The server components shall run with a single `docker compose up`. |
| NFR-PRT-02 | Portability | The Android app shall support API 26+ and adapt to screen sizes from 5" to tablet. |
| NFR-LEG-01 | Legal / privacy | Processing shall comply with Law 09-08. The deployment requires a **CNDP declaration/authorisation** for geolocation of employees (the client's responsibility, documented). |
| NFR-LEG-02 | Legal / privacy | Location shall be collected **only** at punch time and during the auto-exit monitoring window while the employee is `PRESENT`. There shall be no tracking outside working time. |
| NFR-LEG-03 | Legal / privacy | Employees shall be informed and shall give consent on first launch, with a readable privacy notice. |
| NFR-LEG-04 | Legal / privacy | Retention: raw positions are kept for a configurable period (default 12 months) and then anonymised. Attendance results are kept as required by labour law. |
| NFR-LEG-05 | Legal / privacy | Rates, thresholds and bases shall be parameters validated by the employer and never fixed in code ([R1] §7). |

---

## 7. Data requirements

### 7.1 Logical entities ([R1] §6, extended)

| Entity | Purpose | Key attributes |
|---|---|---|
| **Societe** (Company) | Owner of sites and employees. | name, legal ids (ICE, RC), time zone, default rule set, active |
| **Site** | Location with a geofence. | company, name, city, address, type, lat, lng, radius_m, time zone, default schedule, out-of-zone policy, active |
| **Employe** (Employee) | Professional identity and mobile access. | company, matricule, last/first name, job title, department, hire date, status, mobile login, principal site |
| **Equipe** (Team) | Shift crew. | company, site, name, members (with validity) |
| **Affectation** (Assignment) | Employee ↔ site over time. | employee, site, type (principal/temporary), valid_from, valid_to |
| **Planning** (Schedule) | Reusable schedule definition. | company, name, type, rule set (optional override), version |
| **PlanningJour** (Schedule day) | Per-weekday parameters. | schedule, weekday, working, start, end, arrival window, target, break rule, tolerances, OT threshold, max close time |
| **PlanningAffectation** | Schedule assigned to an employee / team / site. | schedule, target type + id, valid_from, valid_to |
| **PlanningException** | One-off schedule for a date. | employee or team, date, schedule day values, reason |
| **Pointage** (Punch) | Raw immutable event. | employee, type, server_time, device_time, event_time, lat, lng, accuracy, site, source, device, status, anomaly code, client_uuid, offline flag, mock flag |
| **Correction** | Corrected view over a punch or day. | target, action, original value, new value, user, date, reason |
| **JourneePresence** (Attendance day) | Calculated result. | employee, date, site, expected/actual times, all BR indicators, status, rule-set version, schedule ref, computed_at |
| **Absence / JourFerie** | Exceptions for the engine. | employee, type, period / company, date, label |
| **RegleCalcul** (Rule set) | Engine parameters. | overtime mode, thresholds, bands, legal bases, policies, validation levels, version |
| **CategorieMajoration** (Premium category) | Overtime categories and %. | rule set, code, band, day type, premium % |
| **Anomalie** (Anomaly) | Detected issue on a day or punch. | day, punch, code, severity, status, resolved_by |
| **Validation** | Overtime approval step. | day, level, decision, minutes, user, comment, date |
| **AuditLog** | Trace of every sensitive action. | entity, entity_id, action, old_value, new_value, user, timestamp, reason, ip |
| **Utilisateur / Role / Device** | Accounts, roles and bound devices. | login, password hash, roles, scope, device id, status |

### 7.2 Key relationships

`Societe 1—* Site`, `Societe 1—* Employe`, `Employe 1—* Affectation *—1 Site`, `Planning 1—* PlanningJour`, `Planning 1—* PlanningAffectation → (Employe | Equipe | Site)`, `Employe 1—* Pointage`, `Employe 1—* JourneePresence`, `JourneePresence 1—* Anomalie`, `JourneePresence 1—* Validation`, `RegleCalcul 1—* CategorieMajoration`.

### 7.3 Data integrity rules

- **DR-01** Raw `Pointage` rows are insert-only. Changes go through `Correction` and `AuditLog`.
- **DR-02** `JourneePresence` is derived data and can be deleted and recomputed at any time from the inputs.
- **DR-03** Matricule is unique per company. `client_uuid` is unique globally.
- **DR-04** Assignment and schedule-assignment periods of the same kind for the same target shall not overlap.
- **DR-05** Timestamps are stored in UTC. Business dates are computed in the site time zone.

---

## 8. Coherence controls and acceptance criteria

### 8.1 Coherence controls ([R1] §9)

| Control | Implemented by |
|---|---|
| An exit must not precede its matching entry. | BR-20 |
| A new entry must take an already open day into account. | BR-21 |
| Calculations must be reproducible from raw punches and the applicable schedule. | BR-25, FR-CAL-08 |
| Dates and times must be consistent on the server, including when the phone clock drifts. | BR-24, CON-5 |

### 8.2 Acceptance tests

| Test | Situation | Expected result | Requirements |
|---|---|---|---|
| T01 | Normal entry/exit | Day `VALID`, net time calculated. | FR-CAL-01, BR-03…07 |
| T02 | Late entry | Lateness calculated according to tolerance. | BR-01 |
| T03 | Early exit | Early departure calculated. | BR-02 |
| T04 | Exit after schedule | Surplus, then the OT rule applied (mode, threshold, validation). | BR-08…11, FR-VAL |
| T05 | Forgotten exit | Automatic exit (safety close) or anomaly, per rule. | FR-EXT-05/06, FR-ANO-01 |
| T06 | Temporary GPS exit | The grace delay avoids a false close. | FR-EXT-02/03 |
| T07 | Out-of-zone punch | Blocked or anomaly, per configuration. | FR-PNT-06 |
| T08 | GPS unavailable | Controlled refusal or anomaly mode. | FR-PNT-07 |
| T09 | Double punch | No incoherent duplicate. | FR-PNT-09, FR-SYN-03, BR-21 |
| T10 | Night shift | Day crossing midnight correctly attached. | FR-PLN-03, BR-12 |
| T11 | Public holiday / rest day | Specific calculation category. | FR-CAL-05, BR-13/14 |
| T12 | Site change | Correct assignment and zone for the date. | FR-ORG-04/05, FR-PNT-05 |
| T13 | §8 reference case (golden) | 12 min / 9h06 / 8h36 / 7h30 / 1h06 (NET) / 1h18 (AFTER_END). | §4.14.2 |
| T14 | Offline punch, synced 3 h later | Event time estimated per BR-24, `OFFLINE` flag, idempotent on resend. | FR-SYN-*, BR-24 |
| T15 | Phone clock shifted +20 min (online) | Server time used; `CLOCK_DRIFT` recorded. | BR-24, CON-5 |
| T16 | Two-level OT validation | Manager approves 45 min of 66, HR approves; retained = 45 min, audited. | FR-VAL-* |
| T17 | HR correction of missing exit | Raw punch unchanged; correction and audit hold old/new/user/date/reason; recalculated. | FR-ANO-03/04 |
| T18 | Rule change and recalculation | Changing `overtime_mode` recalculates the open period; locked periods unchanged. | FR-CAL-07/11 |
| T19 | Mock location | Punch flagged `MOCK_LOCATION`. | FR-PNT-11 |
| T20 | Employee without schedule | Punches accepted; day `NO_SCHEDULE`; time treated per FR-CAL-10. | FR-CAL-10 |
| T21 | RBAC scope | A Manager of Meknès cannot read or validate Rabat employees (HTTP 403). | FR-AUT-03/04 |

### 8.3 Global acceptance

The prototype is accepted when an **end-to-end demonstration** succeeds: data is created on the Web, employees and schedules are assigned, employees punch on Android, punches sync to the server, days are calculated, and results are consulted and exported on the Web ([R1] p.2). In addition, T01–T21 must pass on the demonstration dataset.

---

## 9. Demonstration dataset

### 9.1 Sites (from [R1] §2, plus one H-B residence)

| Site | City | Type | Indicative schedule | Geofence |
|---|---|---|---|---|
| Siège Rabat | Rabat | Head office / administrative | 08:30 – 16:30 | configurable radius (e.g. 100 m) |
| Agence Casablanca | Casablanca | Agency | 09:00 – 17:00 | configurable |
| Dépôt Kénitra | Kénitra | Depot / field | 07:30 – 15:30 | configurable |
| Chantier Salé | Salé | Construction site | 08:00 – 18:00 | configurable |
| Unité Meknès | Meknès | Operational unit | per team | configurable |
| **Résidence Al Andalous** *(H-B managed, fictitious)* | Rabat | Residence (copropriété) | shifts 06–14 / 14–22 / 22–06 | configurable |

### 9.2 Employees (from [R1] §3, plus H-B field staff; all names fictitious)

| Matricule | Employee | Job | Site | Schedule |
|---|---|---|---|---|
| EMP-001 | Hassan El Amrani | Technician | Rabat | 08:30 – 16:30 |
| EMP-002 | Salma Bennani | Administrative assistant | Casablanca | 09:00 – 17:00 |
| EMP-003 | Mehdi Alaoui | Field agent | Kénitra | 07:30 – 15:30 |
| EMP-004 | Yassine Tazi | Site foreman | Salé | 08:00 – 18:00 |
| EMP-005 | Khadija Zahraoui | HR manager | Rabat | 08:30 – 16:30 |
| EMP-006 | Amine Berrada | Warehouse keeper | Kénitra | 06:00 – 14:00 |
| EMP-007 | Sara Lahlou | Administrative officer | Meknès | 09:00 – 17:00 |
| EMP-008 | Omar Chraibi | Supervisor | Meknès | 14:00 – 22:00 |
| EMP-009 | Youssef Idrissi | Technician | Rabat | 08:30 – 16:30 (reference case) |
| EMP-010 | Karim Ouazzani | Security guard | Résidence Al Andalous | night team 22:00 – 06:00 |

### 9.3 Punch scenarios to generate ([R1] §3)

A seed script shall generate a month of punches covering: a normal day; lateness of a few minutes; early departure; hours after the end of the schedule; a forgotten exit with automatic exit generated; an attempted punch outside the site zone; an employee without a schedule for the day; authorised work on another site (temporary assignment); a night shift across midnight; work on a public holiday; an offline punch; and the §8 reference case.

---

## 10. Appendices

### 10.1 RBAC matrix

| Capability | Super-Admin | Company Admin | HR | Manager | Employee |
|---|:-:|:-:|:-:|:-:|:-:|
| Manage companies | ✔ | – | – | – | – |
| Manage sites, teams, users | ✔ | ✔ | – | – | – |
| Manage employees & assignments | ✔ | ✔ | ✔ (HR fields) | – | – |
| Manage schedules & rule sets | ✔ | ✔ | view | view | – |
| View raw punches | ✔ | ✔ | ✔ | ✔ (scope) | own |
| Correct days / anomalies | – | ✔ | ✔ | ✔ (scope, if enabled) | – |
| Validate overtime — level 1 | – | – | – | ✔ (scope) | – |
| Validate overtime — final | – | ✔ | ✔ | – | – |
| Dashboard | ✔ | ✔ | ✔ | ✔ (scope) | – |
| Exports | ✔ | ✔ | ✔ | ✔ (scope) | – |
| Lock / reopen payroll period | – | ✔ | ✔ | – | – |
| View audit log | ✔ | ✔ | ✔ | – | – |
| Punch (mobile) | – | – | if also employee | if also employee | ✔ |

### 10.2 Employee day status

```mermaid
stateDiagram-v2
    [*] --> NOT_PUNCHED
    NOT_PUNCHED --> PRESENT: Punch IN accepted
    NOT_PUNCHED --> ANOMALY: OUT without IN / scheduled but absent
    PRESENT --> EXITED: Manual OUT / auto-exit (certain)
    PRESENT --> ANOMALY: Safety close / uncertain auto-exit / out-of-zone
    EXITED --> PRESENT: New IN (multi-pair day)
    ANOMALY --> EXITED: HR/Manager correction
    EXITED --> [*]
```

### 10.3 Delivery phases ([R1] §10)

| Phase | Content |
|---|---|
| 1 | Analysis, use cases and data model (**this SRS + SDD**). |
| 2 | API, authentication, companies, sites and employees. |
| 3 | Schedules and calculation rules. |
| 4 | Android application and GPS punches (incl. auto-exit, offline). |
| 5 | Web: tracking, calculations, anomalies, validation and dashboards. |
| 6 | Tests, exports, documentation and final demonstration. |

### 10.4 Open points to confirm with H-B

1. Exact premium percentages, night band and legal bases per contract type (the defaults in §4.14.1 are to be validated).
2. Default geofence radius per site type (residence vs construction site).
3. Whether managers may correct days directly or only propose corrections (FR-VAL-06).
4. Policy for guards on 12 h or 24 h shifts (whether the maximum duration and break rules differ).
5. Yearly procedure for entering religious holidays.
