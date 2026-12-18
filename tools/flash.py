"""Open a single checked model in Flash Studio Desktop on Windows."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

OUTPUT = Path(__file__).resolve().parents[1] / "out"
EXE_NAMES = ("Flash Studio.exe", "Flash Studio Desktop.exe", "FlashStudio.exe")


def installed_locations():
    """Look only at installed applications, never search the working directory."""
    import winreg

    for key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if not os.environ.get(key):
            continue
        root = Path(os.environ[key])
        if key == "LOCALAPPDATA":
            root /= "Programs"
        for vendor in (root / "Flashforge", root):
            yield vendor / "Flash Studio Desktop"
            yield vendor / "Flash Studio"

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for base in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                     r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
            try:
                with winreg.OpenKey(hive, base) as apps:
                    for index in range(winreg.QueryInfoKey(apps)[0]):
                        try:
                            with winreg.OpenKey(apps, winreg.EnumKey(apps, index)) as app:
                                name = winreg.QueryValueEx(app, "DisplayName")[0]
                                if name.casefold().startswith("flash studio"):
                                    yield Path(winreg.QueryValueEx(app, "InstallLocation")[0])
                        except OSError:
                            continue
            except OSError:
                continue


def open_plate(path: Path, locations, output_root: Path = OUTPUT) -> dict:
    plate = path.resolve(strict=True)
    if not plate.is_relative_to(output_root.resolve()) or plate.suffix.lower() != ".stl":
        raise ValueError("Choose one exported STL in the out folder.")
    report = json.loads((plate.parent / "checks.json").read_text(encoding="utf-8"))
    entry = next((p for p in report["plates"] if p["stl"] == plate.name), None)
    if not report["audit"]["ok"] or not entry or hashlib.sha256(plate.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError("The file no longer matches a passed build. Rebuild before opening.")
    for folder in locations:
        if not folder.is_absolute():
            continue
        for name in EXE_NAMES:
            exe = folder / name
            if exe.is_file():
                subprocess.Popen([str(exe), str(plate)], cwd=folder, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"requestedOpen": str(plate), "application": str(exe), "importConfirmed": False}
    raise FileNotFoundError(f"Flash Studio Desktop was not found. Drag {plate} into Prepare.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stl", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        parser.exit(1, "Flash Studio handoff requires Windows.\n")
    try:
        print(json.dumps(open_plate(args.stl, installed_locations())))
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Could not open the model. {exc}\n")
