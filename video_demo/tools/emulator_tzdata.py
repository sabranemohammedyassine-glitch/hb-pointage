"""Updates the time-zone rules of the demo emulator (rootable image) to IANA 2026f.

Why: the Android emulator images ship tzdata 2025b/c, where Africa/Casablanca is UTC+1.
Since 20 September 2026 (IANA 2026 releases) Morocco stays on UTC+0, and the server and the
browser already use those rules. Without this, the phone would show every time one hour
late. Nothing in the application is changed: only the emulator's own data files are
overlaid (bind mounts, lost at the next reboot).

1. packs the host's /usr/share/zoneinfo (2026f) into bionic's `tzdata` format;
2. pushes it with the ICU 2026f resources (unicode-org/icu-data, tzdata/icunew/2026f/44/le);
3. bind-mounts both over /apex/com.android.tzdata and restarts the Android runtime.
"""

import os
import struct
import subprocess
import sys
from pathlib import Path

ADB = ["/home/taha/Android/Sdk/platform-tools/adb", "-s", "emulator-5560"]
ICU_DIR = Path.home() / ".cache/pointage-video/icu"
WORK = Path.home() / ".cache/pointage-video/tz-overlay"
ZONEINFO = Path("/usr/share/zoneinfo")


def version() -> str:
    first = (ZONEINFO / "tzdata.zi").read_text().splitlines()[0]  # "# version 2026f"
    return first.split()[-1]


def pack_bionic(out: Path) -> None:
    """bionic/libcore format: header, sorted 52-byte index, TZif blobs, zone.tab."""
    entries = []
    for root, dirs, files in os.walk(ZONEINFO):
        rel_root = Path(root).relative_to(ZONEINFO)
        if rel_root.parts and rel_root.parts[0] in ("posix", "right"):
            continue
        for f in files:
            p = Path(root) / f
            name = str(rel_root / f) if rel_root.parts else f
            if name in ("localtime", "posixrules", "Factory") or len(name) >= 40:
                continue
            data = p.read_bytes()
            if data[:4] == b"TZif":
                entries.append((name, data))
    entries.sort(key=lambda e: e[0])
    header_len, index_len = 12 + 12, 52 * len(entries)
    index_offset = header_len
    data_offset = index_offset + index_len
    blob, index = b"", b""
    for name, data in entries:
        index += name.encode().ljust(40, b"\0") + struct.pack(">iii", len(blob), len(data), 0)
        blob += data
    final_offset = data_offset + len(blob)
    zonetab = (ZONEINFO / "zone.tab").read_bytes()
    head = f"tzdata{version()}".encode().ljust(12, b"\0")[:12]
    out.write_bytes(head + struct.pack(">iii", index_offset, data_offset, final_offset)
                    + index + blob + zonetab)
    print(f"bionic tzdata {version()}: {len(entries)} zones, {out.stat().st_size} bytes")


def adb(*args: str) -> str:
    r = subprocess.run(ADB + list(args), capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    pack_bionic(WORK / "tzdata")
    adb("root")
    old = adb("shell", "cat", "/apex/com.android.tzdata/etc/tz/tz_version")
    major = old.split("|")[0]
    (WORK / "tz_version").write_text(f"{major}|{version()}|001")
    adb("shell", "rm", "-rf", "/data/local/tmp/tz")
    adb("shell", "mkdir", "-p", "/data/local/tmp/tz/icu")
    adb("push", str(WORK / "tzdata"), str(WORK / "tz_version"), "/data/local/tmp/tz/")
    for res in ("zoneinfo64", "metaZones", "timezoneTypes", "windowsZones"):
        adb("push", str(ICU_DIR / f"{res}.res"), "/data/local/tmp/tz/icu/")
    base = "/apex/com.android.tzdata/etc/tz"
    script = [
        "chcon -R u:object_r:system_zoneinfo_file:s0 /data/local/tmp/tz",
        "chmod -R a+rX /data/local/tmp/tz",
        f"mount --bind /data/local/tmp/tz/tzdata {base}/tzdata",
        f"mount --bind /data/local/tmp/tz/tz_version {base}/tz_version",
    ]
    for v in adb("shell", "ls", f"{base}/versioned").split():
        script += [
            f"mount --bind /data/local/tmp/tz/tzdata {base}/versioned/{v}/tzdata",
            f"mount --bind /data/local/tmp/tz/tz_version {base}/versioned/{v}/tz_version",
            f"mount --bind /data/local/tmp/tz/icu {base}/versioned/{v}/icu",
        ]
    print(adb("shell", " && ".join(script)) or "mounted")
    print(adb("shell", "stop && start") or "runtime restarted")
    print("tz_version now:", adb("shell", "cat", f"{base}/tz_version"))


if __name__ == "__main__":
    sys.exit(main())
