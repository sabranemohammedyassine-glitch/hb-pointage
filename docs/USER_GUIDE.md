# User guide — Pointage & Présence

**H-B PREMIUM COPRO attendance system, version 1.0 (November 2026)**

This guide is for the people who use the system every day:

- **HR and administrators**, who review, correct, validate and export attendance (chapter 2);
- **Managers**, who follow their team and give the first decision on overtime (chapter 3);
- **Employees**, who punch with the Android app (chapter 4).

The Web platform and the app are in French. This guide quotes the French labels exactly as they appear on screen, in *italics*.

---

## 1. Getting started on the Web platform

### 1.1 Signing in

Open the address given by your administrator and sign in with your e-mail and password (*Connexion*). After 5 failed attempts, sign-in is blocked for a few minutes. You can change your password from the account menu (top right).

### 1.2 What each role sees

| Role | Menu entries |
|---|---|
| Super-Admin, Company Admin | Everything, including *Sociétés* (Super-Admin), *Utilisateurs* and the editing of *Règles de calcul*. |
| HR (*RH*) | Dashboard, anomalies, overtime validation (final level), attendance days, raw punches, exports, employees, schedules, absences, holidays; read-only rules. |
| Manager | The same screens, limited to the sites and teams of the manager's scope, and read-only except the first-level overtime decision (and corrections, when the rule set allows them). |

### 1.3 The filter bar

Most screens share the same filter bar: *Site*, *Équipe*, *Service* (department), *Employé* and the period (*Du* / *Au*). The Super-Admin also chooses the *Société*.

- Filters are kept in the page address, so a filtered page can be bookmarked or sent to a colleague.
- *Effacer les filtres* resets them.
- Data outside your scope never appears, whatever the filters.

---

## 2. HR and administrators

### 2.1 Dashboard (*Tableau de bord*)

![Dashboard](images/dashboard.png)

The top row shows **today** for the selected site, team, department or employee. It refreshes every minute:

| Tile | Meaning |
|---|---|
| *Attendus* | Employees scheduled today (excused absences excluded). |
| *Présents* | Punched in, not yet out. |
| *Sortis* | Punched in and out. |
| *En retard* | Arrived after the planned time (beyond the tolerance). |
| *Absents* | Scheduled, no punch, and the planned end has passed. |
| *Pas encore arrivés* | Scheduled, the planned start has passed, no punch yet. |
| *En anomalie* | Days with an open anomaly. Click the tile to open the anomaly queue. |
| *Absences justifiées* | Leave, sickness, mission… recorded for today. |

Below, on the left, *Journées en anomalie à traiter* lists the most recent days to review; click one to open its detail. On the right, *Totaux de la période* uses the period of the filter bar:

- normal hours, retained overtime, overtime waiting for validation, candidate overtime, lateness, early departures, absences and open anomalies;
- a chart of the hours per day (normal, retained overtime, overtime waiting for validation);
- the overtime per category, with its premium percentage.

**Retained overtime** only counts overtime that is automatic or approved by HR. Overtime still waiting for a decision is shown apart.

### 2.2 Anomaly queue (*Anomalies*)

![Anomaly queue](images/anomalies.png)

The queue lists the **days** that have anomalies with the chosen status (*Ouverte* by default). You can filter by anomaly type (*Anomalie*) and by severity (*Gravité*):

- **Blocking** (*Bloquante*, red) anomalies stop the day from being valid: missing entry or exit, day not closed, uncertain automatic exit, incoherent sequence, unjustified absence.
- **Warnings** (*Avertissement*) need a look but do not block: punch out of zone, inaccurate or missing GPS, simulated position, phone clock drift, late synchronisation, no schedule.

The second tab, *En attente de confirmation RH*, lists the corrections made by managers that wait for your confirmation (§2.4).

Click a row to open the **day detail**.

### 2.3 Day detail and corrections

![Day detail](images/day-detail.png)

The day detail shows:

- the status, the site and every calculated value: planned and actual times, lateness, early departure, gross time, break, net time, normal hours, surplus, candidate and retained overtime;
- the anomalies with their status (*Ouverte*, *Résolue*, *Ignorée*);
- the punches: the raw time received from the phone (*Brut*), the time used for the calculation (*Retenu*), the source (manual, automatic exit, safety close, HR correction), the distance to the site and any flag;
- a map with the site zone and the punch positions (green: entry, red: exit);
- the corrections, the overtime decisions and the audit log of the day.

**To correct a day**, click *Corriger*:

![Correction](images/correction-dialog.png)

| *Type de correction* | Use it when… | You give |
|---|---|---|
| *Ajouter un pointage manquant* | The employee forgot to punch in or out. | Type (entry or exit) and time. The planned time is suggested. |
| *Corriger l'heure d'un pointage* | A punch has the wrong time (e.g. punched late on arrival). | The punch and its new time (within 24 h of the original). |
| *Neutraliser un pointage* | A punch should not count (stray tap, wrong day). | The punch. |
| *Changer le site* | The employee worked on another site that day. | The site. |
| *Marquer comme absence* | The day is a justified absence. | The absence type. |
| *Ignorer une anomalie* | The anomaly is understood and needs no change (e.g. a known GPS issue). | The anomaly. The *Ignorer* button next to an anomaly does the same. |

The **reason is mandatory**. Times are entered in the site's local time.

After saving, the day is recalculated at once. Anomalies that disappear are marked *Résolue* with your name:

![Day after the correction](images/day-corrected.png)

Good to know:

- **Raw punches are never modified.** A correction is stored next to them with the old value, the new value, your name, the date and the reason, and it appears in the audit log.
- An added punch appears with the source *Correction RH*. A neutralised punch stays visible, greyed out.
- *Annuler la correction* reverts a correction, with a reason. The day is recalculated, and an anomaly that comes back is reopened.
- A day in a **locked month** cannot be corrected (§2.6).

### 2.4 Confirming a manager's correction

When the rule set allows managers to correct days, their corrections are **not applied** until HR confirms them. They appear in *Anomalies → En attente de confirmation RH* and in the day detail with the label *En attente de confirmation RH*. Open the day, check the correction, then click *Confirmer* (it applies and the day is recalculated) or *Refuser* (with a reason).

### 2.5 Overtime validation (*Heures sup. à valider*)

![Overtime to validate](images/validation-hr.png)

When the rule set says overtime **requires validation**, a day with overtime goes to *HS à valider* (pending validation). Its overtime is not retained until the final decision.

- With **one level**, HR decides directly.
- With **two levels**, the manager decides first (§3.2); the day then appears in the HR list with the manager's decision.

For each day, the list shows the candidate overtime, its categories (day, night, rest day, public holiday) and the manager's decision. Choose:

| Action | Effect |
|---|---|
| *Approuver* | Keeps the manager's minutes, or all the candidate minutes when there was no manager decision. |
| *Ajuster* | Keeps the number of minutes you enter (at most the candidate). A comment is required. |
| *Refuser* | Keeps no overtime. A comment is required. |

A comment is also required when you **do not follow the manager's decision**. The final decision makes the day *Valide*, spreads the retained minutes over the categories, and is recorded in the audit log.

If a later correction changes the candidate overtime of a day, its validation starts again; earlier decisions stay in the history.

### 2.6 Attendance days and month lock (*Journées de présence*)

![Attendance days](images/attendance.png)

The grid shows one row per employee and day with the daily columns: planned and actual entry and exit, lateness, early departure, gross time, break, net time, normal hours, surplus, retained/candidate overtime, status and open anomalies. Filter by status with *Statut*; click a row for the day detail.

- *Recalculer la période* queues the filtered period for recalculation (normally not needed: every change recalculates the days it affects).
- *Verrouiller le mois (MM/YYYY)* locks the month of the *Du* date once payroll is closed. Locked days show *Verrouillé*: they are no longer recalculated, corrected or validated. Locking is refused while days still need review or validation, unless you tick *Verrouiller malgré les journées à traiter*.
- *Rouvrir le mois* unlocks it (with a reason); the month is then recalculated. Lock and unlock are both recorded in the audit log.

### 2.7 Raw punches (*Pointages bruts*)

![Raw punches on the map](images/punches-map.png)

The list shows every punch received, with its full metadata: time, employee, type, site, source, distance and GPS accuracy, offline flag, simulated position and anomaly codes. Use the switches to show only punches with an anomaly, a simulated position or sent offline. The map button shows the punches of the current page around the site zones.

The *Tentatives refusées* tab (HR and administrators) lists the punches the server refused, with the reason (out of zone with the *block* policy, no assignment, GPS refused…).

### 2.8 Exports (*Exports*)

![Exports](images/exports.png)

1. Set the filters and the period (required, at most one year).
2. Choose the report:
   - *Journalier*: one row per employee and day, with the daily columns;
   - *Mensuel*: one row per employee and month: days worked, absences, justified absences, normal hours, candidate overtime, retained overtime in total and **per category with its premium**, lateness, early departures and unresolved anomalies.
3. Choose the format: **Excel (XLSX)**, **PDF** or **CSV**, then *Télécharger*.

Every file starts with its metadata: company, period, generation time, user, filters and rule-set version(s). In Excel, durations are real durations (`[h]:mm`) that can be summed. The CSV uses `;` separators and opens directly in a French Excel. Exports respect your scope and are recorded in the audit log.

### 2.9 Employee history

![Employee history](images/history.png)

In *Employés*, open an employee and choose the *Historique* tab. Pick a month to see:

- the weekly and monthly totals compared with the legal base (44 h a week, 191 h a month by default), with the time beyond it;
- every day of the month, with the same columns as the attendance grid. Click a day for its detail.

### 2.10 Set-up screens

These screens were introduced in earlier versions and are only summarised here.

- *Sociétés*, *Sites* (with the map zone and radius), *Employés* (assignments, mobile access), *Équipes*, *Utilisateurs* (roles and manager scopes).
- *Plannings* (5 types, per-weekday grid, assignment to an employee, team or site, and the resolved-schedule preview), *Absences & exceptions*, *Jours fériés*.
- *Règles de calcul*: overtime mode, thresholds, bands, premiums, GPS and zone policies, automatic exit, validation levels, manager corrections. **Every save creates a new version.**

![Calculation rules](images/rules.png)

*Applicable à partir du*: leave it empty for the new version to apply from now. Give a past date to apply it from that date: the days from that date to today are recalculated, except those of locked months.

---

## 3. Managers

### 3.1 Your scope

You see the employees of the sites and teams assigned to you. The dashboard, the anomaly queue, the attendance days, the raw punches and the exports are all limited to them. Opening a day outside your scope is refused.

### 3.2 First-level overtime decision

![Manager validation](images/validation-manager.png)

When the rule set uses two validation levels, *Heures sup. à valider* lists your team's overtime waiting for your decision. *Approuver*, *Ajuster* (with the minutes and a comment) or *Refuser* (with a comment):

![Decision](images/decision-dialog.png)

Your decision then goes to HR, who give the final approval and may override it with a reason.

### 3.3 Corrections

If the rule set allows it, you can correct a day of your team as described in §2.3. Your correction is applied only **after HR confirms it**; until then the day shows *En attente de confirmation RH*. Otherwise the *Corriger* button is not shown.

---

## 4. Employees: the Android app

### 4.1 First launch

1. Install the app supplied by HR and sign in with your **matricule** (*Identifiant*) and your **PIN code**.
2. Read the privacy notice (*Protection de vos données*) and accept it: your position is read **only when you punch**, and, if automatic exit is enabled, for a few minutes when the phone detects that you leave the site. You are never tracked outside these moments.
3. Allow location access. If automatic exit is enabled, the app also asks for location *Toujours* (always) and for notifications.

### 4.2 Punching

The home screen (*Accueil*) shows your site, today's planned hours, your status and your last punch.

- Tap **Pointer l'entrée** when you arrive and **Pointer la sortie** when you leave. The app reads your position, sends the punch and shows the result: *enregistrée*, *enregistrée avec anomalie* (e.g. out of zone), or the reason of a refusal.
- If the app thinks the punch will be refused (out of zone, inaccurate GPS), it warns you first (*Pointage probablement refusé*); you can still send it (*Pointer quand même*).
- A second tap within two minutes is ignored (*Ce pointage était déjà enregistré*).

### 4.3 Without network

If the server cannot be reached, the punch is **kept on the phone** (encrypted) and sent automatically when the network returns: *enregistrée hors ligne. Elle sera envoyée dès le retour du réseau.* The home screen shows how many punches wait. Their time is the real time of the tap, even if they are sent hours later.

### 4.4 Automatic exit

If you leave the site without punching out, the phone notices it, shows the notification *Vérification du départ* and checks your position for a few minutes (the grace delay). If you are still away, it records your exit automatically. If you come back within the delay, nothing is recorded. If you forget completely, the server closes the day at the planned end or at the safety limit, and HR reviews it.

### 4.5 History and schedule

- *Historique*: your punches of the last 7 days, with their status (*Accepté*, *Avec anomalie*, *En attente d'envoi*, *Refusé*) and source (manual or automatic).
- *Planning*: your schedule for this week and the next (hours, break, rest days, holidays, absences).

Ask HR to correct a forgotten or wrong punch: you cannot change a punch from the app.

---

## 5. Reference

### 5.1 Day statuses

| Status | Meaning |
|---|---|
| *Prévu* | Scheduled, not yet started. |
| *Présent* | Punched in, not yet out. |
| *Valide* | Complete, no blocking anomaly, no overtime waiting. |
| *HS à valider* | Complete; overtime waits for a decision. |
| *À vérifier* | A blocking anomaly needs HR. |
| *Absent* | Scheduled, no punch. |
| *Absence justifiée* | Leave, sickness, mission… |
| *Repos / férié* | Rest day or public holiday without work. |
| *Verrouillé* | The month is locked. |

### 5.2 Anomalies

| Code (French label) | Meaning | Blocking |
|---|---|---|
| *Entrée manquante* | An exit without an entry. | yes |
| *Sortie manquante* | An entry without an exit after the end of the day. | yes |
| *Journée non clôturée* | Closed by the server's safety close. | yes |
| *Sortie auto incertaine* | Automatic exit without enough confirmations, or offline. | yes |
| *Séquence incohérente* | Punches in an impossible order. | yes |
| *Absence non justifiée* | Scheduled, no punch. | yes |
| *Hors zone* | Punch outside the site zone, accepted. | no |
| *GPS indisponible* / *GPS imprécis* | No position, or accuracy above the limit. | no |
| *Position simulée* | The phone reported a mock location. | no |
| *Horloge du téléphone décalée* | The phone clock differs from the server's. | no |
| *Synchronisation tardive* | An offline punch sent long after it was made. | no |
| *Sans planning* | Punches on a day without schedule. | no |

### 5.3 Frequent questions

- **A day stays *À vérifier* after my correction.** Another blocking anomaly remains: check the anomaly list of the day.
- **The *Corriger* button is missing.** The month is locked, or you are a manager and the rule set does not allow manager corrections.
- **An export is refused.** The period is missing or longer than one year, or the selection is too large: narrow the filters.
- **The tiles show 0 early in the morning.** Today's scheduled days are created at 02:00 and the counts fill in as employees punch.
