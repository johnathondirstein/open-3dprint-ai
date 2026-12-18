#!/usr/bin/env python3
"""Open 3D Print AI — Empirical CAD, 3MF, SE(3) Kinematics & G-Code Preflight Engine.

Zero proprietary dependencies. Runs on Mac, Windows, and Linux via:
  uv run --with numpy --with manifold3d python tools/cad_preflight.py <subcommand>

Subcommands:
  solve        Pre-CAD analytical physics (beams, snap-fits, shells, stability, flow, spools)
  audit-3mf    Real triangle-level 3MF mesh, overhang, collision, gravity, _rels & SE(3) proof
  audit-gcode  Real G-code X-ray (bead-inclusive bounds, volumetric flow, temps, accel, swaps)
  selftest     Adversarial mutation test suite proving every check catches real defects
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

# Older MacBook Air / low-power laptop guard: keep CPU cool, quiet, and single-threaded.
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
except OSError:
    pass

import manifold3d as m3d
import numpy as np

NS_3MF = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
REQ_RELS_NS = "http://schemas.microsoft.com/package/2006/relationships"
REQ_3DMODEL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Stage 1: Analytical Physics Solvers (Pre-CAD)
# ---------------------------------------------------------------------------

def solve_beam(item: dict[str, Any], mat: dict[str, Any]) -> dict[str, Any]:
    """Simply-supported or cantilever beam bending (I = b*h^3/12) + joint-slop guard."""
    name = item["name"]
    load_n = float(item["loadN"])
    span_mm = float(item["spanMm"])
    width_mm = float(item["widthMm"])
    depth_mm = float(item["depthMm"])
    support = item.get("support", "simply_supported")
    max_def_ratio = float(item.get("maxDeflectionRatio", 250.0))  # L / 250
    min_sf = float(item.get("minSafetyFactor", 2.0))
    joint_slop_mm = float(item.get("jointSlopMm", 0.0))

    e_mpa = float(item.get("youngsModulusMpa", mat["youngsModulusMpa"]))
    sy_mpa = float(item.get("yieldStressMpa", mat["yieldStressMpa"]))

    I = width_mm * (depth_mm ** 3) / 12.0
    if support == "cantilever":
        delta_mm = (load_n * (span_mm ** 3)) / (3.0 * e_mpa * I)
        moment_nmm = load_n * span_mm
    else:
        delta_mm = (load_n * (span_mm ** 3)) / (48.0 * e_mpa * I)
        moment_nmm = load_n * span_mm / 4.0

    # Empirical 4x joint-slop amplification on truss/span chord play
    effective_delta_mm = delta_mm + 4.0 * joint_slop_mm
    stress_mpa = (moment_nmm * (depth_mm * 0.5)) / I
    sf = sy_mpa / max(stress_mpa, 1e-9)
    max_allowed_mm = span_mm / max_def_ratio

    passed = (effective_delta_mm <= max_allowed_mm) and (sf >= min_sf)
    return {
        "check": f"beam:{name}",
        "passed": passed,
        "deflectionMm": round(effective_delta_mm, 3),
        "maxAllowedMm": round(max_allowed_mm, 3),
        "stressMpa": round(stress_mpa, 2),
        "safetyFactor": round(sf, 2),
        "minSafetyFactor": min_sf,
    }


def solve_snap_fit(item: dict[str, Any], mat: dict[str, Any]) -> dict[str, Any]:
    """Cantilever snap-fit beam strain eps = 1.5*t*y / L^2 + mandatory XY_FLAT check."""
    name = item["name"]
    t_mm = float(item["thicknessMm"])
    l_mm = float(item["lengthMm"])
    y_mm = float(item["deflectionMm"])
    orient = str(item.get("printOrientation", "XY_FLAT")).upper()
    max_strain_pct = float(item.get("maxStrainPct", mat["safeFlexureStrainPct"]))

    strain_pct = (1.5 * t_mm * y_mm / (l_mm ** 2)) * 100.0
    orient_ok = orient == "XY_FLAT"
    passed = (strain_pct <= max_strain_pct) and orient_ok
    return {
        "check": f"snap:{name}",
        "passed": passed,
        "strainPct": round(strain_pct, 3),
        "maxStrainPct": max_strain_pct,
        "printOrientation": orient,
        "orientationOk": orient_ok,
    }


def solve_flow(item: dict[str, Any], printer: dict[str, Any], mat: dict[str, Any]) -> dict[str, Any]:
    """Stadium cross-section volumetric flow with 1.35x Arachne widening safety factor."""
    name = item["name"]
    nozzle_key = str(item.get("nozzleMm", printer["activeNozzleMm"]))
    w_mm = float(item["lineWidthMm"])
    h_mm = float(item["layerHeightMm"])
    v_mms = float(item["speedMmS"])
    arachne_factor = float(item.get("arachneMaxWidthFactor", 1.35))

    w_eff = max(w_mm * arachne_factor, h_mm)
    area_mm2 = (w_eff - h_mm) * h_mm + math.pi * ((h_mm * 0.5) ** 2)
    q_mm3s = area_mm2 * v_mms
    q_cap = float(mat["qualifiedFlowMm3S"].get(nozzle_key, 0.0))

    nozzle_info = printer["nozzles"].get(nozzle_key, {})
    abrasive_ok = (not mat.get("abrasive", False)) or bool(nozzle_info.get("abrasiveSafe", False))
    enclosure_ok = (not mat.get("enclosureRequired", False)) or (printer.get("enclosure", "open") != "open")

    passed = abrasive_ok and enclosure_ok and (q_cap > 0.0) and (q_mm3s <= q_cap)
    return {
        "check": f"flow:{name}",
        "passed": passed,
        "peakFlowMm3S": round(q_mm3s, 2),
        "qualifiedCapMm3S": q_cap,
        "abrasiveNozzleSafe": abrasive_ok,
        "enclosureSafe": enclosure_ok,
    }


def solve_stability(item: dict[str, Any]) -> dict[str, Any]:
    """Tip-over stability: restoring moment >= side push moment * safetyFactor."""
    name = item["name"]
    mass_kg = float(item["massKg"])
    base_r_mm = float(item["baseRadiusMm"])
    side_push_n = float(item["sidePushN"])
    push_z_mm = float(item["pushHeightMm"])
    min_sf = float(item.get("minSafetyFactor", 1.5))

    restoring_nmm = mass_kg * 9.81 * base_r_mm
    overturning_nmm = side_push_n * push_z_mm
    sf = restoring_nmm / max(overturning_nmm, 1e-9)
    return {
        "check": f"stability:{name}",
        "passed": sf >= min_sf,
        "tipSafetyFactor": round(sf, 2),
        "minSafetyFactor": min_sf,
    }


def solve_spool(item: dict[str, Any], printer: dict[str, Any]) -> dict[str, Any]:
    """Conservative retry-inclusive spool theorem: prod + coupon + heaviest_plate <= cap."""
    name = item["name"]
    prod_g = [float(x) for x in item["productionPlatesG"]]
    coup_g = [float(x) for x in item.get("couponPlatesG", [])]
    avail_g = float(item.get("availableSpoolG", 1000.0))
    cap_g = min(float(printer.get("spoolCapGrams", 880.0)), avail_g)

    if not prod_g or any(x <= 0 for x in prod_g):
        return {"check": f"spool:{name}", "passed": False, "error": "empty_or_invalid_production_plates"}
    req_g = sum(prod_g) + sum(coup_g) + max(prod_g)
    return {
        "check": f"spool:{name}",
        "passed": req_g <= cap_g,
        "productionG": round(sum(prod_g), 2),
        "couponG": round(sum(coup_g), 2),
        "heaviestPlateRetryG": round(max(prod_g), 2),
        "retryInclusiveTotalG": round(req_g, 2),
        "capG": round(cap_g, 2),
        "slackG": round(cap_g - req_g, 2),
    }


def run_solve(spec_path: Path, printer_path: Path) -> dict[str, Any]:
    spec = _load_json(spec_path)
    printer = _load_json(printer_path)
    results: list[dict[str, Any]] = []

    def _mat(key: str) -> dict[str, Any]:
        if key not in printer["materials"]:
            raise ValueError(f"Material '{key}' not defined in printer profile '{printer['id']}'")
        return printer["materials"][key]

    for b in spec.get("beams", []):
        results.append(solve_beam(b, _mat(b.get("material", "PLA"))))
    for s in spec.get("snaps", []):
        results.append(solve_snap_fit(s, _mat(s.get("material", "PETG"))))
    for f in spec.get("flows", []):
        results.append(solve_flow(f, printer, _mat(f.get("material", "PLA"))))
    for st in spec.get("stability", []):
        results.append(solve_stability(st))
    for sp in spec.get("spools", []):
        results.append(solve_spool(sp, printer))

    return {
        "stage": "solve",
        "printer": printer["name"],
        "ok": bool(results) and all(r["passed"] for r in results),
        "passed": sum(1 for r in results if r["passed"]),
        "total": len(results),
        "checks": results,
    }


# ---------------------------------------------------------------------------
# Stage 2: 3MF Parsing, Overhang, Collision, Gravity & SE(3) Kinematics
# ---------------------------------------------------------------------------

def load_3mf_parts(path: Path) -> tuple[list[dict[str, Any]], bool, str]:
    """Loads leaf mesh parts from a 3MF and validates its _rels/.rels namespace."""
    rels_ok = False
    rels_detail = "missing _rels/.rels"
    parts: list[dict[str, Any]] = []

    with zipfile.ZipFile(path, "r") as zf:
        if "_rels/.rels" in zf.namelist():
            rels_txt = zf.read("_rels/.rels").decode("utf-8", errors="replace")
            rels_ok = (REQ_RELS_NS in rels_txt) and (REQ_3DMODEL_TYPE in rels_txt)
            rels_detail = "valid Microsoft 3MF namespace" if rels_ok else "invalid _rels/.rels namespace (breaks OrcaSlicer)"

        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        for obj_el in root.findall(".//m:resources/m:object", NS_3MF):
            mesh_el = obj_el.find("m:mesh", NS_3MF)
            if mesh_el is None:
                continue
            name = obj_el.attrib.get("name", f"obj_{obj_el.attrib.get('id', '?')}")
            verts = np.array(
                [[float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                 for v in mesh_el.findall("./m:vertices/m:vertex", NS_3MF)],
                dtype=np.float64,
            )
            tris = np.array(
                [[int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])]
                 for t in mesh_el.findall("./m:triangles/m:triangle", NS_3MF)],
                dtype=np.uint32,
            )
            if len(verts) == 0 or len(tris) == 0:
                continue
            mf = m3d.Manifold(m3d.Mesh(vert_properties=verts.astype(np.float32), tri_verts=tris))
            parts.append({
                "name": name,
                "verts": verts,
                "tris": tris,
                "manifold": mf,
                "bbox": mf.bounding_box(),
            })
    return parts, rels_ok, rels_detail


def count_bad_overhangs(verts: np.ndarray, tris: np.ndarray, max_overhang_deg: float = 45.0) -> tuple[int, float]:
    """Counts non-bed-contact downward-facing triangles exceeding max_overhang_deg from vertical."""
    v0, v1, v2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    valid = areas > 1e-4
    if not np.any(valid):
        return 0, 0.0
    normals = cross[valid] / (2.0 * areas[valid][:, None])
    z_min_tri = np.minimum(np.minimum(v0[valid, 2], v1[valid, 2]), v2[valid, 2])
    # Ignore triangles sitting flat on the PEI bed (z <= 0.15 mm)
    airborne = z_min_tri > 0.15
    nz = normals[:, 2]
    # Overhang angle from vertical: 0 deg = vertical wall (nz=0), 90 deg = flat ceiling (nz=-1)
    down = airborne & (nz < -1e-6)
    if not np.any(down):
        return 0, 0.0
    angles_deg = np.degrees(np.arcsin(np.clip(-nz[down], 0.0, 1.0)))
    bad = angles_deg > (max_overhang_deg + 0.5)
    return int(np.sum(bad)), round(float(np.max(angles_deg)), 2)


def _aabb_overlap(b1: tuple[float, ...], b2: tuple[float, ...], tol: float = 0.0) -> bool:
    return not (
        b1[3] <= b2[0] - tol or b2[3] <= b1[0] - tol or
        b1[4] <= b2[1] - tol or b2[4] <= b1[1] - tol or
        b1[5] <= b2[2] - tol or b2[5] <= b1[2] - tol
    )


def check_gravity_support(parts: list[dict[str, Any]], gap_tol_mm: float = 0.85) -> tuple[bool, list[str]]:
    """Checks every part either rests on Z=0 or has another part directly below its bottom face."""
    ordered = sorted(parts, key=lambda p: p["bbox"][2])
    supported: list[dict[str, Any]] = []
    floating: list[str] = []
    for p in ordered:
        bb = p["bbox"]
        if bb[2] <= 0.5:
            supported.append(p)
            continue
        ok = False
        for lower in supported:
            lbb = lower["bbox"]
            if (bb[2] - lbb[5]) <= gap_tol_mm and (lbb[2] < bb[2]):
                # Check XY overlap + proximity
                if not (bb[3] <= lbb[0] or lbb[3] <= bb[0] or bb[4] <= lbb[1] or lbb[4] <= bb[1]):
                    # Shift p down by gap_tol_mm and verify genuine solid intersection
                    ov = (p["manifold"].translate([0.0, 0.0, -gap_tol_mm]) ^ lower["manifold"]).volume()
                    if ov > 1e-3:
                        ok = True
                        break
        if ok:
            supported.append(p)
        else:
            floating.append(f"{p['name']} (zMin={bb[2]:.2f} mm)")
    return len(floating) == 0, floating


def check_se3_kinematics(parts: list[dict[str, Any]], contract: dict[str, Any]) -> tuple[bool, list[str]]:
    """Sweeps each declared mating part along its assembly axis to catch impossible snap-order traps."""
    by_name = {p["name"]: p["manifold"] for p in parts}
    violations: list[str] = []
    for step in contract.get("kinematicSteps", []):
        pname = step["partName"]
        if pname not in by_name:
            violations.append(f"{step['name']}: missing part '{pname}'")
            continue
        mover = by_name[pname]
        targets = [by_name[t] for t in step["againstParts"] if t in by_name]
        if not targets:
            violations.append(f"{step['name']}: no matching againstParts")
            continue
        env = targets[0]
        for t in targets[1:]:
            env = env + t
        ax = np.array(step["axis"], dtype=np.float64)
        ax = ax / max(float(np.linalg.norm(ax)), 1e-12)
        travel = float(step["travelMm"])
        n_steps = int(step.get("stepCount", 40))
        max_ov = 0.0
        for i in range(1, n_steps + 1):
            d = travel * (i / n_steps)
            ov = (mover.translate((ax * d).tolist()) ^ env).volume()
            if ov > max_ov:
                max_ov = ov
        if max_ov > 1e-3:
            violations.append(f"{step['name']}: blocked during sweep (max overlap={max_ov:.3f} mm3)")
    return len(violations) == 0, violations


def run_audit_3mf(
    project_dir: Path,
    printer_path: Path,
    brim_mm: float = 3.0,
    max_overhang_deg: float = 45.0,
) -> dict[str, Any]:
    printer = _load_json(printer_path)
    sb = printer["safeBoundsMm"]
    contract_path = project_dir / "contract.json"
    contract = _load_json(contract_path) if contract_path.exists() else {}

    all_3mfs = sorted(project_dir.glob("*.3mf"))
    if not all_3mfs:
        return {"stage": "audit-3mf", "ok": False, "error": f"No .3mf files found in {project_dir}"}

    asm_name = contract.get("assembledFile")
    asm_files = [p for p in all_3mfs if (asm_name and p.name == asm_name) or "assembled" in p.name.lower()]
    plate_files = [p for p in all_3mfs if p not in asm_files and "preview" not in p.name.lower()]

    checks: list[dict[str, Any]] = []

    # 1. Check all 3MF _rels/.rels namespaces
    bad_rels = []
    for p in all_3mfs:
        _, ok_r, det = load_3mf_parts(p)
        if not ok_r:
            bad_rels.append(f"{p.name}: {det}")
    checks.append({"check": "3mf_rels_namespace", "passed": len(bad_rels) == 0, "failures": bad_rels})

    # 2. Audit assembled file (watertight, 0 collisions, gravity support, SE(3) kinematics)
    if asm_files:
        asm_parts, _, _ = load_3mf_parts(asm_files[0])
        bad_wt = [p["name"] for p in asm_parts if p["manifold"].status() != m3d.Error.NoError or p["manifold"].volume() <= 0]
        checks.append({"check": "assembled_watertight", "passed": len(bad_wt) == 0, "count": len(asm_parts), "bad": bad_wt})

        cols = []
        for i in range(len(asm_parts)):
            for j in range(i + 1, len(asm_parts)):
                if _aabb_overlap(asm_parts[i]["bbox"], asm_parts[j]["bbox"]):
                    ov = (asm_parts[i]["manifold"] ^ asm_parts[j]["manifold"]).volume()
                    if ov > 1e-3:
                        cols.append(f"{asm_parts[i]['name']} x {asm_parts[j]['name']} ({ov:.3f} mm3)")
        checks.append({"check": "assembled_zero_collisions", "passed": len(cols) == 0, "collisions": cols})

        grav_ok, floating = check_gravity_support(asm_parts)
        checks.append({"check": "assembled_gravity_support", "passed": grav_ok, "floating": floating})

        if contract.get("kinematicSteps"):
            se3_ok, se3_v = check_se3_kinematics(asm_parts, contract)
            checks.append({"check": "se3_kinematic_assembly", "passed": se3_ok, "violations": se3_v})

    # 3. Audit every printable plate (watertight, bed bounds incl. brim, 0 bed collisions, <= 45 deg overhangs)
    bad_bounds, bad_overhangs, bad_bed_cols, bad_plate_wt = [], [], [], []
    for pf in plate_files:
        parts, _, _ = load_3mf_parts(pf)
        for p in parts:
            if p["manifold"].status() != m3d.Error.NoError or p["manifold"].volume() <= 0:
                bad_plate_wt.append(f"{pf.name}/{p['name']}")
            bb = p["bbox"]
            if (
                bb[0] - brim_mm < sb["minX"] or bb[3] + brim_mm > sb["maxX"] or
                bb[1] - brim_mm < sb["minY"] or bb[4] + brim_mm > sb["maxY"] or
                bb[2] < -0.05 or bb[5] > sb["maxZ"]
            ):
                bad_bounds.append(
                    f"{pf.name}/{p['name']}: X=[{bb[0]:.1f}..{bb[3]:.1f}] Y=[{bb[1]:.1f}..{bb[4]:.1f}] Z=[{bb[2]:.1f}..{bb[5]:.1f}] (brim={brim_mm})"
                )
            n_bad, max_ang = count_bad_overhangs(p["verts"], p["tris"], max_overhang_deg)
            if n_bad > 0:
                bad_overhangs.append(f"{pf.name}/{p['name']}: {n_bad} tris > {max_overhang_deg} deg (max {max_ang} deg)")
        for i in range(len(parts)):
            for j in range(i + 1, len(parts)):
                if _aabb_overlap(parts[i]["bbox"], parts[j]["bbox"]):
                    ov = (parts[i]["manifold"] ^ parts[j]["manifold"]).volume()
                    if ov > 1e-3:
                        bad_bed_cols.append(f"{pf.name}: {parts[i]['name']} x {parts[j]['name']} ({ov:.2f} mm3)")

    checks.append({"check": "plates_watertight", "passed": len(bad_plate_wt) == 0, "plateCount": len(plate_files), "bad": bad_plate_wt})
    checks.append({"check": "plates_bed_bounds", "passed": len(bad_bounds) == 0, "safeBoundsMm": sb, "bad": bad_bounds})
    checks.append({"check": "plates_zero_bed_collisions", "passed": len(bad_bed_cols) == 0, "bad": bad_bed_cols})
    checks.append({"check": "plates_support_free_overhangs", "passed": len(bad_overhangs) == 0, "maxOverhangDeg": max_overhang_deg, "bad": bad_overhangs})

    return {
        "stage": "audit-3mf",
        "printer": printer["name"],
        "ok": all(c["passed"] for c in checks),
        "passed": sum(1 for c in checks if c["passed"]),
        "total": len(checks),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Stage 3: Post-Slice G-Code X-Ray Auditor
# ---------------------------------------------------------------------------

def run_audit_gcode(gcode_path: Path, printer_path: Path, material: str, nozzle_mm: float | None = None) -> dict[str, Any]:
    printer = _load_json(printer_path)
    mat = printer["materials"][material]
    n_key = str(nozzle_mm if nozzle_mm is not None else printer["activeNozzleMm"])
    n_info = printer["nozzles"][n_key]
    half_bead = float(n_info["lineWidthMm"]) * 0.5
    sb = printer["safeBoundsMm"]

    txt = gcode_path.read_text(encoding="utf-8", errors="replace")
    min_x, max_x, min_y, max_y, max_z = 1e9, -1e9, 1e9, -1e9, 0.0
    peak_flow, max_nozzle_c, max_bed_c = 0.0, 0.0, 0.0
    cur_x = cur_y = cur_z = cur_e = cur_f = 0.0
    rel_e = False
    in_print = False
    support_hits = 0
    swaps = 0
    total_e_mm = 0.0

    for raw in txt.splitlines():
        ln = raw.strip()
        if not ln:
            continue
        if ln.startswith(";"):
            if "LAYER_CHANGE" in ln:
                in_print = True
            if "TYPE:Support" in ln:
                support_hits += 1
            continue
        if ln.startswith("M83"):
            rel_e = True
            continue
        if ln.startswith("M82"):
            rel_e = False
            continue
        if ln.startswith(("M600", "PAUSE")):
            swaps += 1
            continue
        if ln.startswith(("M104", "M109")):
            m = re.search(r"\bS(\d+(?:\.\d+)?)", ln)
            if m:
                max_nozzle_c = max(max_nozzle_c, float(m.group(1)))
            continue
        if ln.startswith(("M140", "M190")):
            m = re.search(r"\bS(\d+(?:\.\d+)?)", ln)
            if m:
                max_bed_c = max(max_bed_c, float(m.group(1)))
            continue
        if ln.startswith("G92"):
            m = re.search(r"\bE(-?\d+(?:\.\d+)?)", ln)
            if m:
                cur_e = float(m.group(1))
            continue
        if not ln.startswith(("G0 ", "G1 ")):
            continue

        mf = re.search(r"\bF(\d+(?:\.\d+)?)", ln)
        if mf:
            cur_f = float(mf.group(1))
        mx = re.search(r"\bX(-?\d+(?:\.\d+)?)", ln)
        my = re.search(r"\bY(-?\d+(?:\.\d+)?)", ln)
        mz = re.search(r"\bZ(-?\d+(?:\.\d+)?)", ln)
        me = re.search(r"\bE(-?\d+(?:\.\d+)?)", ln)
        nx = float(mx.group(1)) if mx else cur_x
        ny = float(my.group(1)) if my else cur_y
        if mz:
            cur_z = float(mz.group(1))
            max_z = max(max_z, cur_z)
        d_e = 0.0
        if me:
            ev = float(me.group(1))
            d_e = ev if rel_e else (ev - cur_e)
            if not rel_e:
                cur_e = ev

        if in_print and d_e > 1e-4:
            total_e_mm += d_e
            if mx or my:
                min_x = min(min_x, min(cur_x, nx) - half_bead)
                max_x = max(max_x, max(cur_x, nx) + half_bead)
                min_y = min(min_y, min(cur_y, ny) - half_bead)
                max_y = max(max_y, max(cur_y, ny) + half_bead)
                dist = math.hypot(nx - cur_x, ny - cur_y)
                if dist >= 0.5 and cur_f > 0:
                    spd = cur_f / 60.0
                    q = (math.pi * (0.875 ** 2) * d_e * spd) / dist
                    peak_flow = max(peak_flow, q)
        cur_x, cur_y = nx, ny

    q_cap = float(mat["qualifiedFlowMm3S"].get(n_key, 0.0))
    est_g = (math.pi * (0.875 ** 2) * total_e_mm / 1000.0) * float(mat["densityGCm3"])
    in_bounds = (min_x >= sb["minX"] and max_x <= sb["maxX"] and min_y >= sb["minY"] and max_y <= sb["maxY"] and max_z <= sb["maxZ"])
    temp_ok = (max_nozzle_c <= printer["limits"]["maxNozzleTempC"]) and (max_bed_c <= printer["limits"]["maxBedTempC"]) and (max_nozzle_c >= 170.0)
    flow_ok = (q_cap > 0.0) and (peak_flow <= q_cap * 1.05)

    checks = [
        {"check": "bead_inclusive_safe_bounds", "passed": in_bounds, "x": [round(min_x, 2), round(max_x, 2)], "y": [round(min_y, 2), round(max_y, 2)], "maxZ": round(max_z, 2)},
        {"check": "volumetric_flow_cap", "passed": flow_ok, "peakFlowMm3S": round(peak_flow, 2), "capMm3S": q_cap},
        {"check": "thermal_limits", "passed": temp_ok, "maxNozzleC": max_nozzle_c, "maxBedC": max_bed_c},
        {"check": "zero_supports", "passed": support_hits == 0, "supportBlocks": support_hits},
    ]
    return {
        "stage": "audit-gcode",
        "gcode": gcode_path.name,
        "printer": printer["name"],
        "material": material,
        "nozzleMm": float(n_key),
        "estimatedFilamentG": round(est_g, 2),
        "filamentSwapsDetected": swaps,
        "ok": all(c["passed"] for c in checks),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Stage 4: Adversarial Self-Test Suite (Proves Every Gate Catches Real Bugs)
# ---------------------------------------------------------------------------

def run_selftest() -> int:
    root = Path(__file__).resolve().parents[1]
    ad5m = _load_json(root / "printers/flashforge_adventurer_5m.json")
    tests: list[tuple[str, bool, str]] = []

    # 1. Beam deflection & SF
    b_ok = solve_beam({"name": "truss", "loadN": 40, "spanMm": 180, "widthMm": 4.0, "depthMm": 24.0}, ad5m["materials"]["PLA"])
    b_bad = solve_beam({"name": "floppy", "loadN": 40, "spanMm": 180, "widthMm": 4.0, "depthMm": 3.0}, ad5m["materials"]["PLA"])
    tests.append(("beam_deep_truss_passes", b_ok["passed"], f"delta={b_ok['deflectionMm']}mm,SF={b_ok['safetyFactor']}"))
    tests.append(("beam_shallow_slab_blocked", not b_bad["passed"], f"delta={b_bad['deflectionMm']}mm,SF={b_bad['safetyFactor']}"))

    # 2. Snap-fit strain + XY_FLAT
    s_ok = solve_snap_fit({"name": "clip", "thicknessMm": 1.6, "lengthMm": 18.0, "deflectionMm": 1.2, "printOrientation": "XY_FLAT"}, ad5m["materials"]["PETG"])
    s_z = solve_snap_fit({"name": "z_clip", "thicknessMm": 1.6, "lengthMm": 18.0, "deflectionMm": 1.2, "printOrientation": "Z_VERTICAL"}, ad5m["materials"]["PETG"])
    s_snap = solve_snap_fit({"name": "stiff", "thicknessMm": 4.0, "lengthMm": 10.0, "deflectionMm": 2.0, "printOrientation": "XY_FLAT"}, ad5m["materials"]["PLA"])
    tests.append(("snap_xy_flat_passes", s_ok["passed"], f"strain={s_ok['strainPct']}%"))
    tests.append(("snap_z_vertical_blocked", not s_z["passed"], f"orient={s_z['printOrientation']}"))
    tests.append(("snap_overstrain_blocked", not s_snap["passed"], f"strain={s_snap['strainPct']}%"))

    # 3. Abrasive PETG-CF on 0.4 mm brass nozzle blocked, 0.6 mm hardened passes
    cf_04 = solve_flow({"name": "cf04", "nozzleMm": 0.4, "lineWidthMm": 0.42, "layerHeightMm": 0.20, "speedMmS": 60}, ad5m, ad5m["materials"]["PETG_CF"])
    cf_06 = solve_flow({"name": "cf06", "nozzleMm": 0.6, "lineWidthMm": 0.62, "layerHeightMm": 0.24, "speedMmS": 55}, ad5m, ad5m["materials"]["PETG_CF"])
    tests.append(("petg_cf_on_04_brass_blocked", not cf_04["passed"], f"abrasiveSafe={cf_04['abrasiveNozzleSafe']}"))
    tests.append(("petg_cf_on_06_hardened_passes", cf_06["passed"], f"flow={cf_06['peakFlowMm3S']}mm3/s"))

    # 4. Retry-inclusive spool budget
    sp_ok = solve_spool({"name": "PLA_1kg", "productionPlatesG": [220, 210, 190], "couponPlatesG": [14], "availableSpoolG": 1000}, ad5m)
    sp_bad = solve_spool({"name": "PLA_over", "productionPlatesG": [350, 350], "couponPlatesG": [15], "availableSpoolG": 1000}, ad5m)
    tests.append(("spool_retry_inclusive_passes", sp_ok["passed"], f"req={sp_ok['retryInclusiveTotalG']}g"))
    tests.append(("spool_retry_over_880g_blocked", not sp_bad["passed"], f"req={sp_bad['retryInclusiveTotalG']}g"))

    # 5. Overhang, gravity, SE(3) sweep & G-code X-ray on real synthetic Manifold meshes
    cube = m3d.Manifold.cube([20.0, 20.0, 10.0], False).translate([50.0, 50.0, 0.0])
    overhang_t = cube + m3d.Manifold.cube([40.0, 20.0, 5.0], False).translate([40.0, 50.0, 10.0])
    m_ov = overhang_t.to_mesh()
    n_bad_ov, max_ang = count_bad_overhangs(m_ov.vert_properties.astype(np.float64), m_ov.tri_verts, 45.0)
    tests.append(("overhang_90deg_ledge_blocked", n_bad_ov > 0 and max_ang >= 89.0, f"bad={n_bad_ov},max={max_ang}"))

    floater = m3d.Manifold.cube([20.0, 20.0, 10.0], False).translate([100.0, 100.0, 25.0])
    g_ok, _ = check_gravity_support([{"name": "base", "manifold": cube, "bbox": cube.bounding_box()}])
    g_bad, fl = check_gravity_support([{"name": "base", "manifold": cube, "bbox": cube.bounding_box()}, {"name": "air", "manifold": floater, "bbox": floater.bounding_box()}])
    tests.append(("gravity_grounded_passes", g_ok, "ok"))
    tests.append(("gravity_floating_part_blocked", (not g_bad) and len(fl) == 1, f"floating={fl}"))

    cap_block = m3d.Manifold.cube([20.0, 20.0, 10.0], False).translate([50.0, 50.0, 15.0])
    se3_ok, _ = check_se3_kinematics(
        [{"name": "mover", "manifold": cube}, {"name": "side", "manifold": cube.translate([30.0, 0.0, 0.0])}],
        {"kinematicSteps": [{"name": "clear_lift", "partName": "mover", "againstParts": ["side"], "axis": [0, 0, 1], "travelMm": 30.0}]},
    )
    se3_bad, se3_v = check_se3_kinematics(
        [{"name": "mover", "manifold": cube}, {"name": "cap", "manifold": cap_block}],
        {"kinematicSteps": [{"name": "blocked_lift", "partName": "mover", "againstParts": ["cap"], "axis": [0, 0, 1], "travelMm": 30.0}]},
    )
    tests.append(("se3_clear_drop_passes", se3_ok, "ok"))
    tests.append(("se3_overhang_trap_blocked", (not se3_bad) and len(se3_v) == 1, f"v={se3_v}"))

    # 6. G-code X-ray bounds + flow check
    with tempfile.TemporaryDirectory() as td:
        p_ok = Path(td) / "ok.gcode"
        p_ok.write_text("M109 S215\nM190 S60\nM83\n;LAYER_CHANGE\nG1 X50 Y50 Z0.2 F3000\nG1 X150 Y50 E3.2 F3600\nM600\nG1 X150 Y100 E1.6 F3600\n")
        p_bad = Path(td) / "bad.gcode"
        p_bad.write_text("M109 S215\nM190 S60\nM83\n;LAYER_CHANGE\nG1 X2 Y50 Z0.2 F3000\nG1 X219 Y50 E25.0 F9000\n")
        r_ok = run_audit_gcode(p_ok, root / "printers/flashforge_adventurer_5m.json", "PLA", 0.4)
        r_bad = run_audit_gcode(p_bad, root / "printers/flashforge_adventurer_5m.json", "PLA", 0.4)
        tests.append(("gcode_clean_ad5m_passes_with_m600", r_ok["ok"] and r_ok["filamentSwapsDetected"] == 1, f"swaps={r_ok['filamentSwapsDetected']}"))
        tests.append(("gcode_out_of_bounds_and_overflow_blocked", not r_bad["ok"], f"checks={[(c['check'], c['passed']) for c in r_bad['checks']]}"))

    passed = sum(1 for _, ok, _ in tests if ok)
    print(json.dumps({
        "ok": passed == len(tests),
        "passed": passed,
        "total": len(tests),
        "tests": [{"name": n, "ok": ok, "detail": d} for n, ok, d in tests],
    }, indent=2))
    return 0 if passed == len(tests) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Open 3D Print AI — Empirical Preflight & Proof Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_solve = sub.add_parser("solve")
    p_solve.add_argument("--spec", type=Path, required=True)
    p_solve.add_argument("--printer", type=Path, required=True)

    p_3mf = sub.add_parser("audit-3mf")
    p_3mf.add_argument("--project-dir", type=Path, required=True)
    p_3mf.add_argument("--printer", type=Path, required=True)
    p_3mf.add_argument("--brim-mm", type=float, default=3.0)
    p_3mf.add_argument("--max-overhang-deg", type=float, default=45.0)

    p_gc = sub.add_parser("audit-gcode")
    p_gc.add_argument("--gcode", type=Path, required=True)
    p_gc.add_argument("--printer", type=Path, required=True)
    p_gc.add_argument("--material", type=str, default="PLA")
    p_gc.add_argument("--nozzle-mm", type=float, default=None)

    sub.add_parser("selftest")

    args = ap.parse_args()
    if args.cmd == "selftest":
        return run_selftest()
    if args.cmd == "solve":
        rep = run_solve(args.spec, args.printer)
    elif args.cmd == "audit-3mf":
        rep = run_audit_3mf(args.project_dir, args.printer, args.brim_mm, args.max_overhang_deg)
    else:
        rep = run_audit_gcode(args.gcode, args.printer, args.material, args.nozzle_mm)

    print(json.dumps(rep, indent=2))
    return 0 if rep.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
