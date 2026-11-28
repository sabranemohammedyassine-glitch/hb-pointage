"""Scenes 3–6: records the real web platform (Chromium kiosk on Xvfb :99, captured by
ffmpeg x11grab at 30 fps). Each scene is one continuous take that follows the beat slots
of timeline.py. A magenta flash marks the start of beat 1 of the scene (used to align).

Usage:  record_web.py <scene> [--rehearse]
  --rehearse : no video; a screenshot at the end of every beat; the HR correction is not
               saved (the only write of these scenes).
The password is typed into a masked field and never appears on screen.
"""

import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
import timeline as T

VOICE = json.loads((Path(__file__).resolve().parents[1] / "assets/voice/durations.json").read_text())

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "recording"
URL = "http://localhost:5173"
EMAIL = "rh@hb.example"
PASSWORD = os.environ.get("SEED_PASSWORD", "ChangeMe123!")
DISPLAY = ":99"

CURSOR_JS = r"""
(() => {
  if (window.__demoCursor) return; window.__demoCursor = true;
  const make = () => {
    const c = document.createElement('div');
    c.innerHTML = '<svg width="30" height="30" viewBox="0 0 28 28"><path d="M4 2 L4 22 L9.5 17 L13 25 L16.5 23.5 L13 15.8 L20.5 15.8 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0', top:'0', width:'30px', height:'30px',
      zIndex:'2147483647', pointerEvents:'none', transform:'translate(-4px,-2px)',
      filter:'drop-shadow(0 1px 2px rgba(0,0,0,.35))'});
    document.documentElement.appendChild(c);
    let p = [873, 492];
    try { p = JSON.parse(sessionStorage.getItem('__cp') || '[873,492]'); } catch (e) {}
    c.style.left = p[0] + 'px'; c.style.top = p[1] + 'px';
    document.addEventListener('mousemove', e => {
      c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px';
      try { sessionStorage.setItem('__cp', JSON.stringify([e.clientX, e.clientY])); } catch (err) {}
    }, true);
    document.addEventListener('mousedown', e => {
      const r = document.createElement('div');
      Object.assign(r.style, {position:'fixed', left:(e.clientX-18)+'px', top:(e.clientY-18)+'px',
        width:'36px', height:'36px', borderRadius:'50%', border:'3px solid rgba(21,101,192,.85)',
        background:'rgba(21,101,192,.18)', zIndex:'2147483646', pointerEvents:'none',
        transition:'transform .45s ease-out, opacity .45s ease-out'});
      document.documentElement.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.9)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 520);
    }, true);
  };
  if (document.documentElement) make(); else document.addEventListener('DOMContentLoaded', make);
})();
"""


class Director:
    def __init__(self, page: Page, scene: int, rehearse: bool, shots: Path):
        self.page, self.scene, self.rehearse, self.shots = page, scene, rehearse, shots
        self.pos = (873.0, 492.0)
        self.start, t = {}, 0.0
        for bid, slot in T.scene_beats(scene):
            self.start[bid] = t
            t += slot
        self.total = t
        self.t0 = 0.0
        self.events: list[dict] = []

    # --- timing
    def begin(self) -> None:
        self.t0 = time.time()

    def now(self) -> float:
        return time.time() - self.t0

    def at(self, bid: str, offset: float) -> None:
        target = self.t0 + self.start[bid] + offset
        while time.time() < target:
            time.sleep(0.005)

    def end_beat(self, bid: str) -> None:
        """Screenshot in rehearsal; only the last beat of a scene waits for its slot end
        (the next beat's at() does the waiting, which allows pre-rolls)."""
        if self.rehearse:
            self.page.screenshot(path=str(self.shots / f"s{self.scene}_{bid}.png"))
        beats = T.scene_beats(self.scene)
        if bid == beats[-1][0]:
            nxt = self.start[bid] + beats[-1][1]
            while self.now() < nxt:
                time.sleep(0.005)

    def preroll(self, bid: str, cap: float = 3.0) -> float:
        """Negative offset into `bid`: starts once the previous beat's voice has ended."""
        ids = [b for b, _ in T.scene_beats(self.scene)]
        prev = ids[ids.index(bid) - 1]
        free = dict(T.scene_beats(self.scene))[prev] - T.LEAD - VOICE.get(prev, 99) - 0.25
        return -max(0.0, min(cap, free))

    def log(self, what: str, **kw) -> None:
        self.events.append({"t": round(self.now(), 2), "event": what, **kw})
        print(f"{self.now():6.2f} {what} {kw if kw else ''}", flush=True)

    # --- mouse
    def move(self, x: float, y: float, dur: float = 0.7) -> None:
        x0, y0 = self.pos
        n = max(2, int(dur * 60))
        for i in range(1, n + 1):
            k = i / n
            e = 0.5 - 0.5 * math.cos(math.pi * k)  # ease in-out
            self.page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e)
            time.sleep(dur / n)
        self.pos = (x, y)

    def move_to(self, loc, dur: float = 0.7, dx: float = 0.5, dy: float = 0.5) -> None:
        loc.scroll_into_view_if_needed(timeout=5000)
        b = loc.bounding_box(timeout=8000)
        self.move(b["x"] + b["width"] * dx, b["y"] + b["height"] * dy, dur)

    def click(self, loc, dur: float = 0.7, dx: float = 0.5, dy: float = 0.5) -> None:
        self.move_to(loc, dur, dx, dy)
        time.sleep(0.12)
        self.page.mouse.down()
        time.sleep(0.08)
        self.page.mouse.up()

    def type(self, text: str, delay: int = 65) -> None:
        self.page.keyboard.type(text, delay=delay)

    def wheel(self, dy: float, steps: int = 12, dur: float = 0.8) -> None:
        for _ in range(steps):
            self.page.mouse.wheel(0, dy / steps)
            time.sleep(dur / steps)

    def flash(self) -> None:
        """Magenta full-screen flash for 0.3 s: its end is t = 0 of the scene."""
        self.page.evaluate("""() => { const f = document.createElement('div'); f.id='__flash';
            Object.assign(f.style,{position:'fixed',inset:'0',background:'#ff00ff',zIndex:'2147483647'});
            document.documentElement.appendChild(f); }""")
        time.sleep(0.3)
        self.page.evaluate("() => document.getElementById('__flash').remove()")


# ------------------------------------------------------------------ helpers on the app
def nav(d: Director, label: str) -> None:
    d.click(d.page.locator("nav, .MuiDrawer-root").get_by_text(label, exact=True).first)
    d.page.wait_for_load_state("networkidle")


def set_dates(d: Director, day1: str, day2: str) -> None:
    """day = YYYY-MM-DD; clicks each date field then sets it, waits for the new rows."""
    for label, val in (("Du", day1), ("Au", day2)):
        f = d.page.get_by_label(label, exact=True).first
        d.click(f, 0.35, dx=0.3)
        f.fill(val)
        time.sleep(0.15)
    y, m, dd = day2.split("-")
    d.page.locator('[role="row"]').filter(has_text=f"{dd}/{m}/{y}").first.wait_for(timeout=8000)
    time.sleep(0.3)


def row(d: Director, text: str):
    return d.page.locator('[role="row"]').filter(has_text=text).first


def close_drawer(d: Director) -> None:
    if d.page.locator(".MuiDrawer-paperAnchorRight").count():
        d.page.keyboard.press("Escape")
        d.page.locator(".MuiDrawer-paperAnchorRight").wait_for(state="detached", timeout=4000)


def pick(d: Director, combobox_name: str, typed: str, option: str) -> None:
    c = d.page.get_by_role("combobox", name=combobox_name).first
    d.click(c, 0.6)
    time.sleep(0.2)
    d.type(typed, 70)
    time.sleep(0.5)
    d.click(d.page.get_by_role("option", name=option).first, 0.45)
    d.page.wait_for_load_state("networkidle")
    time.sleep(0.4)


# ------------------------------------------------------------------ scenes
def scene3(d: Director) -> None:
    p = d.page
    d.at("w1", 0.8); d.click(p.get_by_label("E-mail"), 0.9); d.log("click_email")
    d.type(EMAIL)
    d.at("w1", 4.6); d.click(p.get_by_label("Mot de passe"), 0.6); d.log("click_password")
    d.type(PASSWORD, 80)
    d.at("w1", 8.2); d.click(p.get_by_role("button", name="Se connecter"), 0.6); d.log("login")
    p.wait_for_load_state("networkidle")
    d.end_beat("w1")

    # w2 — today's tiles
    tiles = ["Attendus", "Présents", "Sortis", "En retard", "Absents", "Pas encore arrivés", "En anomalie"]
    d.at("w2", 0.8)
    for i, name in enumerate(tiles):
        d.move_to(p.get_by_text(name, exact=True).first, 0.9, dy=-0.6)
        d.at("w2", 2.0 + i * 2.3)
    d.log("tiles", texts=p.locator("main").inner_text()[:600])
    d.end_beat("w2")

    # w3 — anomalies to process
    d.move_to(p.get_by_text("Journées en anomalie à traiter"), 0.8)
    for k in range(4):
        d.move(d.pos[0] + 40, d.pos[1] + 75, 0.9); time.sleep(0.6)
    d.end_beat("w3")

    # w4 — period totals and chart
    d.move_to(p.get_by_text("Totaux de la période").first, 0.9)
    d.at("w4", 1.8); d.move_to(p.get_by_text("Heures normales").first, 0.7)
    d.at("w4", 3.4); d.move_to(p.get_by_text("HS en attente de validation").first, 0.7)
    d.at("w4", 5.0); d.move_to(p.get_by_text("Retards", exact=True).first, 0.7)
    d.at("w4", 6.4); d.move_to(p.get_by_text("Départs anticipés").first, 0.7)
    d.at("w4", 8.0); d.wheel(520, 14, 1.2)
    d.at("w4", 10.0); d.move(1300, 620, 0.9)
    d.end_beat("w4")

    # w5 — site filter
    d.wheel(-800, 12, 0.9)
    d.at("w5", 1.2)
    site = p.get_by_label("Site", exact=True).first
    d.click(site, 0.7); d.log("open_site_filter")
    d.at("w5", 2.6); d.click(p.get_by_role("option", name="Siège Rabat"), 0.6); d.log("site_siege")
    d.at("w5", 6.6); d.click(site, 0.7)
    d.at("w5", 7.8); d.click(p.get_by_role("option", name="Chantier Salé"), 0.6); d.log("site_sale")
    d.at("w5", 10.5); d.move_to(p.get_by_text("Totaux de la période").first, 0.8)
    d.end_beat("w5")


def scene4(d: Director) -> None:
    p = d.page
    d.at("w6", 0.3); nav(d, "Employés"); d.log("employees")
    d.at("w6", 3.0)
    for name in ("EMP-003", "EMP-001", "EMP-010"):
        d.move_to(row(d, name), 1.0, dx=0.35); time.sleep(1.2)
    d.end_beat("w6")

    d.at("w7", 0.2); d.click(row(d, "EMP-001"), 0.6, dx=0.25); d.log("employee_detail")
    d.at("w7", 3.6); d.click(p.get_by_role("tab", name="Affectations"), 0.6)
    d.at("w7", 6.8); d.click(p.get_by_role("tab", name="Accès mobile"), 0.6)
    d.end_beat("w7")

    d.at("w8", 0.2); nav(d, "Sites"); d.log("sites")
    d.at("w8", 1.8); d.click(row(d, "Siège Rabat").get_by_text("Détails"), 0.8); d.log("site_detail")
    d.at("w8", 4.2); d.move_to(p.locator(".leaflet-container").first, 0.9)
    d.at("w8", 6.4); d.move_to(p.get_by_label("Rayon autorisé (m)"), 0.8)
    d.at("w8", 8.2); d.move_to(p.get_by_label("Pointage hors zone"), 0.8)
    d.at("w8", 10.2); d.click(p.get_by_role("button", name="Annuler"), 0.5)
    d.end_beat("w8")

    d.at("w9", 0.2); nav(d, "Plannings"); d.log("schedules")
    d.at("w9", 1.6); d.click(row(d, "Siège 08:30-16:30").get_by_text("Détails"), 0.8)
    d.at("w9", 4.0); d.move_to(p.get_by_text("Pause (min)").first, 0.8)
    d.at("w9", 5.6); d.move_to(p.get_by_text("Tolérance retard (min)").first, 0.8)
    d.at("w9", 7.2); d.move_to(p.get_by_text("Tolérance départ (min)").first, 0.8)
    d.end_beat("w9")

    d.at("w10", 0.2); d.click(p.get_by_role("tab", name="Aperçu"), 0.6); d.log("preview")
    d.at("w10", 1.6); pick(d, "Employé", "EMP-001", "EMP-001 — El Amrani Hassan")
    d.at("w10", 6.0); d.move(d.pos[0] + 250, d.pos[1] + 260, 1.2)
    d.end_beat("w10")


def scene5(d: Director) -> None:
    p = d.page
    d.at("w11", 0.3); nav(d, "Règles de calcul"); d.log("rules")
    d.at("w11", 2.4); d.move_to(p.get_by_text("en vigueur depuis", exact=False).first, 0.9, dx=0.2)
    d.at("w11", 4.6); d.move_to(p.get_by_label("Mode de calcul des HS").first, 0.8)
    d.at("w11", 6.4); d.wheel(620, 14, 1.4)
    d.at("w11", 9.0); d.wheel(620, 14, 1.4)
    d.end_beat("w11")

    d.at("w12", 0.2); nav(d, "Journées de présence"); d.log("attendance")
    d.at("w12", 2.6); set_dates(d, "2026-11-23", "2026-11-23"); d.log("day_23")
    d.end_beat("w12")

    d.at("w13", 0.2); d.click(row(d, "EMP-005"), 0.7, dx=0.3); d.log("normal_day")
    d.at("w13", 2.6); d.move_to(p.get_by_text("Valide").last, 0.7)
    d.end_beat("w13")

    drawer = p.locator(".MuiDrawer-paperAnchorRight")

    def open_case(bid: str, day: str | None, emp: str) -> None:
        close_drawer(d)
        if day:
            set_dates(d, day, day)
        d.click(row(d, emp), 0.5, dx=0.3)
        drawer.get_by_text("Entrée prévue").first.wait_for(timeout=6000)
        d.log("open", emp=emp, day=day)

    d.at("w14", d.preroll("w14")); open_case("w14", "2026-11-24", "EMP-009")
    drawer = p.locator(".MuiDrawer-paperAnchorRight")
    d.at("w14", 4.0); d.move_to(drawer.get_by_text("Entrée réelle").first, 0.8)
    d.at("w14", 6.0); d.move_to(drawer.get_by_text("Retard", exact=True).first, 0.8)
    d.at("w14", 9.5); d.move_to(drawer.get_by_text("Sortie réelle").first, 0.8)
    d.at("w14", 12.0); d.move_to(drawer.get_by_text("Pause", exact=True).first, 0.8)
    d.at("w14", 13.6); d.move_to(drawer.get_by_text("Net", exact=True).first, 0.8)
    d.at("w14", 15.2); d.move_to(drawer.get_by_text("Surplus", exact=True).first, 0.8)
    d.at("w14", 17.0); d.move_to(drawer.get_by_text("HS à valider").first, 0.8)
    d.end_beat("w14")

    d.at("w15", d.preroll("w15")); open_case("w15", None, "EMP-003")
    d.at("w15", 3.6); d.move_to(drawer.get_by_text("Sortie réelle").first, 0.8)
    d.at("w15", 5.6); d.move_to(drawer.get_by_text("Départ anticipé").first, 0.8)
    d.end_beat("w15")

    d.at("w16", d.preroll("w16")); open_case("w16", "2026-11-23", "EMP-002")
    d.at("w16", 4.2); d.move_to(drawer.get_by_text("Sortie manquante").first, 0.8)
    d.end_beat("w16")

    d.at("w17", d.preroll("w17")); open_case("w17", "2026-11-25", "EMP-007")
    d.at("w17", 4.2); d.move_to(drawer.get_by_text("Clôture auto").first, 0.8)
    d.at("w17", 6.6); d.move_to(drawer.get_by_text("Journée non clôturée").first, 0.8)
    d.end_beat("w17")

    d.at("w18", d.preroll("w18")); open_case("w18", "2026-11-26", "EMP-001")
    d.at("w18", 3.8); d.move_to(drawer.get_by_text("Hors zone").last, 0.7)
    d.end_beat("w18")

    d.at("w19", d.preroll("w19")); open_case("w19", None, "EMP-010")
    d.at("w19", 3.4); d.move_to(drawer.get_by_text("Entrée réelle").first, 0.6)
    d.at("w19", 4.8); d.move_to(drawer.get_by_text("Sortie réelle").first, 0.6)
    d.end_beat("w19")


def scene6(d: Director) -> None:
    p = d.page
    drawer = p.locator(".MuiDrawer-paperAnchorRight")
    # w20 — real HR correction of the forgotten exit (EMP-002, Monday 23/11)
    d.at("w20", 0.3); d.click(row(d, "EMP-002"), 0.8, dx=0.3); d.log("open_emp002")
    d.at("w20", 3.4); d.click(drawer.get_by_role("button", name="Corriger"), 0.7); d.log("correct")
    dlg = p.get_by_role("dialog")
    d.at("w20", 5.0); d.click(dlg.get_by_label("Motif (obligatoire)"), 0.7)
    d.type("Oubli de pointage, sortie confirmée par le chef d'agence", 38)
    d.at("w20", 9.6)
    if d.rehearse:
        d.move_to(dlg.get_by_role("button", name="Enregistrer"), 0.6)
        p.screenshot(path=str(d.shots / "s6_w20_dialog.png"))
        d.click(dlg.get_by_role("button", name="Annuler"), 0.4)
    else:
        d.click(dlg.get_by_role("button", name="Enregistrer"), 0.6); d.log("save_correction")
    p.wait_for_load_state("networkidle")
    d.at("w20", 11.2); d.move(1500, 420, 0.5); d.wheel(700, 10, 0.8)
    d.at("w20", 13.0)
    audit = drawer.get_by_text("Journal d'audit").first
    if audit.count():
        d.click(audit, 0.6)
    d.log("after_correction", texts=drawer.inner_text()[:900])
    d.end_beat("w20")

    d.at("w21", 0.1); close_drawer(d); nav(d, "Pointages bruts"); d.log("punches")
    d.at("w21", 2.4); d.move_to(row(d, "EMP-001"), 0.9, dx=0.6)
    d.at("w21", 4.6); d.click(p.get_by_role("button", name="Carte"), 0.8); d.log("map")
    d.at("w21", 7.0); d.move(900, 560, 1.0)
    d.end_beat("w21")

    d.at("w22", 0.1); nav(d, "Journées de présence")
    d.at("w22", 1.2); set_dates(d, "2026-11-23", "2026-11-27")
    d.at("w22", 3.4)
    d.click(p.get_by_label("Site", exact=True).first, 0.6)
    d.click(p.get_by_role("option", name="Agence Casablanca"), 0.5); d.log("filter_site")
    d.at("w22", 6.2); pick(d, "Employé", "EMP-002", "EMP-002 — Bennani Salma"); d.log("filter_emp")
    d.end_beat("w22")

    d.at("w23", 0.1); nav(d, "Exports"); d.log("exports")
    d.at("w23", 1.8); d.click(p.get_by_label("Mensuel", exact=False), 0.6)
    d.at("w23", 3.0); d.click(p.get_by_label("PDF", exact=True), 0.6)
    d.at("w23", 4.4)
    with p.expect_download(timeout=30000) as dl:
        d.click(p.get_by_role("button", name="Télécharger"), 0.6)
    pdf = OUT / "export_mensuel_novembre.pdf"
    dl.value.save_as(str(pdf)); d.log("downloaded", file=pdf.name)
    d.at("w23", 6.6)
    viewer = p.context.new_page()
    viewer.goto(pdf.as_uri()); d.log("pdf_open")
    d.viewer = viewer
    d.end_beat("w23")

    d.at("w24", 0.2)
    d.viewer.close()
    p.bring_to_front()
    nav(d, "Tableau de bord"); d.log("dashboard")
    d.at("w24", 3.0); d.move(1350, 700, 1.4)
    d.at("w24", 5.5); d.move(700, 640, 1.6)
    d.end_beat("w24")


SCENES = {3: scene3, 4: scene4, 5: scene5, 6: scene6}


def prepare(d: Director, scene: int) -> None:
    """Puts the app in the state where the scene starts (not recorded)."""
    p = d.page
    p.goto(URL + "/login")
    p.wait_for_load_state("networkidle")
    if scene == 3:
        return
    p.get_by_label("E-mail").fill(EMAIL)
    p.get_by_label("Mot de passe").fill(PASSWORD)
    p.get_by_role("button", name="Se connecter").click()
    p.wait_for_load_state("networkidle")
    time.sleep(1)
    if scene == 4:
        return  # starts on the dashboard
    if scene == 6:
        p.goto(URL + "/attendance")
        p.wait_for_load_state("networkidle")
        p.get_by_label("Du", exact=True).first.fill("2026-11-23")
        p.get_by_label("Au", exact=True).first.fill("2026-11-23")
        time.sleep(1.5)


def main() -> None:
    scene = int(sys.argv[1])
    rehearse = "--rehearse" in sys.argv
    shots = OUT / "rehearsal"
    shots.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, DISPLAY=DISPLAY, LANG="fr_FR.UTF-8", LANGUAGE="fr", XDG_SESSION_TYPE="x11")
    env.pop("WAYLAND_DISPLAY", None)
    profile = Path.home() / ".cache/pointage-video/chrome-profile"
    shutil.rmtree(profile, ignore_errors=True)
    # No "save password?" bubble: the password manager is off in this throw-away profile.
    (profile / "Default").mkdir(parents=True)
    (profile / "Default" / "Preferences").write_text(json.dumps({
        "credentials_enable_service": False,
        "profile": {"password_manager_enabled": False, "password_manager_leak_detection": False},
        "autofill": {"profile_enabled": False, "credit_card_enabled": False},
    }))
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(profile), headless=False, env=env, no_viewport=True, locale="fr-FR",
            timezone_id="Africa/Casablanca", accept_downloads=True,
            args=["--ozone-platform=x11", "--lang=fr-FR", "--kiosk", "--window-position=0,0",
                  "--window-size=1745,982", "--force-device-scale-factor=1.1",
                  "--disable-infobars", "--no-first-run", "--hide-crash-restore-bubble",
                  "--disable-session-crashed-bubble", "--noerrdialogs", "--hide-scrollbars",
                  "--disable-features=DownloadBubble,DownloadBubbleV2,PasswordManagerOnboarding,PasswordLeakDetection", "--password-store=basic"],
            ignore_default_args=["--enable-automation"])
        ctx.add_init_script(CURSOR_JS)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        d = Director(page, scene, rehearse, shots)
        prepare(d, scene)
        page.mouse.move(873, 492)
        time.sleep(1.0)
        rec = None
        video = OUT / f"web_scene{scene}_raw.mp4"
        if not rehearse:
            rec = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "0",
                 "-framerate", "30", "-video_size", "1920x1080", "-i", DISPLAY,
                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p",
                 str(video)], stdin=subprocess.PIPE)
            time.sleep(1.5)
        d.flash()
        d.begin()
        SCENES[scene](d)
        time.sleep(1.0)
        if rec:
            rec.communicate(b"q", timeout=30)
        (OUT / f"web_scene{scene}_events.json").write_text(json.dumps(
            {"beats": d.start, "total": d.total, "events": d.events}, ensure_ascii=False, indent=1))
        ctx.close()
    print("done", video if not rehearse else shots)


if __name__ == "__main__":
    main()
