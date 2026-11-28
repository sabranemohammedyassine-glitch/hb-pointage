"""Generates the French narration, one WAV per beat, with the local Piper voice
fr_FR-siwis-medium (nothing is sent to an online service). Prints the fit per slot."""
import json, subprocess, sys, wave
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import timeline as T

VOICE = Path.home() / ".cache/pointage-video/voices/fr_FR-siwis-medium.onnx"
OUT = Path(__file__).resolve().parents[1] / "assets/voice"
PIPER = sys.argv[1]  # path to the piper executable
LENGTH_SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
only = set(sys.argv[3:])

durations = {}
for bid, scene, slot, text in T.BEATS:
    wav = OUT / f"{bid}.wav"
    if not only or bid in only:
        subprocess.run([PIPER, "-m", str(VOICE), "-f", str(wav), "--length-scale", str(LENGTH_SCALE),
                        "--sentence-silence", "0.25"], input=T.tts_text(text), text=True,
                       check=True, capture_output=True)
    with wave.open(str(wav)) as w:
        d = w.getnframes() / w.getframerate()
    durations[bid] = round(d, 2)
    room = slot - T.LEAD - d
    print(f"{bid:4} slot {slot:5.1f}  voice {d:5.2f}  room {room:5.2f} {'<-- TOO LONG' if room < 0.4 else ''}")
(OUT / "durations.json").write_text(json.dumps(durations, indent=1))
