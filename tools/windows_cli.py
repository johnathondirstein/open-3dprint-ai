"""Windows command routing for run.cmd. Keep paths and arguments separate."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "tools/cad_preflight.py"
WIFI = ROOT / "tools/ad5m_wifi.py"
HW = ROOT / "tools/hardware_kit.py"
SHELF = ROOT / "tools/filament_shelf.py"
PROFILE = ROOT / "printers/my_ad5m_pro.json"
if not PROFILE.is_file():
    PROFILE = ROOT / "printers/flashforge_adventurer_5m_pro.json"


def main(cmd: str, *args: str) -> int:
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"
    os.environ.update(UV_CONCURRENT_DOWNLOADS="2", UV_CONCURRENT_INSTALLS="1", PYTHONUTF8="1")

    def run(*parts) -> int:
        return subprocess.call(parts, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))

    if cmd == "hardware-spec":
        return run(sys.executable, HW, "spec", *args)
    if cmd == "inventory":
        return run(sys.executable, SHELF, *args)
    if cmd == "printer-connect":
        return run(sys.executable, WIFI, "connect", *args)
    if cmd == "printer-status":
        return run(sys.executable, WIFI, "status", *args)
    if cmd == "printer-selftest":
        return run(sys.executable, WIFI, "selftest")
    if cmd == "camera-snap":
        return run(sys.executable, WIFI, "camera", *(["--out", args[0]] if args else []))
    if cmd == "solve":
        if len(args) > 1 and not args[1].startswith("-"):
            return run(sys.executable, CAD, cmd, "--spec", args[0], "--printer", args[1], *args[2:])
        return run(sys.executable, CAD, cmd, "--spec", args[0], "--printer", PROFILE, *args[1:])
    if cmd == "audit-gcode":
        return run(sys.executable, CAD, cmd, "--gcode", args[0], "--material",
                   args[1] if len(args) > 1 else "PLA", "--printer",
                   args[2] if len(args) > 2 else PROFILE, *args[3:])

    uv = shutil.which("uv.exe")
    if not uv:
        print("Optional CAD tools require uv. Nothing was installed. You can still use your slicer.", file=sys.stderr)
        return 1
    package = "matplotlib>=3.8,<4" if cmd == "preview" else "manifold3d>=2.5,<4"
    runtime = [uv, "run", "--quiet", "--no-build", "--no-python-downloads", "--python", "3.12",
               "--with", "numpy>=1.26,<3", "--with", package, "python"]
    if cmd == "preview":
        return run(*runtime, ROOT / "tools/render_preview.py", "--input", args[0], "--out", args[1])
    if cmd == "python":
        return run(*runtime, *args)
    if cmd == "selftest":
        return run(*runtime, CAD, cmd, *args)
    if cmd == "demo":
        folder = args[0] if args else ROOT / "out/ad5m_demo"
        result = run(*runtime, ROOT / "examples/ad5m_fit_coupon_and_snap_box.py", "--out", folder)
        if result:
            return result
        return run(*runtime, CAD, "audit-3mf", "--project-dir", folder, "--printer", PROFILE)
    if cmd == "hardware-coupon":
        folder = args[0] if len(args) > 0 else ROOT / "out/hardware_coupon"
        nozzle = args[1] if len(args) > 1 else "0.4"
        mat = args[2] if len(args) > 2 else "PLA"
        return run(*runtime, HW, "coupon", "--out", folder, "--nozzle", nozzle, "--material", mat)
    if cmd == "audit-3mf":
        if len(args) > 1 and not args[1].startswith("-"):
            return run(*runtime, CAD, cmd, "--project-dir", args[0], "--printer", args[1], *args[2:])
        return run(*runtime, CAD, cmd, "--project-dir", args[0], "--printer", PROFILE, *args[1:])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1].lower(), *sys.argv[2:]))
