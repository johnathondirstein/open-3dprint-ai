#!/usr/bin/env python3
"""Hidden M2-M5 Fasteners & Crush-Ribbed N52 Magnet Kit for FlashForge Adventurer 5M Pro.

- `spec` runs with Python's standard library ONLY (<0.05s, zero installs).
- `coupon` & CAD geometry helpers use optional lightweight `numpy` + `manifold3d`.
- Single source of truth: `printers/hardware_spec_ad5m.json` (both 0.4 mm & 0.6 mm nozzles).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

for _env_var in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ.setdefault(_env_var, "1")
try:
    os.nice(10)
except (AttributeError, OSError):
    pass

REPO_ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = REPO_ROOT / "printers" / "hardware_spec_ad5m.json"

MATERIAL_ALIASES = {
    "PETG-CF": "PETG_CF",
    "PETG CF": "PETG_CF",
    "PETG HF": "PETG",
    "MATTE PLA": "PLA",
    "PLA+": "PLA",
}


def load_hardware_spec(path: Path = SPEC_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_material(raw: str) -> str:
    k = raw.strip().upper()
    return MATERIAL_ALIASES.get(k, k.replace("-", "_").replace(" ", "_"))


def _effective_delta(spec: dict[str, Any], nozzle_mm: str, material: str) -> tuple[dict[str, Any], float]:
    n_key = str(nozzle_mm)
    n_prof = spec["nozzleProfiles"].get(n_key)
    if n_prof is None:
        raise ValueError(f"Unsupported nozzle '{nozzle_mm}'. Supported: {sorted(spec['nozzleProfiles'].keys())}")
    mat_key = _normalize_material(material)
    mat_off = float(spec["materialOffsetsMm"].get(mat_key, 0.0))
    nozzle_off = float(n_prof.get("clearanceDeltaMm", 0.0))
    return n_prof, round(mat_off + nozzle_off, 3)


def query_spec(
    nozzle_mm: str = "0.4",
    material: str = "PLA",
    size: str | None = None,
    magnet: str | None = None,
) -> dict[str, Any]:
    spec = load_hardware_spec()
    n_prof, delta = _effective_delta(spec, nozzle_mm, material)

    def _add(val: float) -> float:
        return round(float(val) + delta, 3)

    if size:
        s_key = size.upper()
        if s_key not in spec["clearanceHolesMm"]:
            raise ValueError(f"Unknown screw size '{size}'. Known: {sorted(spec['clearanceHolesMm'].keys())}")
        ch = spec["clearanceHolesMm"][s_key]
        cb = spec["socketHeadCounterboresMm"][s_key]
        hs = spec["heatSetInsertBossesMm"][s_key]
        hx = spec["captiveHexNutTrapsMm"][s_key]
        sq = spec["squareNutSideSlotsDin562Mm"][s_key]
        return {
            "ok": True,
            "nozzleMm": float(nozzle_mm),
            "material": _normalize_material(material),
            "effectiveOffsetMm": delta,
            "size": s_key,
            "clearanceHolesMm": {"standard": _add(ch["standard"]), "free": _add(ch["free"])},
            "counterboreMm": {
                "headDia": cb["headDia"],
                "counterboreDia": _add(cb["counterboreDia"]),
                "depthFlush": cb["depthFlush"],
                "depthPlugged": cb["depthPlugged"],
                "sacrificialBridgeLayerMm": n_prof["sacrificialBridgeLayerMm"],
            },
            "heatSetInsertBossMm": {
                "holeDia": _add(hs["holeDia"]),
                "holeDepth": hs["holeDepth"],
                "minBossOd": round(max(hs["minBossOd"] + delta, _add(hs["holeDia"]) + 2.0 * n_prof["minBossWallMm"]), 2),
                "leadInDia": _add(hs["leadInDia"]),
                "leadInDepth": hs["leadInDepth"],
                "minShowSkinBehindBossMm": n_prof["minShowSkinBehindBossMm"],
            },
            "captiveHexNutTrapMm": {
                "pocketAf": _add(hx["pocketAf"]),
                "pocketDepth": hx["pocketDepth"],
                "minBearingUnder": hx["minBearingUnder"],
            },
            "squareNutSideSlotMm": {
                "slotWidth": _add(sq["slotWidth"]),
                "slotHeight": sq["slotHeight"],
            },
            "hideEveryScrewHeadRules": spec["hideEveryScrewHeadRules"],
        }

    if magnet:
        m_key = magnet.lower().replace("n52_", "").replace("n52", "").strip("_")
        if m_key not in spec["embeddedN52MagnetsMm"]:
            raise ValueError(f"Unknown magnet '{magnet}'. Known: {sorted(spec['embeddedN52MagnetsMm'].keys())}")
        mg = spec["embeddedN52MagnetsMm"][m_key]
        return {
            "ok": True,
            "nozzleMm": float(nozzle_mm),
            "material": _normalize_material(material),
            "effectiveOffsetMm": delta,
            "magnet": f"N52_{m_key}",
            "nominalDiaMm": mg["dia"],
            "nominalThicknessMm": mg["thickness"],
            "pocketDiaMm": _add(mg["pocketDia"]),
            "pocketDepthMm": mg["pocketDepth"],
            "recommendedMode": spec["magnetSafetyRules"]["defaultMode"],
            "crushRibs": {
                "count": spec["magnetSafetyRules"]["crushRibCount"],
                "proudMm": spec["magnetSafetyRules"]["crushRibProudMm"],
                "widthMm": spec["magnetSafetyRules"]["crushRibWidthMm"],
            },
            "ferromagneticRisk": n_prof["ferromagneticRisk"],
            "warning": spec["magnetSafetyRules"]["ferromagneticNozzleWarning"],
        }

    return {
        "ok": True,
        "printerFamily": spec["printerFamily"],
        "nozzleMm": float(nozzle_mm),
        "material": _normalize_material(material),
        "effectiveOffsetMm": delta,
        "nozzleProfile": n_prof,
        "screwSizes": list(spec["clearanceHolesMm"].keys()),
        "magnetSizes": [f"N52_{k}" for k in spec["embeddedN52MagnetsMm"].keys()],
        "alignmentPinsMm": spec["alignmentPinsMm"],
        "magnetSafetyRules": spec["magnetSafetyRules"],
        "hideEveryScrewHeadRules": spec["hideEveryScrewHeadRules"],
    }


# ---------------------------------------------------------------------------
# Optional Manifold3D Reusable CAD Primitives & Hardware Coupon Generator
# ---------------------------------------------------------------------------

def _import_mesh_libs():
    import manifold3d as m3d
    import numpy as np
    return np, m3d


def _hex_prism(across_flats_mm: float, height_mm: float):
    _, m3d = _import_mesh_libs()
    r = (across_flats_mm * 0.5) / math.cos(math.pi / 6.0)
    pts = [[r * math.cos(i * math.pi / 3.0), r * math.sin(i * math.pi / 3.0)] for i in range(6)]
    return m3d.Manifold.extrude(m3d.CrossSection([pts]), height_mm)


def magnet_pocket_cutter(
    magnet_size: str = "8x3",
    nozzle_mm: str = "0.4",
    material: str = "PLA",
    extra_clearance_mm: float = 0.0,
    with_crush_ribs: bool = True,
):
    """Returns a blind_mating_press magnet pocket cutter with 3 crush ribs (0 deg overhangs, open upward at +Z)."""
    _, m3d = _import_mesh_libs()
    spec = load_hardware_spec()
    _, delta = _effective_delta(spec, nozzle_mm, material)
    m_key = magnet_size.lower().replace("n52_", "")
    mg = spec["embeddedN52MagnetsMm"][m_key]
    rules = spec["magnetSafetyRules"]
    segs = int(spec["circleMinSegments"])

    r = (float(mg["pocketDia"]) + delta + extra_clearance_mm) * 0.5
    depth = float(mg["pocketDepth"])
    pocket = m3d.Manifold.cylinder(depth + 0.4, r, r, segs)

    if with_crush_ribs:
        rib_proud = float(rules["crushRibProudMm"])
        rib_w = float(rules["crushRibWidthMm"])
        rib_count = int(rules["crushRibCount"])
        # Subtract 3 vertical crush ribs from the cutter so they remain proud inside the plastic wall
        for i in range(rib_count):
            ang = i * (360.0 / rib_count)
            rib = (
                m3d.Manifold.cube([rib_proud + 0.4, rib_w, depth + 0.6])
                .translate([r - rib_proud, -rib_w * 0.5, -0.1])
                .rotate([0.0, 0.0, ang])
            )
            pocket = pocket - rib
    return pocket


def heat_set_insert_cutter(
    size: str = "M3",
    nozzle_mm: str = "0.4",
    material: str = "PLA",
    extra_clearance_mm: float = 0.0,
    depth_mm: float | None = None,
):
    """Returns a blind vertical heat-set insert pocket cutter with 0.5 mm 45-deg lead-in (open upward at +Z, 0 deg overhang)."""
    _, m3d = _import_mesh_libs()
    spec = load_hardware_spec()
    _, delta = _effective_delta(spec, nozzle_mm, material)
    s_key = size.upper()
    hs = spec["heatSetInsertBossesMm"][s_key]
    segs = int(spec["circleMinSegments"])

    hole_r = (float(hs["holeDia"]) + delta + extra_clearance_mm) * 0.5
    lead_r = (float(hs["leadInDia"]) + delta + extra_clearance_mm) * 0.5
    lead_d = float(hs["leadInDepth"])
    depth = float(depth_mm) if depth_mm is not None else float(hs["holeDepth"])

    bore = m3d.Manifold.cylinder(depth + 0.4, hole_r, hole_r, segs)
    lead = m3d.Manifold.cylinder(lead_d + 0.4, hole_r, lead_r, segs).translate([0.0, 0.0, depth - lead_d])
    return bore + lead


def counterbore_screw_cutter(
    size: str = "M3",
    total_depth_mm: float = 10.0,
    nozzle_mm: str = "0.4",
    material: str = "PLA",
    plugged: bool = False,
    free_fit: bool = False,
    extra_clearance_mm: float = 0.0,
):
    """Returns a vertical DIN 912 through-clearance bore + flush/plugged socket-head counterbore cutter (open upward at +Z)."""
    _, m3d = _import_mesh_libs()
    spec = load_hardware_spec()
    _, delta = _effective_delta(spec, nozzle_mm, material)
    s_key = size.upper()
    ch = spec["clearanceHolesMm"][s_key]
    cb = spec["socketHeadCounterboresMm"][s_key]
    segs = int(spec["circleMinSegments"])

    thru_r = (float(ch["free" if free_fit else "standard"]) + delta + extra_clearance_mm) * 0.5
    cb_r = (float(cb["counterboreDia"]) + delta + extra_clearance_mm) * 0.5
    cb_d = float(cb["depthPlugged" if plugged else "depthFlush"])
    if total_depth_mm <= cb_d:
        raise ValueError(f"total_depth_mm ({total_depth_mm}) must exceed counterbore depth ({cb_d})")

    thru = m3d.Manifold.cylinder(total_depth_mm + 1.0, thru_r, thru_r, segs).translate([0.0, 0.0, -0.5])
    head = m3d.Manifold.cylinder(cb_d + 0.5, cb_r, cb_r, segs).translate([0.0, 0.0, total_depth_mm - cb_d])
    return thru + head


def _write_outputs(out_3mf: Path, out_stl: Path, title: str, name: str, solid: Any) -> None:
    if str(REPO_ROOT / "tools") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "tools"))
    from model_io import write_3mf, write_binary_stl

    write_3mf(out_3mf, title, [(name, 0, solid)], neutral=True)
    write_binary_stl(out_stl, [solid])


def build_hardware_coupon(
    out_dir: Path,
    nozzle_mm: str = "0.4",
    material: str = "PLA",
    stem: str = "02_AD5M_Hardware_Coupon",
) -> dict[str, Any]:
    """Generates a zero-overhang, ultra-light (<15k tris) M2-M5 + N52 magnet test coupon centered on the 220x220 bed."""
    _, m3d = _import_mesh_libs()
    spec = load_hardware_spec()
    _, delta = _effective_delta(spec, nozzle_mm, material)
    segs = 32  # Clean circles while keeping total triangle count ultra-light for everyday laptops

    # Block: 104 x 48 x 11.5 mm (sits flat at Z=0, 0 deg overhangs, centered at 110, 110)
    W, D, H = 104.0, 48.0, 11.5
    block = m3d.Manifold.cube([W, D, H])
    # Orientation corner notch at (0, 0) = M2 / smallest end
    block = block - m3d.Manifold.cube([5.0, 5.0, H + 2.0]).translate([-1.0, -1.0, -0.5])

    # Row 1 (Y = 36): M2, M3, M4, M5 blind heat-set insert pockets (open at +Z, 0 deg overhangs!)
    # Plus tactile 1..4 raised pips along the front edge
    insert_sizes = [("M2", 14.0), ("M3", 36.0), ("M4", 60.0), ("M5", 86.0)]
    for idx, (sz, cx) in enumerate(insert_sizes, start=1):
        hs = spec["heatSetInsertBossesMm"][sz]
        hole_r = (float(hs["holeDia"]) + delta) * 0.5
        depth = min(float(hs["holeDepth"]), H - 1.5)
        hole = m3d.Manifold.cylinder(depth + 0.5, hole_r, hole_r, segs).translate([cx, 35.5, H - depth])
        # 0.5 mm chamfered lead-in at the top (45 deg, zero overhang!)
        lead_r = (float(hs["leadInDia"]) + delta) * 0.5
        lead = m3d.Manifold.cylinder(0.6, hole_r, lead_r, segs).translate([cx, 35.5, H - 0.55])
        block = block - hole - lead
        # Raised pip count marker (1=M2, 2=M3, 3=M4, 4=M5)
        sp = 2.6
        x0 = cx - 0.5 * (idx - 1) * sp
        for p in range(idx):
            block = block + m3d.Manifold.cube([1.4, 1.4, 1.0]).translate([x0 + p * sp - 0.7, 44.5, H])

    # Row 2 (Y = 23): M2, M3, M4, M5 through-clearance bores (with top flush counterbore)
    for sz, cx in insert_sizes:
        ch = spec["clearanceHolesMm"][sz]
        cb = spec["socketHeadCounterboresMm"][sz]
        thru_r = (float(ch["standard"]) + delta) * 0.5
        cb_r = (float(cb["counterboreDia"]) + delta) * 0.5
        cb_d = float(cb["depthFlush"])
        block = block - m3d.Manifold.cylinder(H + 2.0, thru_r, thru_r, segs).translate([cx, 23.0, -0.5])
        block = block - m3d.Manifold.cylinder(cb_d + 0.5, cb_r, cb_r, segs).translate([cx, 23.0, H - cb_d])

    # Row 3 (Y = 10): Captive M3 Hex Nut Trap + 6x3, 8x3, 10x3 Crush-Ribbed N52 Magnet Pockets (open at +Z!)
    m3_hex = spec["captiveHexNutTrapsMm"]["M3"]
    hex_af = float(m3_hex["pocketAf"]) + delta
    hex_d = float(m3_hex["pocketDepth"])
    block = block - _hex_prism(hex_af, hex_d + 0.5).translate([14.0, 10.5, H - hex_d])
    m3_thru = (float(spec["clearanceHolesMm"]["M3"]["standard"]) + delta) * 0.5
    block = block - m3d.Manifold.cylinder(H + 2.0, m3_thru, m3_thru, segs).translate([14.0, 10.5, -0.5])

    for mag_sz, cx in [("6x3", 36.0), ("8x3", 60.0), ("10x3", 86.0)]:
        mg = spec["embeddedN52MagnetsMm"][mag_sz]
        cutter = magnet_pocket_cutter(mag_sz, nozzle_mm=nozzle_mm, material=material, with_crush_ribs=True)
        block = block - cutter.translate([cx, 10.5, H - float(mg["pocketDepth"])])

    # Also add 1.75 mm filament shear-pin test hole (press + slip) at right end
    ap = spec["alignmentPinsMm"]["filament_175"]
    block = block - m3d.Manifold.cylinder(6.0, (float(ap["pressDia"]) + delta) * 0.5, (float(ap["pressDia"]) + delta) * 0.5, 24).translate([98.5, 31.0, H - 5.5])
    block = block - m3d.Manifold.cylinder(6.0, (float(ap["slipDia"]) + delta) * 0.5, (float(ap["slipDia"]) + delta) * 0.5, 24).translate([98.5, 17.0, H - 5.5])

    # Center cleanly on 220 x 220 bed
    coupon = block.translate([110.0 - W * 0.5, 110.0 - D * 0.5, 0.0])
    mesh = coupon.to_mesh()
    tri_count = int(len(mesh.tri_verts))

    out_dir.mkdir(parents=True, exist_ok=True)
    out_3mf = out_dir / f"{stem}.3mf"
    out_stl = out_dir / f"{stem}.stl"
    _write_outputs(out_3mf, out_stl, f"AD5M Pro Hidden Hardware Coupon ({nozzle_mm}mm {material})", "AD5M_Hardware_Coupon", coupon)

    return {
        "ok": coupon.status() == m3d.Error.NoError and coupon.volume() > 0,
        "nozzleMm": float(nozzle_mm),
        "material": _normalize_material(material),
        "effectiveOffsetMm": delta,
        "dimensionsMm": [W, D, H],
        "triangles": tri_count,
        "volumeCm3": round(float(coupon.volume()) / 1000.0, 2),
        "files": {"3mf": str(out_3mf), "stl": str(out_stl)},
        "features": [
            "Row 1 (1-4 raised dots): M2, M3, M4, M5 blind heat-set insert pockets with 0.5 mm chamfer lead-ins",
            "Row 2: M2, M3, M4, M5 DIN 912 through-clearance bores with flush socket-head counterbores",
            "Row 3: M3 captive hex nut trap + N52 6x3, 8x3, 10x3 crush-ribbed blind-press magnet pockets",
            "Right edge: 1.75 mm filament alignment pin press-fit (top) & slip-fit (bottom) test holes",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="FlashForge Adventurer 5M Pro Hidden M2-M5 & N52 Magnet Hardware Kit")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_spec = sub.add_parser("spec", help="Inspect hidden fastener & magnet dimensions (stdlib-only)")
    p_spec.add_argument("--nozzle", default="0.4", help="Installed nozzle diameter in mm (0.4 or 0.6)")
    p_spec.add_argument("--material", default="PLA", help="Filament material (PLA, PETG, PETG-CF, ASA, ABS)")
    p_spec.add_argument("--size", default=None, help="Optional screw size (M2, M2.5, M3, M4, M5)")
    p_spec.add_argument("--magnet", default=None, help="Optional magnet size (6x2, 6x3, 8x3, 10x3)")

    p_cp = sub.add_parser("coupon", help="Generate ready-to-print M2-M5 + N52 hardware test coupon (.3mf + .stl)")
    p_cp.add_argument("--out", type=Path, required=True, help="Output directory")
    p_cp.add_argument("--nozzle", default="0.4", help="Nozzle diameter in mm (0.4 or 0.6)")
    p_cp.add_argument("--material", default="PLA", help="Material (PLA, PETG, PETG-CF)")
    p_cp.add_argument("--stem", default="02_AD5M_Hardware_Coupon", help="Output filename stem")

    args = ap.parse_args()
    if args.cmd == "spec":
        out = query_spec(nozzle_mm=args.nozzle, material=args.material, size=args.size, magnet=args.magnet)
    else:
        out = build_hardware_coupon(args.out, nozzle_mm=args.nozzle, material=args.material, stem=args.stem)

    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
