"""Finds the magenta sync flash in a web take; prints the time where the scene starts
(first frame after the flash) and the video duration."""
import json, subprocess, sys
import numpy as np

def flash_end(path: str) -> float:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-t", "8",
                          "-vf", "fps=30,scale=64:36", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 36, 64, 3).astype(int)
    mag = [(f[..., 0].mean() > 200 and f[..., 1].mean() < 70 and f[..., 2].mean() > 200) for f in fr]
    last = max(i for i, m in enumerate(mag) if m)
    return (last + 1) / 30

if __name__ == "__main__":
    out = {}
    for p in sys.argv[1:]:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                    "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
        out[p] = {"start": round(flash_end(p), 3), "duration": round(dur, 2)}
        print(p, out[p])
    json.dump(out, open("recording/sync.json", "w"), indent=1)
