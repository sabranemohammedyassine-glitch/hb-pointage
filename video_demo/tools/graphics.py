"""Renders the generated parts of the video (1920x1080, 30 fps), frame by frame with Pillow
piped into ffmpeg:

  intro    scene 1: title card, real dashboard capture with captions, architecture card
  mobile   scene 2: the real Android recording in a device frame + live magnified views
  outro    scene 7: split screen (real captures) and end card with credits
  labels   section labels (PNG with alpha) used by the assembler

Usage: graphics.py intro|mobile|outro|labels
"""

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import timeline as T

ROOT = Path(__file__).resolve().parents[1]
ASSETS, REC, CLIPS = ROOT / "assets", ROOT / "recording", ROOT / "assets" / "clips"
W, H, FPS = 1920, 1080, 30
FONT_DIR = Path("/usr/share/fonts/truetype/lato")
NAVY, NAVY2, BLUE, SKY = (11, 31, 58), (19, 52, 94), (21, 101, 192), (144, 202, 249)
WHITE = (255, 255, 255)


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Lato-{weight}.ttf"), size)


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def fade(t: float, start: float, dur: float = 0.6) -> float:
    return ease((t - start) / dur)


def background() -> Image.Image:
    """Navy gradient with a soft light in the upper left."""
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    base = np.array(NAVY)[None, None, :] * (1 - y[..., None]) + np.array(NAVY2)[None, None, :] * y[..., None]
    glow = np.exp(-(((x - 0.22) ** 2) / 0.08 + ((y - 0.2) ** 2) / 0.12))[..., None] * np.array([30, 60, 110])
    img = np.clip(base + glow, 0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGB")


def rounded(img: Image.Image, r: int) -> Image.Image:
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, img.size[0] - 1, img.size[1] - 1], r, fill=255)
    out = img.convert("RGBA")
    out.putalpha(m)
    return out


def shadow(size: tuple[int, int], r: int, blur: int = 28, alpha: int = 140) -> Image.Image:
    pad = blur * 3
    s = Image.new("RGBA", (size[0] + 2 * pad, size[1] + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle([pad, pad + 12, pad + size[0], pad + size[1] + 12], r, fill=(0, 0, 0, alpha))
    return s.filter(ImageFilter.GaussianBlur(blur))


def paste_alpha(dst: Image.Image, src: Image.Image, xy: tuple[int, int], a: float = 1.0) -> None:
    if a <= 0:
        return
    if a < 1:
        src = src.copy()
        src.putalpha(src.getchannel("A").point(lambda v: int(v * a)))
    dst.alpha_composite(src, xy)


def text(d: ImageDraw.ImageDraw, xy, s, f, fill=WHITE, anchor="la", a: float = 1.0):
    if a <= 0:
        return
    c = fill if len(fill) == 4 else (*fill, int(255 * a))
    d.text(xy, s, font=f, fill=c, anchor=anchor)


def pin_icon(size: int) -> Image.Image:
    """Location pin with a clock face: the visual mark of the title cards."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, r = size / 2, size * 0.36
    d.ellipse([cx - r, size * 0.06, cx + r, size * 0.06 + 2 * r], fill=(*BLUE, 255))
    d.polygon([(cx - r * 0.72, size * 0.06 + r * 1.55), (cx + r * 0.72, size * 0.06 + r * 1.55), (cx, size * 0.97)], fill=(*BLUE, 255))
    cr = r * 0.62
    cy = size * 0.06 + r
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=WHITE)
    lw = max(3, size // 40)
    d.line([cx, cy, cx, cy - cr * 0.7], fill=(*BLUE, 255), width=lw)
    d.line([cx, cy, cx + cr * 0.5, cy + cr * 0.15], fill=(*BLUE, 255), width=lw)
    return im


class Writer:
    def __init__(self, path: Path, seconds: float):
        CLIPS.mkdir(parents=True, exist_ok=True)
        self.n = int(round(seconds * FPS))
        self.p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "14",
             "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)

    def write(self, img: Image.Image) -> None:
        self.p.stdin.write(img.convert("RGB").tobytes())

    def close(self) -> None:
        self.p.stdin.close()
        self.p.wait()


# ----------------------------------------------------------------------------- intro
def render_intro() -> None:
    st = T.starts()
    end_i1 = st["i2"]
    end_dash = st["i4"]
    total = st["m1"]
    bg = background().convert("RGBA")
    pin = pin_icon(150)
    dash = Image.open(ASSETS / "still_dashboard.png").convert("RGB")
    f_title, f_sub, f_co = font("Bold", 92), font("Light", 40), font("Bold", 46)
    f_cap_t, f_cap = font("Bold", 40), font("Regular", 30)
    panels = [
        ("Application Android", ["Connexion matricule + PIN", "Pointage GPS entrée / sortie", "Historique et planning", "Mode hors ligne"]),
        ("Plateforme web RH", ["Tableau de bord en temps réel", "Employés, sites, plannings", "Anomalies et corrections", "Rapports et exports"]),
        ("Moteur de calcul", ["Retards et départs anticipés", "Heures supplémentaires", "Clôture automatique", "Postes de nuit"]),
    ]
    w = Writer(CLIPS / "scene1.mp4", total)
    for i in range(w.n):
        t = i / FPS
        if t < end_i1:  # title card
            fr = bg.copy()
            d = ImageDraw.Draw(fr)
            a1, a2, a3 = fade(t, 0.3, 0.9), fade(t, 1.0, 0.9), fade(t, 1.8, 0.9)
            paste_alpha(fr, pin, (W // 2 - 75, 190 - int(20 * (1 - a1))), a1)
            text(d, (W / 2, 470), "Pointage & Présence", f_title, anchor="mm", a=a1)
            text(d, (W / 2, 560), "Système multi-sites de suivi des présences avec pointage GPS", f_sub, fill=SKY, anchor="mm", a=a2)
            d.line([W / 2 - 140, 640, W / 2 + 140, 640], fill=(*SKY, int(160 * a3)), width=2)
            text(d, (W / 2, 700), "H-B PREMIUM COPRO", f_co, anchor="mm", a=a3)
            out = fr
            if t > end_i1 - 0.5:  # cross-fade into the dashboard
                k = ease((t - (end_i1 - 0.5)) / 0.5)
                out = Image.blend(fr.convert("RGB"), dash, k).convert("RGBA")
        elif t < end_dash:  # real dashboard, slow zoom, captions
            u = (t - end_i1) / (end_dash - end_i1)
            z = 1.0 + 0.10 * ease(u)
            cw, ch = int(W / z), int(H / z)
            x0, y0 = int((W - cw) * 0.62), int((H - ch) * 0.35)
            out = dash.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS).convert("RGBA")
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rectangle([0, H - 250, W, H], fill=(11, 31, 58, 200))
            out.alpha_composite(ov)
            d = ImageDraw.Draw(out)
            tl = t - end_i1
            if t < st["i3"]:
                a = fade(tl, 0.2) * (1 - fade(t, st["i3"] - 0.4, 0.4))
                text(d, (120, H - 215), "Le défi", f_cap_t, fill=SKY, a=a)
                text(d, (120, H - 160), "Suivre de manière fiable les présences de collaborateurs répartis sur plusieurs sites.", f_cap, a=a)
            else:
                a = fade(t, st["i3"]) * (1 - fade(t, end_dash - 0.5, 0.5))
                text(d, (120, H - 215), "La solution", f_cap_t, fill=SKY, a=a)
                text(d, (120, H - 160), "Pointage géolocalisé  ·  données centralisées  ·  calcul automatique des temps", f_cap, a=a)
        else:  # architecture card
            tl = t - end_dash
            fr = bg.copy()
            d = ImageDraw.Draw(fr)
            text(d, (W / 2, 150), "Trois briques, une seule solution", font("Bold", 56), anchor="mm", a=fade(tl, 0.1))
            pw, ph, gap = 520, 520, 60
            x = (W - 3 * pw - 2 * gap) // 2
            for k, (title, items) in enumerate(panels):
                a = fade(tl, 0.6 + k * 1.6, 0.7)
                if a <= 0:
                    x += pw + gap
                    continue
                card = Image.new("RGBA", (pw, ph), (255, 255, 255, 0))
                cd = ImageDraw.Draw(card)
                cd.rounded_rectangle([0, 0, pw - 1, ph - 1], 28, fill=(255, 255, 255, 245))
                cd.rounded_rectangle([0, 0, pw - 1, 110], 28, fill=(*BLUE, 255))
                cd.rectangle([0, 80, pw - 1, 110], fill=(*BLUE, 255))
                cd.text((pw / 2, 56), title, font=font("Bold", 38), fill=WHITE, anchor="mm")
                for j, it in enumerate(items):
                    yy = 170 + j * 82
                    cd.ellipse([46, yy - 9, 64, yy + 9], fill=(*BLUE, 255))
                    cd.text((84, yy), it, font=font("Regular", 31), fill=(30, 40, 55), anchor="lm")
                y = 280 + int(30 * (1 - a))
                paste_alpha(fr, shadow((pw, ph), 28), (x - 84, y - 84), a * 0.8)
                paste_alpha(fr, card, (x, y), a)
                x += pw + gap
            out = fr
            if t > total - 0.4:
                out = Image.blend(out.convert("RGB"), Image.new("RGB", (W, H)), ease((t - (total - 0.4)) / 0.4)).convert("RGBA")
        if t < 0.6:
            out = Image.blend(Image.new("RGB", (W, H)), out.convert("RGB"), ease(t / 0.6))
        w.write(out)
    w.close()


# ----------------------------------------------------------------------------- mobile
MOBILE_CAPTIONS = {
    "m1": ("Ouverture de l'application", "Application Android « Pointage »"),
    "m2": ("Connexion", "Matricule et code PIN personnel"),
    "m3": ("Protection des données", "Information claire à la première connexion"),
    "m4": ("Autorisation de localisation", "Position lue uniquement au moment du pointage"),
    "m5": ("Écran d'accueil", "Site du jour, zone de 100 m, planning prévu"),
    "m6": ("Pointage de l'entrée", "Position envoyée au serveur, qui contrôle la distance"),
    "m7": ("Entrée enregistrée", "Réponse réelle du serveur · statut « Présent »"),
    "m8": ("Historique et planning", "Pointages des 7 derniers jours · horaires à venir"),
    "m9": ("Pointage de la sortie", "Sortie enregistrée · statut « Sorti »"),
}
STATUS, CARD, LOWER, SNACK = (0, 430, 1080, 640), (0, 430, 1080, 1360), (0, 1360, 1080, 2080), (0, 1870, 1080, 2060)


def zooms_for(bid: str, tb: float, fr_events: dict) -> list[tuple[int, int, int, int]]:
    """Native-resolution regions magnified on the right, for beat `bid` at time tb in it."""
    if bid == "m2" and tb > 2.0:
        return [(0, 545, 1080, 1290)]
    if bid == "m3":
        return [(0, 70, 1080, 1290)]
    if bid == "m5" and tb > 2.2:
        return [CARD]
    if bid == "m6":  # locating…, then the server's answer (snackbar) at about +6 s
        return [CARD] if tb < 1.0 else ([STATUS, LOWER] if tb < 6.0 else [STATUS, SNACK])
    if bid == "m7":
        return [CARD]
    if bid == "m8":
        return [(0, 120, 1080, 1250)]
    if bid == "m9":
        return [STATUS, SNACK] if tb > fr_events["sorti_at"] else [STATUS, LOWER]
    return []


def render_mobile() -> None:
    ev = json.loads((REC / "mobile_events.json").read_text())
    beats = T.scene_beats(2)
    total = sum(s for _, s in beats)
    # Alignment: the app drawer opened (logged at +0.65 s after the scene t0) at 4.333 s in
    # the raw video. Beat m1 was shortened by 1 s in the final timeline (6 s instead of 7 s),
    # so the footage starts 1 s after the recorded t0.
    t0_video = 4.333 - 0.65
    offset = t0_video + 1.0
    rec_beats = ev["beats"]
    final_start, t = {}, 0.0
    for b, s in beats:
        final_start[b] = t
        t += s
    taps = {e["event"]: e["t"] for e in ev["events"]}
    # time of the "Sorti" answer, relative to the start of m9 in the final timeline
    fr_events = {"sorti_at": (taps["tap_punch_out"] - 1.0 + 3.3) - final_start["m9"]}

    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{offset:.3f}", "-i", str(REC / "mobile_raw.mp4"),
                            "-t", f"{total:.3f}", "-vf", "fps=30", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    bg = background().convert("RGBA")
    ph_h = 1000
    ph_w = int(1080 * ph_h / 2400)
    bez = 14
    px, py = 250, (H - ph_h) // 2
    frame_shadow = shadow((ph_w + 2 * bez, ph_h + 2 * bez), 56, 30, 170)
    bezel = Image.new("RGBA", (ph_w + 2 * bez, ph_h + 2 * bez), (0, 0, 0, 0))
    ImageDraw.Draw(bezel).rounded_rectangle([0, 0, ph_w + 2 * bez - 1, ph_h + 2 * bez - 1], 56, fill=(14, 16, 20, 255),
                                            outline=(70, 76, 88, 255), width=3)
    base = bg.copy()
    base.alpha_composite(frame_shadow, (px - bez - 90, py - bez - 90))
    base.alpha_composite(bezel, (px - bez, py - bez))
    mask = Image.new("L", (ph_w, ph_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, ph_w - 1, ph_h - 1], 44, fill=255)
    f_t, f_s = font("Bold", 50), font("Regular", 30)
    panel_x, panel_w = 900, 900
    w = Writer(CLIPS / "scene2.mp4", total)
    prev_zoom = None
    zoom_since = 0.0
    for i in range(w.n):
        raw = dec.stdout.read(1080 * 2400 * 3)
        if len(raw) < 1080 * 2400 * 3:
            raw = last  # noqa: F821  (hold the last frame if the decoder ends early)
        last = raw
        src = Image.frombuffer("RGB", (1080, 2400), raw)
        t = i / FPS
        bid = next(b for b, s in reversed(beats) if t >= final_start[b])
        tb = t - final_start[bid]
        out = base.copy()
        phone = src.resize((ph_w, ph_h), Image.LANCZOS)
        out.paste(phone, (px, py), mask)
        d = ImageDraw.Draw(out)
        title, sub = MOBILE_CAPTIONS[bid]
        a = fade(tb, 0.0, 0.45)
        step = [b for b, _ in beats].index(bid) + 1
        text(d, (panel_x, 120), f"ÉTAPE {step} / {len(beats)}", font("Bold", 24), fill=SKY, a=a)
        text(d, (panel_x, 158), title, f_t, a=a)
        text(d, (panel_x, 228), sub, f_s, fill=(205, 222, 245), a=a)
        zones = zooms_for(bid, tb, fr_events)
        key = tuple(zones)
        if key != prev_zoom:
            prev_zoom, zoom_since = key, t
        za = fade(t - zoom_since, 0.0, 0.4)
        y = 300
        for z in zones:
            crop = src.crop(z)
            zw = panel_w
            zh = int(crop.size[1] * zw / crop.size[0])
            maxh = (H - 60 - 300) // max(1, len(zones)) - 24
            if zh > maxh:
                zh = maxh
                zw = int(crop.size[0] * zh / crop.size[1])
            card = rounded(crop.resize((zw, zh), Image.LANCZOS), 22)
            zx = panel_x + (panel_w - zw) // 2
            paste_alpha(out, shadow((zw, zh), 22, 22, 120), (zx - 66, y - 66), za)
            paste_alpha(out, card, (zx, y), za)
            y += zh + 24
        if t < 0.4:
            out = Image.blend(Image.new("RGB", (W, H)), out.convert("RGB"), ease(t / 0.4)).convert("RGBA")
        if t > total - 0.4:
            out = Image.blend(out.convert("RGB"), Image.new("RGB", (W, H)), ease((t - (total - 0.4)) / 0.4)).convert("RGBA")
        w.write(out)
    dec.stdout.close()
    dec.wait()
    w.close()


# ----------------------------------------------------------------------------- outro
def render_outro() -> None:
    st = T.starts()
    s7 = st["c1"]
    split_len = st["c3"] - s7
    total = T.TOTAL - s7
    bg = background().convert("RGBA")
    dash = Image.open(ASSETS / "still_dashboard.png").convert("RGB")
    mob = Image.open(ASSETS / "still_mobile_sorti.png").convert("RGB")
    pin = pin_icon(130)
    # left: phone; right: browser card
    ph_h = 740
    ph_w = int(1080 * ph_h / 2400)
    phone = rounded(mob.resize((ph_w, ph_h), Image.LANCZOS), 36)
    bez = Image.new("RGBA", (ph_w + 24, ph_h + 24), (0, 0, 0, 0))
    ImageDraw.Draw(bez).rounded_rectangle([0, 0, ph_w + 23, ph_h + 23], 46, fill=(14, 16, 20, 255), outline=(70, 76, 88, 255), width=3)
    bw = 1180
    bh = int(bw * 1080 / 1920)
    browser = Image.new("RGBA", (bw, bh + 44), (0, 0, 0, 0))
    bd = ImageDraw.Draw(browser)
    bd.rounded_rectangle([0, 0, bw - 1, bh + 43], 20, fill=(235, 238, 243, 255))
    for k, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]):
        bd.ellipse([22 + k * 26, 15, 36 + k * 26, 29], fill=c)
    browser.paste(dash.resize((bw, bh), Image.LANCZOS), (0, 44))
    browser = rounded(browser.convert("RGB"), 20)
    f_end_t, f_end_c, f_tag = font("Bold", 88), font("Bold", 46), font("Light", 40)
    f_cred = font("Regular", 22)
    w = Writer(CLIPS / "scene7.mp4", total)
    for i in range(w.n):
        t = i / FPS
        fr = bg.copy()
        d = ImageDraw.Draw(fr)
        if t < split_len:
            a = fade(t, 0.1, 0.7)
            text(d, (W / 2, 90), "Du terrain jusqu'au rapport : une chaîne complète", font("Bold", 48), anchor="mm", a=a)
            z = 1.0 + 0.03 * ease(t / split_len)
            yb = 215
            x_ph = 170
            paste_alpha(fr, shadow((ph_w + 24, ph_h + 24), 46), (x_ph - 84, yb - 84), a)
            paste_alpha(fr, bez, (x_ph, yb), a)
            paste_alpha(fr, phone, (x_ph + 12, yb + 12), a)
            b2 = browser.resize((int(bw * z), int((bh + 44) * z)), Image.LANCZOS)
            xb = 590 + int((bw - b2.size[0]) / 2)
            ab = fade(t, 0.8, 0.8)
            paste_alpha(fr, shadow(b2.size, 20), (xb - 84, 215 - 84), ab)
            paste_alpha(fr, b2, (xb, 215), ab)
            text(d, (x_ph + (ph_w + 24) / 2, yb - 30), "Application mobile", font("Bold", 28), fill=SKY, anchor="mm", a=a)
            text(d, (590 + bw / 2, 215 - 30), "Plateforme web RH", font("Bold", 28), fill=SKY, anchor="mm", a=ab)
            if t > split_len - 0.6:
                k = ease((t - (split_len - 0.6)) / 0.6)
                fr = Image.blend(fr.convert("RGB"), bg.convert("RGB"), k).convert("RGBA")
        else:
            tl = t - split_len
            a1, a2, a3, a4 = fade(tl, 0.0, 0.8), fade(tl, 0.5, 0.8), fade(tl, 1.4, 0.8), fade(tl, 2.6, 0.8)
            paste_alpha(fr, pin, (W // 2 - 65, 170), a1)
            text(d, (W / 2, 430), "Pointage & Présence", f_end_t, anchor="mm", a=a1)
            text(d, (W / 2, 525), "H-B PREMIUM COPRO", f_end_c, fill=SKY, anchor="mm", a=a2)
            text(d, (W / 2, 640), "Une gestion intelligente, centralisée et géolocalisée des présences.", f_tag, anchor="mm", a=a3)
            d.line([W / 2 - 300, 760, W / 2 + 300, 760], fill=(*SKY, int(120 * a4)), width=1)
            credits = [
                "Démonstration enregistrée sur l'application réelle (Android, plateforme web, API et moteur de calcul).",
                "Personnes, sites et pointages : données de démonstration fictives.  Voix de synthèse et musique générées localement.",
            ]
            for k, line in enumerate(credits):
                text(d, (W / 2, 800 + k * 36), line, f_cred, fill=(185, 205, 230), anchor="mm", a=a4)
        out = fr
        if t < 0.4:
            out = Image.blend(Image.new("RGB", (W, H)), out.convert("RGB"), ease(t / 0.4)).convert("RGBA")
        if t > total - 1.5:
            out = Image.blend(out.convert("RGB"), Image.new("RGB", (W, H)), ease((t - (total - 1.5)) / 1.5)).convert("RGBA")
        w.write(out)
    w.close()


# ----------------------------------------------------------------------------- labels
def render_labels() -> None:
    (ASSETS / "labels").mkdir(parents=True, exist_ok=True)
    f = font("Bold", 26)
    for sc, label in T.SCENES.items():
        s = f"{sc:02d}  ·  {label}"
        tw = int(f.getlength(s))
        im = Image.new("RGBA", (tw + 64, 54), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, tw + 63, 53], 27, fill=(255, 255, 255, 235))
        d.rounded_rectangle([10, 15, 34, 39], 12, fill=(*BLUE, 255))
        d.text((44, 27), s, font=f, fill=(*NAVY, 255), anchor="lm")
        im.save(ASSETS / "labels" / f"scene{sc}.png")


if __name__ == "__main__":
    {"intro": render_intro, "mobile": render_mobile, "outro": render_outro, "labels": render_labels}[sys.argv[1]]()
