"""Writes video_demo/narration_fr.txt from timeline.py (same text as the voice and subtitles)."""
import json
from pathlib import Path
import timeline as T
ROOT = Path(__file__).resolve().parents[1]
durs = json.loads((ROOT / "assets/voice/durations.json").read_text())
st = T.starts()
def ts(x):
    m, s = divmod(x, 60)
    return f"{int(m):02d}:{s:04.1f}"
lines = ["NARRATION — Pointage & Présence — H-B PREMIUM COPRO",
         "Vidéo de démonstration — 7 min 00 s — français",
         "Voix de synthèse locale (Piper, fr_FR-siwis-medium). Chaque réplique commence "
         f"{T.LEAD:.2f} s après le début de son plan ; [début – fin de la voix].", ""]
scene = None
for bid, sc, slot, text in T.BEATS:
    if sc != scene:
        scene = sc
        s0 = st[bid]
        s1 = s0 + sum(s for _, x, s, _ in T.BEATS if x == sc)
        lines += ["=" * 74, f"SCÈNE {sc} — {T.SCENES[sc].upper()} ({ts(s0)} – {ts(s1)})", "=" * 74, ""]
    a = st[bid] + T.LEAD
    lines += [f"[{ts(a)} – {ts(a + durs[bid])}]  ({bid})", text, ""]
lines += ["=" * 74, "NOTES", "=" * 74,
          "- Toutes les personnes, tous les sites et tous les pointages sont fictifs (jeu de démonstration).",
          "- Les chiffres cités (08:42, 12 min, 17:48, 14:50, 450 m…) sont ceux affichés par l'application",
          "  pendant l'enregistrement ; le pointage mobile de la scène 2 est un vrai pointage, fait le",
          "  samedi 28/11/2026 à 00:55 (jour de repos de l'employé), tel que le serveur l'a enregistré.",
          "- Aucun mot de passe, PIN ou jeton n'est prononcé ni affiché en clair."]
(ROOT / "narration_fr.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("ok")
