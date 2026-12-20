#!/usr/bin/env python3
"""Zero-Dependency Weighted Filament Shelf Inventory for Open 3D Print AI.

- 100% Python standard library (zero pip/uv installs, <0.05s, cross-platform Windows/macOS/Linux).
- Persists private spool weights in gitignored `my_filament_shelf.json`.
- Feeds actual weighed remaining grams directly into `tools/cad_preflight.py` spool budgets.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    os.nice(10)
except (AttributeError, OSError):
    pass

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SHELF = REPO_ROOT / "my_filament_shelf.json"

DEFAULT_TARE_G = 200.0
LOW_SPOOL_WARN_G = 200.0
CRITICAL_SPOOL_WARN_G = 100.0


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_shelf(path: Path = DEFAULT_SHELF) -> dict[str, Any]:
    if not path.exists():
        return {"schemaVersion": 1, "updatedAt": _now_iso(), "spools": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("spools"), list):
        raise ValueError(f"Invalid filament shelf JSON at {path}")
    return data


def save_shelf(data: dict[str, Any], path: Path = DEFAULT_SHELF) -> None:
    data["schemaVersion"] = 1
    data["updatedAt"] = _now_iso()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def lookup_spool_grams(spool_id: str, path: Path = DEFAULT_SHELF) -> float | None:
    if not path.exists():
        return None
    shelf = load_shelf(path)
    target = spool_id.strip().lower()
    for sp in shelf.get("spools", []):
        if str(sp.get("id", "")).strip().lower() == target:
            val = sp.get("remainingG")
            return float(val) if val is not None else None
    return None


def _spool_status(remaining_g: float) -> str:
    if remaining_g <= CRITICAL_SPOOL_WARN_G:
        return "critical_low"
    if remaining_g <= LOW_SPOOL_WARN_G:
        return "low"
    return "ok"


def _find_spool(spools: list[dict[str, Any]], spool_id: str) -> dict[str, Any] | None:
    target = spool_id.strip().lower()
    for sp in spools:
        if str(sp.get("id", "")).strip().lower() == target:
            return sp
    return None


def cmd_list(path: Path) -> dict[str, Any]:
    shelf = load_shelf(path)
    spools = shelf["spools"]
    enriched = []
    total_g = 0.0
    for sp in spools:
        rem = round(float(sp.get("remainingG", 0.0)), 1)
        total_g += rem
        enriched.append({**sp, "remainingG": rem, "status": _spool_status(rem)})
    return {
        "ok": True,
        "shelfPath": str(path),
        "spoolCount": len(enriched),
        "totalRemainingG": round(total_g, 1),
        "spools": enriched,
    }


def cmd_add(
    path: Path,
    spool_id: str,
    material: str,
    color: str,
    brand: str = "Generic",
    tare_g: float = DEFAULT_TARE_G,
    net_g: float | None = None,
    gross_g: float | None = None,
    notes: str = "",
) -> dict[str, Any]:
    if tare_g < 0:
        raise ValueError("tare_g must be >= 0")
    if gross_g is not None:
        if gross_g < 0:
            raise ValueError("gross_g must be >= 0")
        remaining_g = max(0.0, round(gross_g - tare_g, 1))
        source = "scale_weighed"
    else:
        val = 1000.0 if net_g is None else float(net_g)
        if val < 0:
            raise ValueError("net_g must be >= 0")
        remaining_g = round(val, 1)
        source = "estimated"

    shelf = load_shelf(path)
    spools = shelf["spools"]
    existing = _find_spool(spools, spool_id)
    entry = {
        "id": spool_id.strip(),
        "brand": brand.strip(),
        "material": material.strip().upper(),
        "color": color.strip(),
        "tareG": round(float(tare_g), 1),
        "grossG": round(float(gross_g), 1) if gross_g is not None else round(remaining_g + tare_g, 1),
        "remainingG": remaining_g,
        "measurementSource": source,
        "notes": notes.strip(),
        "updatedAt": _now_iso(),
    }
    if existing is not None:
        existing.update(entry)
    else:
        spools.append(entry)
    save_shelf(shelf, path)
    return {"ok": True, "action": "updated" if existing else "added", "spool": {**entry, "status": _spool_status(remaining_g)}}


def cmd_weigh(path: Path, spool_id: str, gross_g: float, tare_g: float | None = None) -> dict[str, Any]:
    if gross_g < 0:
        raise ValueError("gross_g must be >= 0")
    shelf = load_shelf(path)
    sp = _find_spool(shelf["spools"], spool_id)
    if sp is None:
        return {"ok": False, "error": f"spool_not_found: '{spool_id}'", "hint": "Add it first with inventory add <id> <material> <color>"}
    use_tare = float(tare_g) if tare_g is not None else float(sp.get("tareG", DEFAULT_TARE_G))
    if use_tare < 0:
        raise ValueError("tare_g must be >= 0")
    rem = max(0.0, round(gross_g - use_tare, 1))
    sp["tareG"] = round(use_tare, 1)
    sp["grossG"] = round(float(gross_g), 1)
    sp["remainingG"] = rem
    sp["measurementSource"] = "scale_weighed"
    sp["updatedAt"] = _now_iso()
    save_shelf(shelf, path)
    return {"ok": True, "action": "weighed", "spool": {**sp, "status": _spool_status(rem)}}


def cmd_deduct(path: Path, spool_id: str, used_g: float) -> dict[str, Any]:
    if used_g < 0:
        raise ValueError("used_g must be >= 0")
    shelf = load_shelf(path)
    sp = _find_spool(shelf["spools"], spool_id)
    if sp is None:
        return {"ok": False, "error": f"spool_not_found: '{spool_id}'"}
    prev = float(sp.get("remainingG", 0.0))
    rem = max(0.0, round(prev - used_g, 1))
    tare = float(sp.get("tareG", DEFAULT_TARE_G))
    sp["remainingG"] = rem
    sp["grossG"] = round(rem + tare, 1)
    sp["measurementSource"] = "deducted_from_print"
    sp["updatedAt"] = _now_iso()
    save_shelf(shelf, path)
    return {"ok": True, "action": "deducted", "usedG": round(used_g, 1), "previousG": round(prev, 1), "spool": {**sp, "status": _spool_status(rem)}}


def run_selftest() -> dict[str, Any]:
    tests: list[dict[str, Any]] = []

    def rec(name: str, ok: bool, detail: str = "") -> None:
        tests.append({"name": name, "ok": bool(ok), "detail": detail})

    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "test_shelf.json"
        r_empty = cmd_list(p)
        rec("empty_shelf_lists_cleanly", r_empty["ok"] and r_empty["spoolCount"] == 0)

        r_add = cmd_add(p, "pla-black", "PLA", "Matte Black", brand="FlashForge", tare_g=210.0, gross_g=1050.0)
        rec("add_weighed_spool", r_add["ok"] and r_add["spool"]["remainingG"] == 840.0)

        r_weigh = cmd_weigh(p, "pla-black", gross_g=610.0)
        rec("reweigh_updates_net_grams", r_weigh["ok"] and r_weigh["spool"]["remainingG"] == 400.0)

        r_ded = cmd_deduct(p, "pla-black", used_g=250.0)
        rec("deduct_marks_low_spool", r_ded["ok"] and r_ded["spool"]["remainingG"] == 150.0 and r_ded["spool"]["status"] == "low")

        r_miss = cmd_weigh(p, "nonexistent", gross_g=500.0)
        rec("missing_spool_fails_closed", not r_miss["ok"])

        rec("lookup_spool_grams_matches", lookup_spool_grams("PLA-BLACK", p) == 150.0)

    passed = sum(1 for t in tests if t["ok"])
    return {"ok": passed == len(tests), "passed": passed, "total": len(tests), "tests": tests}


def main() -> int:
    ap = argparse.ArgumentParser(description="Weighted Filament Shelf Inventory (Stdlib-Only)")
    ap.add_argument("--shelf", type=Path, default=DEFAULT_SHELF, help="Path to local shelf JSON")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("list", help="List all spools and remaining grams")

    p_add = sub.add_parser("add", help="Add or update a spool")
    p_add.add_argument("spool_id", help="Short ID (e.g. pla-black, petg-grey)")
    p_add.add_argument("material", help="Material (PLA, PETG, PETG-CF, TPU, ASA)")
    p_add.add_argument("color", help="Color label (e.g. 'Matte Black')")
    p_add.add_argument("--brand", default="Generic")
    p_add.add_argument("--tare-g", type=float, default=DEFAULT_TARE_G, help="Empty spool weight in grams (default 200 g)")
    p_add.add_argument("--net-g", type=float, default=None, help="Estimated remaining filament in grams (default 1000 g)")
    p_add.add_argument("--gross-g", type=float, default=None, help="Kitchen-scale weight of spool+filament in grams")
    p_add.add_argument("--notes", default="")

    p_w = sub.add_parser("weigh", help="Update remaining filament from a kitchen scale reading")
    p_w.add_argument("spool_id")
    p_w.add_argument("gross_g", type=float, help="Total weight on scale (spool + filament) in grams")
    p_w.add_argument("--tare-g", type=float, default=None, help="Optional empty spool tare override in grams")

    p_d = sub.add_parser("deduct", help="Deduct filament used by a completed print")
    p_d.add_argument("spool_id")
    p_d.add_argument("used_g", type=float, help="Grams used by the print")

    sub.add_parser("selftest", help="Run isolated self-test")

    args = ap.parse_args()
    cmd = args.cmd or "list"
    if cmd == "list":
        out = cmd_list(args.shelf)
    elif cmd == "add":
        out = cmd_add(args.shelf, args.spool_id, args.material, args.color, args.brand, args.tare_g, args.net_g, args.gross_g, args.notes)
    elif cmd == "weigh":
        out = cmd_weigh(args.shelf, args.spool_id, args.gross_g, args.tare_g)
    elif cmd == "deduct":
        out = cmd_deduct(args.shelf, args.spool_id, args.used_g)
    else:
        out = run_selftest()

    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
