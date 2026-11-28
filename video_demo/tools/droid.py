"""Tiny adb UI driver: find nodes by text / hint, tap, type, screenshot."""
import re, subprocess, time
ADB = ["/home/taha/Android/Sdk/platform-tools/adb", "-s", "emulator-5560"]
def sh(*a, check=False):
    return subprocess.run(ADB + ["shell", *a], capture_output=True, text=True).stdout
def nodes():
    sh("uiautomator", "dump", "/sdcard/ui.xml")
    x = sh("cat", "/sdcard/ui.xml")
    out = []
    for m in re.finditer(r"<node ([^>]*)>|<node ([^>]*)/>", x):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(1) or m.group(2)))
        a, b, c, d = map(int, re.findall(r"\d+", attrs.get("bounds", "[0,0][0,0]")))
        attrs["cx"], attrs["cy"], attrs["box"] = (a + c) // 2, (b + d) // 2, (a, b, c, d)
        out.append(attrs)
    return out
def find(text, timeout=15, exact=False):
    end = time.time() + timeout
    while time.time() < end:
        for n in nodes():
            for k in ("text", "content-desc", "hint"):
                v = n.get(k, "")
                if (v == text) if exact else (text in v):
                    return n
        time.sleep(0.5)
    raise TimeoutError(text)
def tap(x, y): sh("input", "tap", str(x), str(y))
def tap_text(text, **kw):
    n = find(text, **kw); tap(n["cx"], n["cy"]); return n
def type_text(t): sh("input", "text", t)
def key(k): sh("input", "keyevent", str(k))
def shot(path):
    with open(path, "wb") as f:
        f.write(subprocess.run(ADB + ["exec-out", "screencap", "-p"], capture_output=True).stdout)
def dump_texts():
    for n in nodes():
        t = n.get("text") or n.get("content-desc")
        if t: print(repr(t), n["cx"], n["cy"], n.get("clickable"))
