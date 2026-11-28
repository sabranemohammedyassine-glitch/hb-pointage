# Storyboard — Pointage & Présence (H-B PREMIUM COPRO)

**7 min 00 s · 1920×1080 · 30 fps · French narration and subtitles.**
Narration: [narration_fr.txt](narration_fr.txt) · Subtitles: [subtitles_fr.srt](subtitles_fr.srt) · Timeline source: [tools/timeline.py](tools/timeline.py).

Everything shown in scenes 2 to 6 is the real application, recorded on 28/11/2026 between 00:54 and 01:24 (Africa/Casablanca): the Android app on an emulator, the web platform in Chromium, the FastAPI back end, the PostgreSQL database and the worker. Demo data: `seeds.seed_demo` (August 2026) plus [tools/seed_week.py](tools/seed_week.py), which adds the week of Monday 23 to Saturday 28 November 2026 with one example of each case. All people and sites are fictitious.

**Accounts.** Web: `rh@hb.example` (HR, Khadija Zahraoui). Mobile: `EMP-001` (Hassan El Amrani, Siège Rabat, 08:30–16:30, Monday to Friday). The password and the PIN are typed into masked fields; they are never shown in clear.

---

## Scene 1 — Introduction · 00:00–00:35

| Time | Screen | Source |
|---|---|---|
| 00:00–00:07 | Title card: "Pointage & Présence", subtitle, "H-B PREMIUM COPRO" | generated ([tools/graphics.py](tools/graphics.py)) |
| 00:07–00:25.5 | Real HR dashboard capture, slow zoom; captions "Le défi" then "La solution" | `assets/still_dashboard.png` (real capture) |
| 00:25.5–00:35 | Three-part card: Android app / web platform / calculation engine | generated |

## Scene 2 — Employee mobile experience · 00:35–02:00

Real Android app (debug build of `android/`) on an emulator, GPS fixed inside the Siège Rabat zone (`34.020882, -6.841650`). The phone is shown in a device frame; on the right, the step title and a live magnified view of the relevant part of the same screen.

| Time | Step | What happens on screen (real) |
|---|---|---|
| 00:35–00:41 | 1 Ouverture | Launcher search "Point…", tap the *Pointage* app |
| 00:41–00:52 | 2 Connexion | Matricule `EMP-001`, PIN masked, *Se connecter* |
| 00:52–01:01 | 3 Données | *Protection de vos données* (loi 09-08), *J'ai lu et j'accepte* |
| 01:01–01:10 | 4 Localisation | *Localisation nécessaire* → *Autoriser* → Android dialog → *Lorsque vous utilisez l'appli*; automatic exit: *Plus tard* |
| 01:10–01:24 | 5 Accueil | Notifications: *Plus tard*; home: *Non pointé*, Horaire prévu *Repos* (Saturday), Siège Rabat, zone 100 m |
| 01:24–01:34 | 6 Entrée | *Pointer l'entrée* → *Localisation en cours…* → server answer "Entrée enregistrée à 00:55 — Siège Rabat (0 m)" |
| 01:34–01:42 | 7 Présent | Status *Présent*, "Dernier pointage : Entrée à 00:55" |
| 01:42–01:52 | 8 Historique / Planning | *Mes pointages (7 jours)* with the new entry on top; *Mon planning* 08:30–16:30, Saturday and Sunday *Repos* |
| 01:52–02:00 | 9 Sortie | *Pointer la sortie* → "Sortie enregistrée à 00:55 — Siège Rabat (0 m)", status *Sorti* |

Both punches are real API calls (`POST /punches`), accepted by the server at 00:55:30 and 00:55:59 with a distance of 0.2 m and an accuracy of 5 m. Saturday is a rest day for EMP-001: the engine files the day as `REST`; the narration says so.

## Scene 3 — HR dashboard · 02:00–03:10

| Time | Screen | Action |
|---|---|---|
| 02:00–02:13 | Connexion | E-mail typed, password masked, *Se connecter* |
| 02:13–02:33 | Tableau de bord — today | Tiles Attendus 4 · Présents 0 · Sortis 1 (the phone punch) · En retard · Absents · Pas encore arrivés · En anomalie |
| 02:33–02:42 | Journées en anomalie à traiter | Hover the queue (hors zone, sortie auto incertaine, sans planning, sortie manquante, absence non justifiée) |
| 02:42–02:56 | Totaux de la période (01/11–30/11) | Heures normales, HS en attente, retards, départs anticipés, chart and overtime by category |
| 02:56–03:10 | Filtre *Site* | Siège Rabat, then Chantier Salé: every figure follows the filter |

## Scene 4 — Employees, sites, schedules · 03:10–04:00

| Time | Screen | Route |
|---|---|---|
| 03:10–03:20 | Employés (list) | `/employees` |
| 03:20–03:30 | EMP-001: Informations → Affectations → Accès mobile (PIN never shown) | `/employees/:id` |
| 03:30–03:41 | Sites → Siège Rabat: map, 100 m circle, *Pointage hors zone*; closed with *Annuler* | `/sites` |
| 03:41–03:50 | Plannings → Siège 08:30-16:30: days, pause, tolérances | `/schedules/:id` |
| 03:50–04:00 | *Aperçu* for EMP-001 from 28/11: resolved schedule, day by day | `/schedules/:id` |

## Scene 5 — Attendance days and calculation engine · 04:00–05:30

| Time | Case | Day opened (real data) | Figures shown |
|---|---|---|---|
| 04:00–04:13 | Règles de calcul | version 1 in force since 01/01/2026 | overtime mode, validation, bases, night, majorations, *Clôture de sécurité : à l'heure de fin prévue* |
| 04:13–04:21 | Journées de présence | Monday 23/11 | list of the day |
| 04:21–04:28 | Normal day | EMP-005, 23/11 | *Valide* |
| 04:28–04:49 | Lateness + overtime | EMP-009, 24/11 | IN 08:42 for 08:30 → Retard 0h12; OUT 17:48; Brut 9h06, Pause 0h30, Net 8h36, Normal 7h30, Surplus 1h06; *HS à valider* |
| 04:49–04:58 | Early departure | EMP-003, 24/11 | OUT 14:50 for 15:30 → Départ anticipé 0h40 |
| 04:58–05:06 | Forgotten exit | EMP-002, 23/11 | *Sortie manquante*, *À vérifier* |
| 05:06–05:16 | Safety close | EMP-007, 25/11 | OUT 17:00, source *Clôture auto*, *Journée non clôturée*, *Sortie auto incertaine* — created by the real worker job |
| 05:16–05:23 | Out of zone | EMP-001, 26/11 | IN at 449 m, *Hors zone*, accepted |
| 05:23–05:30 | Night shift | EMP-010, 26/11 | IN 26/11 21:52, OUT 27/11 06:03, one work day |

## Scene 6 — Corrections, reports and exports · 05:30–06:25

| Time | Screen | Action (real) |
|---|---|---|
| 05:30–05:45 | EMP-002, 23/11 → *Corriger* | *Ajouter un pointage manquant*, Sortie 17:00 (suggested), reason typed, *Enregistrer* → day *Valide*, correction and audit log shown |
| 05:45–05:55 | Pointages bruts | Table (the two phone punches at the top, 0 m ±5 m), then *Carte* |
| 05:55–06:04 | Journées de présence | Filters: 23/11–27/11, site Agence Casablanca, employee EMP-002 |
| 06:04–06:15 | Exports | *Mensuel*, *PDF*, *Télécharger* → the downloaded file opens in the browser's PDF viewer ("Rapport mensuel de présence") |
| 06:15–06:25 | Tableau de bord | Back to the dashboard |

## Scene 7 — Conclusion · 06:25–07:00

| Time | Screen | Source |
|---|---|---|
| 06:25–06:50 | Split screen: phone (status *Sorti*) and web dashboard | real captures |
| 06:50–07:00 | End card: "Pointage & Présence", "H-B PREMIUM COPRO", "Une gestion intelligente, centralisée et géolocalisée des présences.", credits | generated |

---

## Production

| Item | How |
|---|---|
| Web recording | Playwright drives Chromium (kiosk, 1745×982 CSS px at 110 % = 1920×1080) on Xvfb; FFmpeg `x11grab` 30 fps. A small cursor overlay shows the mouse; a magenta flash marks t = 0 of each take. [tools/record_web.py](tools/record_web.py) |
| Mobile recording | Android emulator (API 36.1), `adb screenrecord`, driven by `adb input` through the UI tree. [tools/record_mobile.py](tools/record_mobile.py) |
| Voice | Piper TTS, voice `fr_FR-siwis-medium`, run locally; checked by transcribing every line back with Whisper. [tools/make_voice.py](tools/make_voice.py) |
| Music | Original ambient pad, synthesized locally (royalty-free), ducked under the voice. [tools/make_music.py](tools/make_music.py) |
| Assembly | [tools/assemble.py](tools/assemble.py): clips, section labels, fades, voice at the beat slots, loudness −16 LUFS, burned-in subtitles, H.264 + AAC |

## Limitations and decisions (documented, not hidden)

- **Saturday recording.** The server timestamps punches with its own clock and the recording took place on Saturday 28/11/2026 at 00:55. The live punch is therefore on a rest day for EMP-001; the narration says so. It was not simulated, and the server clock was not changed.
- **Time-zone data of the emulator.** Every available Android emulator image ships IANA tzdata 2025b/c, where Africa/Casablanca is UTC+1. Since 20/09/2026 (IANA 2026 releases) it is UTC+0, which the server and the browser already use. Without a fix, the phone showed every time one hour late. [tools/emulator_tzdata.py](tools/emulator_tzdata.py) overlays IANA 2026f (bionic `tzdata` + ICU resources) on the emulator; the application itself is unchanged. On a real phone, Google Play system updates deliver this data.
- **Bug found and fixed in the worker.** `app/jobs/runner.py` did not import `app.models`, so every safety-close run failed (`NoReferencedTableError` on `punch.device_id`). The one-line fix (`import app.models`) is in `backend/app/jobs/runner.py`; after it, the real worker closed the open day of EMP-007 (25/11) shown in scene 5.
- **Correction retaken once.** The HR correction of scene 6 was recorded twice (the first take showed Chrome's "save password" bubble). Between the takes it was reverted with the application's own *revert* feature; the day's history therefore shows a reverted correction and the new one. Nothing was edited in the database by hand.
- **Not shown for lack of time:** offline mode, automatic exit, two-level overtime validation, payroll month lock. They exist in the code base (see `README.md`).
