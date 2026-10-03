# Final demo script — Pointage & Présence `v1.0.0`

**Audience:** the jury and H-B. **Length:** about 15 minutes, then questions.
**Goal:** show the full chain required by the specification ([R1] p.2): set-up on the Web → punches on Android → synchronisation → calculation → review, correction and validation → dashboard → export.

---

## 0. Preparation (the day before)

| Item | Check |
|---|---|
| Demo server | `https://<demo domain>/api/v1/health` returns `ok`; the worker runs (`docker compose logs worker`). |
| Data | Fresh demo dataset: `docker compose exec api python -m seeds.seed_demo` on an empty database. The month of August 2026 holds the reference case and two days to review. |
| Phone | Android phone (or emulator with a window) with the app built for the demo URL; logged out; location on. |
| Accounts | `rh@hb.example`, `manager.meknes@hb.example` (password `SEED_PASSWORD`), employee `EMP-001` / PIN `SEED_PIN`. |
| Browser | Two windows: HR, and a private window for the manager. Zoom 110 %. |
| Fallback | The recorded video of this script and the screenshots of the [user guide](USER_GUIDE.md) on a USB key, in case the network fails. |

If you demo on the emulator, prepare a location route (GPX) that leaves the Siège Rabat zone, for step 4.

---

## 1. Context (1 min)

H-B PREMIUM COPRO manages residences, offices and sites. Employees punch with a phone; the server checks the position against the site zone, calculates every day from the schedule and the rules, and HR reviews, validates and exports the month.

Show the architecture picture of the [technical documentation](TECHNICAL.md) §1.

## 2. Set-up on the Web (2 min) — HR or admin

1. *Sites*: open **Siège Rabat**, show the map zone and the 100 m radius.
2. *Employés*: open **EMP-001**, show the principal assignment and the mobile access.
3. *Plannings*: show **Siège 08:30-16:30** and its resolved preview.
4. *Règles de calcul*: overtime mode `NET_SURPLUS`, two validation levels, manager corrections under HR confirmation; every save is a new version, with *Applicable à partir du*.

## 3. Punching on Android (2 min) — EMP-001

1. Log in as `EMP-001`; accept the privacy notice and the location permission.
2. Home: site, planned hours, status *Non pointé*. Tap **Pointer l'entrée** → *Entrée enregistrée*, status *Présent*.
3. In the HR window, the dashboard tile *Présents* increases within a minute; *Pointages bruts* shows the punch with its distance and accuracy.

## 4. Offline and automatic exit (2 min)

1. Turn on airplane mode, tap **Pointer la sortie** → *enregistrée hors ligne*; the home screen shows one punch waiting.
2. Turn airplane mode off → the punch is sent. In *Pointages bruts*, it has the *Hors ligne* flag and its real time (not the sending time).
3. *(Optional, emulator with a route)* Punch in again, play the route out of the zone: the notification *Vérification du départ* appears; after the grace delay the automatic exit is recorded with source *Sortie auto*.

Explain the server safety close: a forgotten exit is closed by the worker and sent to review (day **EMP-007, 13/08**).

## 5. Calculation: the reference case (2 min)

Open *Journées de présence*, filter **EMP-009**, **11/08/2026**, open the day:

- entry 08:42 for 08:30 → lateness 12 min;
- gross 9h06, break 0h30, net 8h36, target 7h30;
- surplus 1h06 (`NET_SURPLUS`, the default) vs 1h18 after the scheduled end — both are stored;
- status *HS à valider*: the overtime waits for validation.

This is the §8 case of the specification and the golden test T13.

## 6. Review and correction (2 min) — HR

1. *Anomalies*: the queue shows **EMP-002, 19/08** (*Sortie manquante*) and **EMP-007, 13/08** (*Journée non clôturée*).
2. Open EMP-002 → *Corriger* → *Ajouter un pointage manquant*, exit at 17:00 (suggested), reason "Oubli de pointage, sortie confirmée par le chef d'agence" → *Enregistrer*.
3. The day becomes *Valide*; the anomaly is *Résolue* by HR; the punch list shows the raw entry and the added exit (*Correction RH*); the audit log holds the old value, the new value, the user, the time and the reason. The raw punch is untouched (T17).
4. Click *Annuler la correction* to show the revert, then redo it.

## 7. Two-level overtime validation (2 min)

1. Manager window: *Heures sup. à valider* lists the Meknès overtime only (scope, T21). On **EMP-011, 10/08**, *Ajuster* to 300 minutes with a comment.
2. HR window: the day appears with the manager's decision; *Approuver* → retained 5h00, day *Valide*; the decisions and the audit entries appear in the day detail (T16).
3. Try *Approuver* with another value via *Ajuster* to show that HR must give a reason to override.

## 8. Dashboard, lock and export (2 min)

1. *Tableau de bord*, period August: totals of normal hours and overtime per category with their premiums; daily chart.
2. *Journées de présence*: *Verrouiller le mois (08/2026)* → refused while days are still pending; show the message, then lock with *Verrouiller malgré…* and show that a correction is now refused (FR-CAL-11).
3. *Exports*: monthly report, August, **Excel** → open the file: metadata block, durations, retained overtime per category. Then the **PDF** of the daily report.

## 9. Quality and close (1 min)

- 238 back-end tests (engine 100 % covered), 31 Web tests, Android unit tests; T01–T21 automated (`test_acceptance_index.py`).
- Audit log, least-privileged database role, insert-only punches, daily backups with a tested restore, position retention.
- Next steps for H-B: field test on a real site, CNDP declaration, production server.

---

## Reset after a rehearsal

```bash
docker compose -f docker-compose.prod.yml down
docker volume rm pointage-demo_db-data        # deletes all data
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml exec api python -m seeds.seed_demo
```
