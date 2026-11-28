"""Clean captures (no cursor) of the real web app for the intro and conclusion."""
import json, os, shutil, subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
env = dict(os.environ, DISPLAY=":99", LANG="fr_FR.UTF-8", LANGUAGE="fr", XDG_SESSION_TYPE="x11"); env.pop("WAYLAND_DISPLAY", None)
prof = Path.home() / ".cache/pointage-video/chrome-stills"; shutil.rmtree(prof, ignore_errors=True)
(prof / "Default").mkdir(parents=True)
(prof / "Default/Preferences").write_text(json.dumps({"credentials_enable_service": False, "profile": {"password_manager_enabled": False}}))
def grab(name):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "0", "-video_size", "1920x1080",
                    "-i", ":99", "-frames:v", "1", str(ROOT / "assets" / name)], check=True)
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(prof), headless=False, env=env, no_viewport=True, locale="fr-FR",
        timezone_id="Africa/Casablanca", args=["--ozone-platform=x11", "--lang=fr-FR", "--kiosk", "--window-size=1745,982",
        "--force-device-scale-factor=1.1", "--no-first-run", "--hide-scrollbars", "--password-store=basic"],
        ignore_default_args=["--enable-automation"])
    pg = ctx.pages[0]
    pg.goto("http://localhost:5173/login")
    pg.get_by_label("E-mail").fill("rh@hb.example"); pg.get_by_label("Mot de passe").fill(os.environ.get("SEED_PASSWORD", "ChangeMe123!"))
    pg.get_by_role("button", name="Se connecter").click(); pg.wait_for_load_state("networkidle"); time.sleep(2.5)
    pg.mouse.move(1740, 978); time.sleep(0.5)
    grab("still_dashboard.png")
    ctx.close()
print("ok")
