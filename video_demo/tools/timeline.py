"""Single source of truth for the demo video: scenes, beats, slot lengths and narration.

Every beat has a slot (seconds on the final timeline), the subtitle text, and optionally a
phonetic variant for the TTS voice. The recorders fill each slot with real footage; the
assembler places the voice at the start of the slot (+ LEAD seconds).
"""

LEAD = 0.35  # voice starts this long after the slot starts

# (scene id, French label shown in the corner)
SCENES = {
    1: "Introduction",
    2: "Application mobile — l'employé",
    3: "Plateforme web — tableau de bord RH",
    4: "Employés, sites et plannings",
    5: "Journées de présence et moteur de calcul",
    6: "Corrections, rapports et exports",
    7: "Conclusion",
}

# Replacements applied to the subtitle text to obtain what the voice says.
PHONETIC = [
    ("H-B PREMIUM COPRO", "Ache Bé Prémium Copro"),
    ("RH", "ère-ache"),
    ("se connecte", "se connècte"),
    ("code PIN", "code pine"),
    ("e-mail", "i-mèl"),
    ("Pointage et Présence.", "Pointage et Présence !"),
]

# id, scene, slot seconds, subtitle / narration text
BEATS = [
    # --- 1. Introduction (35 s)
    ("i1", 1, 7.0, "Pointage et Présence : la solution de gestion des temps de H-B PREMIUM COPRO."),
    ("i2", 1, 8.0, "Dans un environnement professionnel multi-sites, le suivi des présences représente un véritable défi."),
    ("i3", 1, 10.5, "Cette solution permet de digitaliser le pointage, de centraliser les données et d'automatiser le calcul des temps de travail grâce à la géolocalisation GPS."),
    ("i4", 1, 9.5, "Elle réunit trois briques : une application Android pour les employés, une plateforme web pour les RH, et un moteur de calcul configurable."),
    # --- 2. Mobile (85 s)
    ("m1", 2, 6.0, "Commençons du côté de l'employé, qui ouvre l'application Pointage sur son téléphone Android."),
    ("m2", 2, 11.0, "Il se connecte avec son matricule et un code PIN personnel, fournis par les RH : l'accès reste simple, même sur le terrain."),
    ("m3", 2, 9.0, "À la première connexion, l'application explique clairement quelles données sont enregistrées, et quand la position est lue."),
    ("m4", 2, 9.0, "L'employé autorise la localisation : elle est indispensable pour vérifier qu'il se trouve bien sur son site."),
    ("m5", 2, 14.0, "L'accueil affiche son site d'affectation, le Siège de Rabat, avec une zone de pointage de cent mètres. Nous sommes samedi : son planning indique un jour de repos."),
    ("m6", 2, 10.0, "Il appuie sur « Pointer l'entrée ». Le téléphone détermine sa position par géolocalisation et l'envoie au serveur, qui contrôle lui-même la distance au site."),
    ("m7", 2, 8.0, "Le serveur confirme l'entrée au Siège de Rabat, à zéro mètre du site : le statut passe à « Présent »."),
    ("m8", 2, 10.0, "L'onglet Historique retrace ses pointages des sept derniers jours, et l'onglet Planning, ses horaires à venir."),
    ("m9", 2, 8.0, "Il pointe ensuite sa sortie de la même manière : la sortie est enregistrée, et le statut devient « Sorti »."),
    # --- 3. HR dashboard (70 s)
    ("w1", 3, 13.0, "Passons à la plateforme web. La responsable RH s'identifie avec son adresse e-mail professionnelle ; chacun ne voit que ce que son rôle autorise."),
    ("w2", 3, 20.0, "Le tableau de bord présente la situation du jour, actualisée chaque minute : employés attendus, présents, sortis, en retard, absents, ou pas encore arrivés. Le pointage effectué à l'instant sur le téléphone y est déjà comptabilisé."),
    ("w3", 3, 9.0, "Les journées en anomalie sont signalées directement, pour être traitées sans attendre."),
    ("w4", 3, 14.0, "Sur la période choisie, ici le mois de novembre, il totalise les heures normales, les heures supplémentaires, les retards, les départs anticipés et les absences."),
    ("w5", 3, 14.0, "Un filtre par site permet de suivre chaque agence, dépôt, chantier ou résidence, depuis une seule interface centralisée."),
    # --- 4. Employees, sites, schedules (50 s)
    ("w6", 4, 10.0, "La gestion du personnel est centralisée : voici la liste des employés, avec leur matricule, leur fonction et leur site principal."),
    ("w7", 4, 10.0, "La fiche d'un employé regroupe ses informations, ses affectations, dont l'historique est conservé, et son accès mobile."),
    ("w8", 4, 11.0, "Chaque site est défini sur une carte : son centre, son rayon de pointage autorisé, et la règle à appliquer à un pointage hors zone."),
    ("w9", 4, 9.0, "Les plannings décrivent les horaires de chaque jour, avec la pause et les tolérances de retard et de départ."),
    ("w10", 4, 10.0, "L'aperçu montre, jour par jour, le planning réellement appliqué à un employé."),
    # --- 5. Attendance and calculation engine (90 s)
    ("w11", 5, 13.0, "Voici le cœur du système : le moteur de calcul. Ses paramètres se règlent dans les règles de calcul, et chaque modification crée une nouvelle version."),
    ("w12", 5, 8.0, "Chaque journée de chaque employé est calculée à partir des pointages, du planning et des règles."),
    ("w13", 5, 7.0, "Une journée normale : entrée et sortie dans les horaires, la journée est valide."),
    ("w14", 5, 21.0, "Le mardi vingt-quatre novembre, cet employé arrive à huit heures quarante-deux pour un début prévu à huit heures trente : le moteur calcule douze minutes de retard. Il part à dix-sept heures quarante-huit : après la pause, le surplus devient des heures supplémentaires, soumises à validation."),
    ("w15", 5, 9.0, "Ici, un départ anticipé : le magasinier du dépôt est parti à quatorze heures cinquante, au lieu de quinze heures trente."),
    ("w16", 5, 8.0, "Lundi, une sortie n'a jamais été pointée : la journée passe en « Sortie manquante » et attend une vérification RH."),
    ("w17", 5, 10.0, "Quand une journée reste ouverte trop longtemps, la clôture de sécurité la ferme automatiquement à l'heure de fin prévue, et l'envoie en vérification."),
    ("w18", 5, 7.0, "Un pointage à quatre cent cinquante mètres du site est accepté, mais signalé « Hors zone »."),
    ("w19", 5, 7.0, "Pour le gardien de nuit, le poste de vingt-deux heures à six heures reste rattaché à une seule journée, malgré minuit."),
    # --- 6. Corrections, reports, exports (55 s)
    ("w20", 6, 15.0, "Pour traiter l'anomalie, les RH corrigent la journée en ajoutant la sortie manquante. Le motif est obligatoire, et tout est tracé dans le journal d'audit."),
    ("w21", 6, 10.0, "Les pointages bruts restent consultables, en tableau ou sur une carte, avec la distance et la précision de chaque position."),
    ("w22", 6, 9.0, "Les journées se filtrent par employé, par site et par période, pour un suivi précis."),
    ("w23", 6, 11.0, "Le module d'exports produit un rapport journalier ou mensuel, en Excel, en PDF ou en CSV, selon les filtres choisis."),
    ("w24", 6, 10.0, "Les RH disposent ainsi de données fiables pour la paie, le suivi administratif et la prise de décision."),
    # --- 7. Conclusion (35 s)
    ("c1", 7, 7.5, "Du téléphone de l'employé jusqu'au rapport mensuel, toute la chaîne est couverte."),
    ("c2", 7, 17.5, "Grâce à cette solution, H-B PREMIUM COPRO dispose d'un système centralisé permettant d'améliorer la fiabilité du pointage, de simplifier le suivi des collaborateurs et d'automatiser le traitement des présences sur plusieurs sites."),
    ("c3", 7, 10.0, "Pointage et Présence. Une gestion intelligente, centralisée et géolocalisée des présences."),
]

TOTAL = 420.0


def tts_text(text: str) -> str:
    for a, b in PHONETIC:
        text = text.replace(a, b)
    return text


def starts() -> dict[str, float]:
    t, out = 0.0, {}
    for bid, _, slot, _ in BEATS:
        out[bid] = t
        t += slot
    return out


def scene_beats(scene: int) -> list[tuple[str, float]]:
    return [(b, s) for b, sc, s, _ in BEATS if sc == scene]


assert abs(sum(b[2] for b in BEATS) - TOTAL) < 1e-6, sum(b[2] for b in BEATS)
