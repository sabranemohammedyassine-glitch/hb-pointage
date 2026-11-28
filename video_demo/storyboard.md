# Storyboard — Pointage & Présence (H-B PREMIUM COPRO)

7 min 00 s · 1920×1080 · 30 fps · narration and subtitles in French.
Narration text: [narration_fr.txt](narration_fr.txt). Every screen below exists in the code base (route or Android screen given in the last column). Data comes from `backend/seeds/seed_demo.py`.

**Accounts.** Web: `rh@hb.example` (HR). Mobile: `EMP-001` (Siège Rabat, 08:30–16:30, Monday to Friday). The password and the PIN are typed off-screen or masked. They are never shown in clear.

**Timing constraint.** The live punch in scene 2 uses the server clock. To get a punch with no lateness, record scene 2 on a weekday between 08:20 and 08:40 (Africa/Casablanca). At any other time the punch is still real, but the dashboard will show it as late. If that happens, the narration says so and does not hide it.

---

## Scene 1 — Introduction · 00:00–00:35

| Time | Screen | Action | Source |
|---|---|---|---|
| 00:00–00:08 | Title card: "Pointage & Présence", "H-B PREMIUM COPRO" | Fade in | `assets/intro.png` (generated) |
| 00:08–00:26 | Real dashboard capture, slow zoom | None | Web `/` |
| 00:26–00:35 | Three-panel card: Android / Web / calculation engine | Fade between panels | `assets/architecture.png` (generated) |

## Scene 2 — Employee mobile experience · 00:35–02:00

Recorded on the Android emulator. The GPS point is set inside Siège Rabat (`34.020882, -6.841650`).

| Time | Screen | Action | Source |
|---|---|---|---|
| 00:35–00:43 | Launcher → "Pointage" app | Open the app | `MainActivity` |
| 00:43–00:54 | Connexion | Matricule `EMP-001`, PIN masked, *Se connecter* | `ui/login/LoginScreen.kt` |
| 00:54–01:03 | Protection de vos données | Scroll, *J'ai lu et j'accepte* | `ui/onboarding/ConsentScreen.kt` |
| 01:03–01:11 | Localisation nécessaire → system dialog | *Autoriser* | `ui/onboarding/PermissionsScreen.kt` |
| 01:11–01:24 | Accueil: site, horaire prévu, "Zone de pointage : 100 m", status *Non pointé* | Zoom on the site card | `ui/home/HomeScreen.kt` |
| 01:24–01:34 | *Pointer l'entrée* → "Localisation en cours…" → "Envoi du pointage…" | Tap | `HomeViewModel` → `POST /punches` |
| 01:34–01:42 | Confirmation "Entrée enregistrée à …", status *Présent* | Zoom on the message | real API response |
| 01:42–01:52 | Onglet *Historique*, then *Planning* | Tap the tabs | `HistoryScreen.kt`, `ScheduleScreen.kt` |
| 01:52–02:00 | *Pointer la sortie* → status *Sorti* | Tap | `POST /punches` |

## Scene 3 — HR dashboard · 02:00–03:10

Recorded in Chrome with Playwright, 1920×1080, zoom 110 %.

| Time | Screen | Action | Source |
|---|---|---|---|
| 02:00–02:16 | Connexion | E-mail, masked password, *Se connecter* | Web `/login` |
| 02:16–02:38 | Tableau de bord: Attendus, Présents, Sortis, Absents, Pas encore arrivés, En retard, En anomalie | Highlight each tile; EMP-001 is counted | Web `/` |
| 02:38–02:45 | Journées en anomalie à traiter | Hover the list | Web `/` |
| 02:45–02:56 | Période = August 2026: totals, overtime by category, daily chart | Change the period | Web `/` |
| 02:56–03:10 | Filtre *Site* (Siège Rabat → Dépôt Kénitra) | Change the filter | Web `/` |

## Scene 4 — Employees, sites, schedules · 03:10–04:00

| Time | Screen | Action | Source |
|---|---|---|---|
| 03:10–03:20 | Employés (list) | Scroll | `/employees` |
| 03:20–03:29 | EMP-001 profile: tabs Informations / Affectations / Accès mobile | Open the tabs; the PIN is never shown | `/employees/:id` |
| 03:29–03:39 | Sites → Siège Rabat: map, 100 m circle, *Pointage hors zone* policy | Open the site | `/sites` |
| 03:39–03:49 | Plannings → "Siège 08:30-16:30": days, pause, tolerances | Open the schedule | `/schedules/:id` |
| 03:49–04:00 | *Aperçu* tab: resolved schedule over two weeks | Open the tab | `/schedules/:id` |

## Scene 5 — Attendance days and calculation engine · 04:00–05:30

All days below are from the August 2026 seed.

| Time | Case | Employee / day | Shown on screen | Source |
|---|---|---|---|---|
| 04:00–04:12 | Rule set | — | Overtime mode, tolerances, safety close, version | `/rules` |
| 04:12–04:20 | Attendance list | August 2026 | Statuses and columns Retard / Net / HS candidates | `/attendance` |
| 04:20–04:27 | Normal day | EMP-005, an ordinary weekday | Status *Valide* | day drawer |
| 04:27–04:50 | Lateness + overtime (reference case T13) | EMP-009, 11/08 | IN 08:42, OUT 17:48, Retard 12 min, Brut / Pause / Net, *HS à valider* | day drawer |
| 04:50–04:59 | Early departure | EMP-003, 06/08 | OUT 14:50 for 15:30, *Départ anticipé* | day drawer |
| 04:59–05:07 | Forgotten exit | EMP-002, 19/08 | *Sortie manquante*, *À vérifier* | day drawer |
| 05:07–05:16 | Safety close | EMP-007, 13/08 | OUT with source *Clôture auto*, *Journée non clôturée* | day drawer |
| 05:16–05:22 | Out of the zone | EMP-001, 18/08 | Anomaly *Hors zone*, distance shown | day drawer |
| 05:22–05:30 | Night shift across midnight | EMP-010 (guard, 22:00–06:00) | IN at about 21:55, OUT the next morning on the same day | day drawer |

## Scene 6 — Reports and HR operations · 05:30–06:25

| Time | Screen | Action | Source |
|---|---|---|---|
| 05:30–05:43 | EMP-002, 19/08 → *Corriger* → *Ajouter un pointage manquant*, 17:00, reason → *Enregistrer* | Real correction; the day becomes *Valide*; audit shown | `CorrectionDialog.tsx` |
| 05:43–05:52 | Pointages bruts: table, then *Carte* | Switch the view | `/punches` |
| 05:52–06:00 | Journées de présence: filters employee, site, period | Apply the filters | `/attendance` |
| 06:00–06:10 | Exports: *Mensuel*, August, *Excel (XLSX)* → *Télécharger* | Real download; the file opens in a preview | `/exports` |
| 06:10–06:25 | Return to the dashboard | Slow zoom | `/` |

## Scene 7 — Conclusion · 06:25–07:00

| Time | Screen | Source |
|---|---|---|
| 06:25–06:50 | Split screen: mobile home screen (left) and web dashboard (right) | Captures from scenes 2 and 3 |
| 06:50–07:00 | End card: "Pointage & Présence", "H-B PREMIUM COPRO", "Une gestion intelligente, centralisée et géolocalisée des présences." | `assets/outro.png` (generated) |

---

## Features not shown, and why

- **Automatic exit (geofence)** and **offline mode** exist (see `README.md`), but the 7-minute storyboard has no room for them. They can replace the out-of-zone case if needed.
- **Two-level overtime validation** and the **payroll month lock** exist but are left out for time.
- Nothing in this storyboard shows a feature that the code does not have.
