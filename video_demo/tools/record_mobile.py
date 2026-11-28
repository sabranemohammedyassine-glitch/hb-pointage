"""Scene 2: records the real Android app on the demo emulator (adb screenrecord).

Follows the beat slots of timeline.py (m1…m9). Every punch is a real request to the
local API; the script never retries a punch. Writes recording/mobile_raw.mp4 and
recording/mobile_events.json (event times relative to the start of beat m1, plus the
texts read on screen after each punch).
"""

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import timeline as T
from droid import ADB, find, key, nodes, sh, tap, type_text

OUT = Path(__file__).resolve().parents[1] / "recording"
PKG = "ma.hbpremium.pointage"
SIEGE = ("-6.841650", "34.020882")  # lng, lat of Siège Rabat (inside the 100 m zone)
SYNC = (540, 1000)  # harmless tap on the wallpaper, used to align the video

beats = T.scene_beats(2)
start = {}
t = 0.0
for bid, slot in beats:
    start[bid] = t
    t += slot
TOTAL = t
events: list[dict] = []
T0 = 0.0


def at(bid: str, offset: float) -> None:
    """Waits until `offset` seconds into beat `bid`."""
    target = T0 + start[bid] + offset
    while time.time() < target:
        time.sleep(0.01)


def log(what: str, **kw) -> None:
    events.append({"t": round(time.time() - T0, 2), "event": what, **kw})
    print(f"{time.time() - T0:6.2f}  {what} {kw if kw else ''}", flush=True)


def type_slow(text: str, gap: float = 0.12) -> None:
    for c in text:
        type_text(c)
        time.sleep(gap)


def screen_texts() -> list[str]:
    return [n.get("text") for n in nodes() if n.get("text")]


def main() -> None:
    global T0
    OUT.mkdir(exist_ok=True)
    sh("pm", "clear", PKG)
    key(3)
    subprocess.run(ADB + ["emu", "geo", "fix", *SIEGE], capture_output=True)
    time.sleep(2)
    sh("rm", "-f", "/sdcard/scene2.mp4")
    rec = subprocess.Popen(ADB + ["shell", "screenrecord", "--bit-rate", "16000000",
                                  "--time-limit", "180", "/sdcard/scene2.mp4"])
    time.sleep(2.0)
    tap(*SYNC)
    t_sync = time.time()
    T0 = t_sync + 1.5
    events.append({"t": round(t_sync - T0, 2), "event": "sync_tap", "xy": SYNC})

    # m1 — open the app from the launcher search
    at("m1", 0.6); key(284); log("open_app_drawer")
    at("m1", 1.6); type_slow("Point", 0.18); log("search_app")
    at("m1", 3.4); tap(157, 484); log("tap_app_icon")

    # m2 — login (PIN masked by the app)
    n = find("Identifiant", timeout=6)
    at("m2", 0.5); tap(n["cx"], n["cy"]); log("tap_matricule")
    at("m2", 1.3); type_slow("EMP-001")
    pin = find("Code PIN", timeout=5)
    at("m2", 4.6); tap(pin["cx"], pin["cy"]); log("tap_pin")
    at("m2", 5.4); type_slow("123456", 0.18)
    at("m2", 7.6); key(111); log("hide_keyboard")
    btn = find("Se connecter", exact=True, timeout=5)
    at("m2", 8.8); tap(btn["cx"], btn["cy"]); log("tap_login")

    # m3 — privacy notice
    acc = find("J'ai lu et j'accepte", timeout=10)
    at("m3", 6.3); tap(acc["cx"], acc["cy"]); log("accept_consent")

    # m4 — location permission (app screen, then the Android dialog)
    allow = find("Autoriser", exact=True, timeout=8)
    at("m4", 2.4); tap(allow["cx"], allow["cy"]); log("tap_allow")
    dlg = find("Lorsque vous utilisez", timeout=8)
    at("m4", 5.4); tap(dlg["cx"], dlg["cy"]); log("grant_while_in_use")
    later = find("Plus tard", exact=True, timeout=8)  # automatic exit ("Toujours"): later
    at("m4", 7.8); tap(later["cx"], later["cy"]); log("auto_exit_later")

    # m5 — notifications: later, then the home screen
    later = find("Plus tard", exact=True, timeout=8)
    at("m5", 0.6); tap(later["cx"], later["cy"]); log("notifications_later")
    find("Pointer l'entrée", timeout=10)
    log("home_visible", texts=screen_texts())

    # m6 — real punch IN
    subprocess.run(ADB + ["emu", "geo", "fix", *SIEGE], capture_output=True)
    btn_in = find("Pointer l'entrée", timeout=5)
    at("m6", 1.2); tap(btn_in["cx"], btn_in["cy"]); log("tap_punch_in")
    at("m7", 1.5); log("after_punch_in", texts=screen_texts())

    # m8 — history then planning
    hist = find("Historique", exact=True, timeout=5)
    at("m8", 0.4); tap(hist["cx"], hist["cy"]); log("tab_history")
    plan = find("Planning", exact=True, timeout=5)
    at("m8", 5.2); tap(plan["cx"], plan["cy"]); log("tab_planning")

    # m9 — back home, real punch OUT
    home = find("Accueil", exact=True, timeout=5)
    at("m9", 0.2); tap(home["cx"], home["cy"]); log("tab_home")
    btn_out = find("Pointer la sortie", timeout=5)
    at("m9", 1.6); tap(btn_out["cx"], btn_out["cy"]); log("tap_punch_out")
    at("m9", 5.0); log("after_punch_out", texts=screen_texts())

    at("m9", beats[-1][1] + 1.5)
    sh("pkill", "-INT", "screenrecord")
    rec.wait(timeout=20)
    time.sleep(2)
    subprocess.run(ADB + ["pull", "/sdcard/scene2.mp4", str(OUT / "mobile_raw.mp4")], check=True)
    (OUT / "mobile_events.json").write_text(json.dumps(
        {"beats": start, "total": TOTAL, "events": events}, ensure_ascii=False, indent=1))
    print("saved", OUT / "mobile_raw.mp4")


if __name__ == "__main__":
    main()
