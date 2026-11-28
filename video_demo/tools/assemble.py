"""Assembles video_demo_final.mp4 (exactly 420 s, 1920x1080, 30 fps, H.264 + AAC):
scene clips, section labels, fades, narration at the beat slots, ducked music,
French subtitles (SRT written to video_demo/subtitles_fr.srt and burned in)."""

import json
import re
import subprocess
import sys
import textwrap
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import timeline as T

ROOT = Path(__file__).resolve().parents[1]
ASSETS, REC, CLIPS = ROOT / "assets", ROOT / "recording", ROOT / "assets" / "clips"
SR = 48000
FADE = 0.3


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def scene_lengths() -> dict[int, float]:
    out: dict[int, float] = {}
    for _, sc, slot, _ in T.BEATS:
        out[sc] = out.get(sc, 0.0) + slot
    return out


# ------------------------------------------------------------------ video
def web_clip(sc: int, length: float) -> Path:
    """Trims a web take from its sync flash, adds fades and the section label."""
    sync = json.loads((REC / "sync.json").read_text())[f"recording/web_scene{sc}_raw.mp4"]["start"]
    out = CLIPS / f"scene{sc}.mp4"
    label = ASSETS / "labels" / f"scene{sc}.png"
    vf = (f"[0:v]trim=start={sync:.3f}:duration={length:.3f},setpts=PTS-STARTPTS,fps=30,"
          f"fade=t=in:st=0:d={FADE},fade=t=out:st={length - FADE:.3f}:d={FADE}[v];"
          f"[1:v]format=rgba,fade=t=in:st=0.5:d=0.5:alpha=1,fade=t=out:st=5.0:d=0.5:alpha=1[l];"
          f"[v][l]overlay=x=(W-w)/2:y=11:shortest=0:eof_action=pass[o]")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(REC / f"web_scene{sc}_raw.mp4"),
         "-loop", "1", "-t", f"{length:.3f}", "-i", str(label), "-filter_complex", vf, "-map", "[o]",
         "-t", f"{length:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p",
         "-r", "30", str(out)])
    return out


def labelled(src: Path, sc: int, length: float) -> Path:
    """Adds the section label to a generated clip (scenes 2 and 7)."""
    out = CLIPS / f"scene{sc}_l.mp4"
    vf = (f"[1:v]format=rgba,fade=t=in:st=0.5:d=0.5:alpha=1,fade=t=out:st=5.0:d=0.5:alpha=1[l];"
          f"[0:v][l]overlay=x=(W-w)/2:y=24:eof_action=pass[o]")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-loop", "1", "-t", f"{length:.3f}",
         "-i", str(ASSETS / "labels" / f"scene{sc}.png"), "-filter_complex", vf, "-map", "[o]",
         "-t", f"{length:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p",
         "-r", "30", str(out)])
    return out


def video_track() -> Path:
    lens = scene_lengths()
    parts = [CLIPS / "scene1.mp4", labelled(CLIPS / "scene2.mp4", 2, lens[2])]
    parts += [web_clip(sc, lens[sc]) for sc in (3, 4, 5, 6)]
    parts.append(labelled(CLIPS / "scene7.mp4", 7, lens[7]))
    lst = CLIPS / "concat.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    out = CLIPS / "video_only.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c", "copy", str(out)])
    return out


# ------------------------------------------------------------------ audio
def load(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "2",
                          "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def audio_track() -> Path:
    n = int(T.TOTAL * SR)
    voice = np.zeros((n, 2), np.float32)
    st = T.starts()
    for bid, _, _, _ in T.BEATS:
        v = load(ASSETS / "voice" / f"{bid}.wav")
        a = int((st[bid] + T.LEAD) * SR)
        b = min(n, a + len(v))
        voice[a:b] += v[: b - a]
    music = load(ASSETS / "music_ambient.wav")[:n]
    # ducking: music lower while the voice speaks (smoothed envelope)
    active = (np.abs(voice[:, 0]) > 0.003).astype(np.float32)
    win = int(0.35 * SR)
    kernel = np.ones(win, np.float32) / win
    env = np.convolve(active, kernel, mode="same")
    env = np.clip(env * 3, 0, 1)
    gain = 0.30 - 0.20 * env  # ≈ -10.5 dB without voice, ≈ -20 dB under the voice
    mix = voice * 1.0 + music * gain[:, None]
    tmp = CLIPS / "mix_raw.wav"
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    out = CLIPS / "mix.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-af",
         "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(SR), str(out)])
    return out


# ------------------------------------------------------------------ subtitles
def cues(text: str, start: float, dur: float) -> list[tuple[float, float, str]]:
    """Splits a sentence into cues of ≤ 2 lines × 42 characters, timed by length."""
    parts = re.split(r"(?<=[.:;?!])\s+", text)
    chunks: list[str] = []
    for p in parts:
        lines = textwrap.wrap(p, 42)
        for i in range(0, len(lines), 2):
            chunks.append("\n".join(lines[i:i + 2]))
    total = sum(len(c) for c in chunks)
    out, t = [], start
    for c in chunks:
        d = dur * len(c) / total
        out.append((t, t + d, c))
        t += d
    return out


def srt_time(x: float) -> str:
    ms = int(round(x * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def subtitles() -> Path:
    durs = json.loads((ASSETS / "voice" / "durations.json").read_text())
    st = T.starts()
    items = []
    for bid, _, _, text in T.BEATS:
        items += cues(text, st[bid] + T.LEAD, durs[bid])
    out = ROOT / "subtitles_fr.srt"
    out.write_text("".join(f"{i}\n{srt_time(a)} --> {srt_time(b - 0.05)}\n{c}\n\n"
                           for i, (a, b, c) in enumerate(items, 1)), encoding="utf-8")
    # Burn-in copy as ASS at 1920×1080: in scene 2 the cues are centred on the free area
    # right of the phone (left margin). The delivered SRT stays plain.
    s2a, s2b = st["m1"], st["w1"]

    def ass_time(x: float) -> str:
        cs = int(round(x * 100))
        h, cs = divmod(cs, 360000)
        m, cs = divmod(cs, 6000)
        s, cs = divmod(cs, 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
            "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Sub,Lato,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H99101828,0,0,0,0,100,100,0,0,4,"
            "10,0,2,80,80,34,1\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev = []
    for a, b, c in items:
        ml = 820 if s2a <= a < s2b else 0
        ev.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b - 0.05)},Sub,,{ml},0,0,,{c.replace(chr(10), r'\N')}")
    burn = CLIPS / "subtitles_burn.ass"
    burn.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")
    return burn


# ------------------------------------------------------------------ final
def main() -> None:
    CLIPS.mkdir(parents=True, exist_ok=True)
    v = video_track()
    a = audio_track()
    ass = subtitles()
    out = ROOT / "video_demo_final.mp4"
    ass_esc = str(ass).replace(":", r"\:")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-i", str(a),
         "-vf", f"ass='{ass_esc}'",
         "-map", "0:v", "-map", "1:a", "-t", f"{T.TOTAL:.3f}",
         "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
         "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
         "-movflags", "+faststart", "-metadata", "title=Pointage & Présence — H-B PREMIUM COPRO (démonstration)",
         "-metadata", "language=fra", str(out)])
    print("final:", out)


if __name__ == "__main__":
    main()
