#!/usr/bin/env python3
"""Open 3D Print AI — Empirical CAD, 3MF & Fail-Closed G-Code Preflight Engine.

- `solve` and `audit-gcode` use Python's standard library ONLY (zero installs, <0.05s).
- `audit-3mf` and `selftest` use lightweight `numpy` + `manifold3d` prebuilt wheels.
- Enforces single-threaded BLAS/OpenMP defaults and lowers priority where supported.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

# Keep older laptops cool & responsive.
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
except (AttributeError, OSError):  # Windows has no os.nice.
    pass

NS_3MF = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
# 3MF Core Specification (OPC Packaging) requires openxmlformats for _rels/.rels namespace:
REQ_RELS_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
REQ_3DMODEL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"

MATERIAL_ALIASES = {
    "PETG-CF": "PETG_CF",
    "PETG CF": "PETG_CF",
    "TPU 95A": "TPU_95A",
    "TPU-95A": "TPU_95A",
    "TPU": "TPU_95A",
    "MATTE PLA": "PLA",
    "PLA+": "PLA",
}


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_printer(path: Path) -> dict[str, Any]:
    profile = _load_json(path)
    # Accept a clearances-only local file without losing the base printer limits.
    if path.name == "my_ad5m_pro.json" and set(profile) == {"clearancesMm"}:
        base = _load_json(Path(__file__).resolve().parents[1] / "printers/flashforge_adventurer_5m_pro.json")
        base["clearancesMm"].update(profile["clearancesMm"])
        return base
    return profile


def _resolve_material(printer: dict[str, Any], raw_name: str) -> tuple[str, dict[str, Any]]:
    key = raw_name.strip().upper()
    key = MATERIAL_ALIASES.get(key, key.replace("-", "_").replace(" ", "_"))
    mats = printer.get("materials", {})
    if key not in mats:
        raise ValueError(f"Unsupported material '{raw_name}' for printer '{printer.get('name')}'. Known: {sorted(mats.keys())}")
    return key, mats[key]


def _import_mesh_libs():
    import manifold3d as m3d
    import numpy as np
    return np, m3d


# ---------------------------------------------------------------------------
# Stage 1: Analytical Physics Solvers (Pre-CAD — Standard Library Only)
# ---------------------------------------------------------------------------

def solve_beam(item: dict[str, Any], mat: dict[str, Any]) -> dict[str, Any]:
    """Simply-supported or cantilever beam bending (I = b*h^3/12) + joint-slop guard."""
    name = item["name"]
    load_n = float(item["loadN"])
    span_mm = float(item["spanMm"])
    width_mm = float(item["widthMm"])
    depth_mm = float(item["depthMm"])
    support = item.get("support", "simply_supported")
    max_def_ratio = float(item.get("maxDeflectionRatio", 250.0))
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
    """Stadium cross-section volumetric flow with 1.35x Arachne widening + active-nozzle hardware guard."""
    name = item["name"]
    raw_active = printer.get("activeNozzleMm")
    if raw_active is None:
        return {
            "check": f"flow:{name}",
            "passed": False,
            "error": "nozzle_unknown",
            "hint": "Confirm which quick-swap nozzle (0.4 or 0.6 mm) is physically installed before slicing.",
        }
    active_key = str(raw_active)
    req_key = str(item.get("nozzleMm", active_key))
    swap_confirmed = item.get("nozzleSwapConfirmed") is True
    nozzle_matches_installed = (req_key == active_key) or swap_confirmed

    w_mm = float(item["lineWidthMm"])
    h_mm = float(item["layerHeightMm"])
    v_mms = float(item["speedMmS"])
    arachne_factor = float(item.get("arachneMaxWidthFactor", 1.35))

    w_eff = max(w_mm * arachne_factor, h_mm)
    area_mm2 = (w_eff - h_mm) * h_mm + math.pi * ((h_mm * 0.5) ** 2)
    q_mm3s = area_mm2 * v_mms
    q_cap = float(mat["qualifiedFlowMm3S"].get(req_key, 0.0))

    nozzle_info = printer["nozzles"].get(req_key, {})
    abrasive_ok = (not mat.get("abrasive", False)) or bool(nozzle_info.get("abrasiveSafe", False))
    enclosure_ok = (not mat.get("enclosureRequired", False)) or (printer.get("enclosure") != "open")

    passed = (q_cap > 0.0) and (q_mm3s <= q_cap) and abrasive_ok and enclosure_ok and nozzle_matches_installed
    return {
        "check": f"flow:{name}",
        "passed": passed,
        "activeNozzleMm": float(active_key),
        "requestedNozzleMm": float(req_key),
        "nozzleMatchesInstalled": nozzle_matches_installed,
        "peakFlowMm3S": round(q_mm3s, 2),
        "qualifiedCapMm3S": q_cap,
        "abrasiveNozzleSafe": abrasive_ok,
        "enclosureSafe": enclosure_ok,
    }


def solve_hardware(item: dict[str, Any], printer: dict[str, Any], mat: dict[str, Any]) -> dict[str, Any]:
    """Validates hidden M2-M5 fastener & N52 magnet safety (ferromagnetic nozzle + hot-bed demagnetization)."""
    name = item["name"]
    kind = str(item.get("kind", "magnet")).lower()
    issues: list[str] = []

    if kind == "magnet":
        mode = str(item.get("mode", "blind_mating_press")).lower()
        retained = bool(item.get("hasCrushRibs", False)) or bool(item.get("usesCaGlue", False))
        bed_c = float(mat.get("bedC", 60.0))
        z_above_bed = float(item.get("heightAboveBedMm", 10.0))
        if mode == "pause_embed" and not retained:
            issues.append(
                "Unretained pause_embed magnet risks jumping onto the 5M Pro nozzle; use blind_mating_press or add crush ribs + CA glue"
            )
        if bed_c >= 75.0 and z_above_bed < 5.0 and not bool(item.get("highTempGrade", False)):
            issues.append(
                f"Plain N52 magnet at Z={z_above_bed:.1f} mm over {bed_c:.0f} C bed risks demagnetization (keep >= 5.0 mm above >= 75 C bed)"
            )
    elif kind in ("screw", "insert"):
        nozzle_mm = float(item.get("nozzleMm", printer.get("activeNozzleMm") or 0.4))
        req_skin = 1.6 if nozzle_mm >= 0.6 else 1.2
        min_skin = float(item.get("showSkinBehindBossMm", req_skin))
        if min_skin < req_skin:
            issues.append(f"Show skin behind blind boss ({min_skin:.2f} mm) is below {req_skin:.2f} mm minimum for {nozzle_mm:.1f} mm nozzle")

    return {
        "check": f"hardware:{name}",
        "passed": len(issues) == 0,
        "kind": kind,
        "issues": issues,
    }


def solve_stability(item: dict[str, Any]) -> dict[str, Any]:
    """Tip-over margin under lateral push at height h_push with base support radius R_base."""
    name = item["name"]
    mass_kg = float(item["totalMassKg"])
    r_base_mm = float(item["supportRadiusMm"])
    push_n = float(item["lateralForceN"])
    push_h_mm = float(item["forceHeightMm"])
    min_sf = float(item.get("minTipSafetyFactor", 1.5))

    m_restore = mass_kg * 9.81 * r_base_mm
    m_overturn = push_n * push_h_mm
    sf = m_restore / max(m_overturn, 1e-9)
    return {
        "check": f"stability:{name}",
        "passed": sf >= min_sf,
        "tipSafetyFactor": round(sf, 2),
        "minSafetyFactor": min_sf,
    }


def _lookup_shelf_grams(spool_id: str, shelf_path: Path | None) -> float | None:
    if shelf_path is None or not shelf_path.exists():
        return None
    try:
        data = _load_json(shelf_path)
    except Exception:
        return None
    target = spool_id.strip().lower()
    for sp in data.get("spools", []):
        if str(sp.get("id", "")).strip().lower() == target and sp.get("remainingG") is not None:
            return float(sp["remainingG"])
    return None


def solve_spool_budget(
    item: dict[str, Any],
    printer: dict[str, Any],
    shelf_path: Path | None = None,
) -> dict[str, Any]:
    """Retry-inclusive spool budget: m_prod + m_coupon + max(m_plate) <= min(cap, available)."""
    spool_id = item["spoolId"]
    plates_g = [float(x) for x in item["productionPlatesG"]]
    coupons_g = [float(x) for x in item.get("couponPlatesG", [])]
    source = "spec_default"
    if "availableSpoolG" in item and item["availableSpoolG"] is not None:
        avail_g = float(item["availableSpoolG"])
        source = "spec"
    else:
        shelf_g = _lookup_shelf_grams(spool_id, shelf_path)
        if shelf_g is not None:
            avail_g = shelf_g
            source = "filament_shelf"
        else:
            avail_g = 1000.0
    cap_g = min(float(printer.get("spoolCapGrams", 880.0)), avail_g)

    prod_sum = sum(plates_g)
    coupon_sum = sum(coupons_g)
    retry_g = max(plates_g) if plates_g else 0.0
    required_g = prod_sum + coupon_sum + retry_g
    return {
        "check": f"spool:{spool_id}",
        "passed": required_g <= cap_g,
        "productionG": round(prod_sum, 1),
        "couponG": round(coupon_sum, 1),
        "heaviestPlateRetryG": round(retry_g, 1),
        "retryInclusiveTotalG": round(required_g, 1),
        "availableSpoolG": round(avail_g, 1),
        "availableSource": source,
        "capG": round(cap_g, 1),
        "slackG": round(cap_g - required_g, 1),
    }


def run_solve(spec_path: Path, printer_path: Path, shelf_path: Path | None = None) -> dict[str, Any]:
    spec = _load_json(spec_path)
    printer = _load_printer(printer_path)
    default_shelf = shelf_path if shelf_path is not None else (Path(__file__).resolve().parents[1] / "my_filament_shelf.json")
    results: list[dict[str, Any]] = []

    for b in spec.get("beams", []):
        _, mat = _resolve_material(printer, b.get("material", "PLA"))
        results.append(solve_beam(b, mat))
    for s in spec.get("snaps", []):
        _, mat = _resolve_material(printer, s.get("material", "PETG"))
        results.append(solve_snap_fit(s, mat))
    for fl in spec.get("flows", []):
        _, mat = _resolve_material(printer, fl.get("material", "PLA"))
        results.append(solve_flow(fl, printer, mat))
    for hw in spec.get("hardware", []):
        _, mat = _resolve_material(printer, hw.get("material", "PLA"))
        results.append(solve_hardware(hw, printer, mat))
    for st in spec.get("stability", []):
        results.append(solve_stability(st))
    for sp in spec.get("spools", []):
        results.append(solve_spool_budget(sp, printer, shelf_path=default_shelf))

    return {
        "stage": "solve",
        "printer": printer["name"],
        "ok": bool(results) and all(r["passed"] for r in results),
        "passed": sum(1 for r in results if r["passed"]),
        "total": len(results),
        "checks": results,
    }


# ---------------------------------------------------------------------------
# Stage 2: Standards-Compliant 3MF Parsing, Overhang, Collision & Kinematics
# ---------------------------------------------------------------------------

def _parse_transform_3x4(attr: str | None) -> tuple[float, ...] | None:
    if not attr:
        return None
    vals = [float(x) for x in attr.strip().split()]
    if len(vals) != 12:
        raise ValueError(f"Invalid 3MF transform attribute (expected 12 floats, got {len(vals)})")
    return tuple(vals)


def _apply_transform(verts, xf: tuple[float, ...] | None):
    if xf is None:
        return verts
    np, _ = _import_mesh_libs()
    m00, m01, m02, m10, m11, m12, m20, m21, m22, m30, m31, m32 = xf
    mat = np.array([[m00, m01, m02], [m10, m11, m12], [m20, m21, m22]], dtype=np.float64)
    shift = np.array([m30, m31, m32], dtype=np.float64)
    return verts @ mat + shift


def load_3mf_parts(path: Path) -> tuple[list[dict[str, Any]], bool, str]:
    """Loads build-referenced mesh parts from a 3MF and validates 3MF Core Spec OPC compliance."""
    np, m3d = _import_mesh_libs()
    spec_errors: list[str] = []
    parts: list[dict[str, Any]] = []

    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        model_entry = "3D/3dmodel.model"

        if "_rels/.rels" not in names:
            spec_errors.append("missing _rels/.rels")
        else:
            try:
                rels_root = ET.fromstring(zf.read("_rels/.rels"))
            except ET.ParseError as exc:
                spec_errors.append(f"malformed _rels/.rels XML: {exc}")
                rels_root = None
            if rels_root is not None:
                if rels_root.tag != f"{{{REQ_RELS_NS}}}Relationships":
                    spec_errors.append(f"wrong _rels/.rels namespace '{rels_root.tag}' (expected '{REQ_RELS_NS}')")
                found_target = None
                for rel in rels_root.findall(f"{{{REQ_RELS_NS}}}Relationship"):
                    if rel.attrib.get("Type") == REQ_3DMODEL_TYPE:
                        found_target = rel.attrib.get("Target", "").lstrip("/")
                        break
                if not found_target:
                    spec_errors.append("missing 3dmodel Relationship Type in _rels/.rels")
                elif found_target not in names:
                    spec_errors.append(f"_rels/.rels points to missing model '{found_target}'")
                else:
                    model_entry = found_target

        if model_entry not in names:
            spec_errors.append(f"missing {model_entry}")
            return parts, False, "; ".join(spec_errors)

        root = ET.fromstring(zf.read(model_entry))
        unit = root.attrib.get("unit", "millimeter").lower()
        if unit != "millimeter":
            spec_errors.append(f"unsupported 3MF unit '{unit}' (expected 'millimeter')")

        objects_by_id: dict[str, ET.Element] = {}
        for obj_el in root.findall("./m:resources/m:object", NS_3MF):
            oid = obj_el.attrib.get("id")
            if oid:
                objects_by_id[oid] = obj_el

        build_items = root.findall("./m:build/m:item", NS_3MF)
        if not build_items:
            spec_errors.append("empty <build> section (zero printable items)")

        def emit_object(oid: str, xf_stack: list[tuple[float, ...]], depth: int = 0) -> None:
            if depth > 8:
                spec_errors.append(f"component nesting too deep at object id={oid}")
                return
            obj_el = objects_by_id.get(oid)
            if obj_el is None:
                spec_errors.append(f"build/component references missing object id={oid}")
                return
            mesh_el = obj_el.find("m:mesh", NS_3MF)
            if mesh_el is not None:
                tris_els = mesh_el.findall("./m:triangles/m:triangle", NS_3MF)
                uses_tri_mat = any(("p1" in t.attrib or "pid" in t.attrib) for t in tris_els)
                if uses_tri_mat and ("pid" not in obj_el.attrib or "pindex" not in obj_el.attrib):
                    spec_errors.append(
                        f"object id={oid} ('{obj_el.attrib.get('name', oid)}') uses triangle materials without object-level pid/pindex defaults"
                    )
                verts = np.array(
                    [[float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                     for v in mesh_el.findall("./m:vertices/m:vertex", NS_3MF)],
                    dtype=np.float64,
                )
                tris = np.array(
                    [[int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])]
                     for t in tris_els],
                    dtype=np.uint32,
                )
                if len(verts) > 0 and len(tris) > 0:
                    for xf in xf_stack:
                        verts = _apply_transform(verts, xf)
                    mf = m3d.Manifold(m3d.Mesh(vert_properties=verts.astype(np.float32), tri_verts=tris))
                    parts.append({
                        "name": obj_el.attrib.get("name", f"obj_{oid}"),
                        "verts": verts,
                        "tris": tris,
                        "manifold": mf,
                        "bbox": mf.bounding_box(),
                    })
            comps_el = obj_el.find("m:components", NS_3MF)
            if comps_el is not None:
                for comp in comps_el.findall("./m:component", NS_3MF):
                    cid = comp.attrib.get("objectid")
                    cxf = _parse_transform_3x4(comp.attrib.get("transform"))
                    next_stack = ([cxf] if cxf else []) + xf_stack
                    if cid:
                        emit_object(cid, next_stack, depth + 1)

        for item in build_items:
            oid = item.attrib.get("objectid")
            ixf = _parse_transform_3x4(item.attrib.get("transform"))
            if oid:
                emit_object(oid, [ixf] if ixf else [], 0)

    if not parts:
        spec_errors.append("no non-empty mesh objects referenced by <build>")

    ok = len(spec_errors) == 0
    return parts, ok, ("valid 3MF Core Spec OPC archive" if ok else "; ".join(spec_errors))


def count_bad_overhangs(verts, tris, max_overhang_deg: float = 45.0) -> tuple[int, float]:
    """Counts non-bed-contact downward-facing triangles exceeding max_overhang_deg from vertical."""
    np, _ = _import_mesh_libs()
    v0, v1, v2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    valid = areas > 1e-4
    if not np.any(valid):
        return 0, 0.0
    normals = cross[valid] / (2.0 * areas[valid][:, None])
    # A triangle only lies flat on the bed if ALL 3 vertices are at Z <= 0.15 mm (catches tilted wedges!)
    z_max_tri = np.maximum(np.maximum(v0[valid, 2], v1[valid, 2]), v2[valid, 2])
    airborne = z_max_tri > 0.15
    nz = normals[:, 2]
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


def _find_aabb_overlap_pairs(parts: list[dict[str, Any]], tol: float = 0.0) -> list[tuple[int, int]]:
    """Sweep-and-prune sorted-X broadphase to skip non-overlapping part pairs quickly."""
    order = sorted(range(len(parts)), key=lambda idx: parts[idx]["bbox"][0])
    pairs: list[tuple[int, int]] = []
    for pos_a in range(len(order)):
        ia = order[pos_a]
        ba = parts[ia]["bbox"]
        for pos_b in range(pos_a + 1, len(order)):
            ib = order[pos_b]
            bb = parts[ib]["bbox"]
            if bb[0] > ba[3] + tol:
                break
            if _aabb_overlap(ba, bb, tol=tol):
                pairs.append((ia, ib) if ia < ib else (ib, ia))
    return pairs


def check_gravity_support(parts: list[dict[str, Any]], gap_tol_mm: float = 0.15) -> tuple[bool, list[str]]:
    """Checks every part either rests on Z=0 or directly contacts another supported part below it."""
    ordered = sorted(parts, key=lambda p: p["bbox"][2])
    supported: list[dict[str, Any]] = []
    floating: list[str] = []
    for p in ordered:
        bb = p["bbox"]
        if bb[2] <= 0.15:
            supported.append(p)
            continue
        ok = False
        for lower in supported:
            lbb = lower["bbox"]
            if (bb[2] - lbb[5]) <= gap_tol_mm and (lbb[2] < bb[2]):
                if not (bb[3] <= lbb[0] or lbb[3] <= bb[0] or bb[4] <= lbb[1] or lbb[4] <= bb[1]):
                    ov = (p["manifold"].translate([0.0, 0.0, -gap_tol_mm]) ^ lower["manifold"]).volume()
                    if ov > 1e-3:
                        ok = True
                        break
        if ok:
            supported.append(p)
        else:
            floating.append(f"{p['name']} (zMin={bb[2]:.2f} mm)")
    return len(floating) == 0, floating


def check_linear_assembly_clearance(parts: list[dict[str, Any]], contract: dict[str, Any]) -> tuple[bool, list[str]]:
    """Sampled straight-line translation clearance check along declared assembly axes."""
    np, _ = _import_mesh_libs()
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
            violations.append(f"{step['name']}: blocked during linear sweep (max overlap={max_ov:.3f} mm3)")
    return len(violations) == 0, violations


def run_audit_3mf(
    project_dir: Path,
    printer_path: Path,
    brim_mm: float = 3.0,
    max_overhang_deg: float = 45.0,
) -> dict[str, Any]:
    _, m3d = _import_mesh_libs()
    printer = _load_printer(printer_path)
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

    # Single-parse 3MF cache: parse every archive ONCE (halves CPU & RAM on lightweight laptops)
    parsed_cache: dict[Path, tuple[list[dict[str, Any]], bool, str]] = {}
    bad_spec = []
    for p in all_3mfs:
        parsed = load_3mf_parts(p)
        parsed_cache[p] = parsed
        if not parsed[1]:
            bad_spec.append(f"{p.name}: {parsed[2]}")
    checks.append({"check": "3mf_core_spec_compliance", "passed": len(bad_spec) == 0, "failures": bad_spec})

    if asm_files:
        asm_parts, _, _ = parsed_cache[asm_files[0]]
        bad_wt = [p["name"] for p in asm_parts if p["manifold"].status() != m3d.Error.NoError or p["manifold"].volume() <= 0]
        checks.append({"check": "assembled_watertight", "passed": len(asm_parts) > 0 and len(bad_wt) == 0, "count": len(asm_parts), "bad": bad_wt})

        cols = []
        for i, j in _find_aabb_overlap_pairs(asm_parts):
            ov = (asm_parts[i]["manifold"] ^ asm_parts[j]["manifold"]).volume()
            if ov > 1e-3:
                cols.append(f"{asm_parts[i]['name']} x {asm_parts[j]['name']} ({ov:.3f} mm3)")
        checks.append({"check": "assembled_zero_collisions", "passed": len(cols) == 0, "collisions": cols})

        grav_ok, floating = check_gravity_support(asm_parts)
        checks.append({"check": "assembled_gravity_support", "passed": len(asm_parts) > 0 and grav_ok, "floating": floating})

        if contract.get("kinematicSteps"):
            se3_ok, se3_v = check_linear_assembly_clearance(asm_parts, contract)
            checks.append({"check": "linear_assembly_clearance", "passed": se3_ok, "violations": se3_v})

    bad_bounds, bad_overhangs, bad_bed_cols, bad_plate_wt = [], [], [], []
    if not plate_files:
        bad_plate_wt.append("no printable plate .3mf files found")
    for pf in plate_files:
        parts, _, _ = parsed_cache[pf]
        if not parts:
            bad_plate_wt.append(f"{pf.name}: zero mesh parts")
            continue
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
        for i, j in _find_aabb_overlap_pairs(parts):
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
# Stage 3: Streaming Fail-Closed Post-Slice G-Code Diagnostic (Stdlib Only)
# ---------------------------------------------------------------------------

def run_audit_gcode(gcode_path: Path, printer_path: Path, material: str, nozzle_mm: float | None = None,
                    origin: str = "corner") -> dict[str, Any]:
    """Streaming, fail-closed G-code diagnostic (zero external packages, low RAM)."""
    printer = _load_printer(printer_path)
    mat_key, mat = _resolve_material(printer, material)
    n_key = str(nozzle_mm if nozzle_mm is not None else printer["activeNozzleMm"])
    if n_key not in printer["nozzles"] or origin not in ("corner", "center"):
        return {"stage": "audit-gcode", "ok": False, "error": "Unsupported nozzle or coordinate origin"}
    n_info = printer["nozzles"][n_key]
    nozzle_headers: set[str] = set()
    material_headers: set[str] = set()
    half_bead = float(n_info["lineWidthMm"]) * 0.5
    sb = dict(printer["safeBoundsMm"])
    if origin == "center":
        for axis in ("X", "Y"):
            for edge in ("min", "max"):
                sb[edge + axis] -= printer["bedMm"][axis.lower()] / 2
    lim = printer["limits"]

    min_x, max_x = math.inf, -math.inf
    min_y, max_y = math.inf, -math.inf
    min_z, max_z = math.inf, -math.inf
    peak_flow, peak_speed_mms, max_accel, max_nozzle_c, max_bed_c = 0.0, 0.0, 0.0, 0.0, 0.0
    cur_x = cur_y = cur_z = cur_e = cur_f = 0.0
    rel_e = False
    rel_xyz = False
    deposition_moves = 0
    support_hits = 0
    prime_tower_hits = 0
    unsupported_motion: list[str] = []
    pause_cmds = {"M25": 0, "M600": 0, "PAUSE": 0, "M0": 0}
    total_e_mm = 0.0

    with gcode_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            ln = raw.strip()
            if not ln:
                continue
            if ln.startswith(";"):
                low = ln.lower()
                key, _, value = low[1:].partition("=")
                if key.strip() == "nozzle_diameter":
                    nozzle_headers.add(value.strip())
                if key.strip() == "filament_type":
                    material_headers.add(value.strip().upper())
                if ("type:support" in low) or ("feature: support" in low) or ("type: support" in low):
                    support_hits += 1
                if ("prime tower" in low) or ("wipe tower" in low):
                    prime_tower_hits += 1
                continue
            # Strip inline comments
            code = ln.split(";", 1)[0].strip()
            if not code:
                continue
            head = code.split(None, 1)[0].upper()

            if head == "M83":
                rel_e = True
                continue
            if head == "M82":
                rel_e = False
                continue
            if head == "G91":
                rel_xyz = True
                continue
            if head == "G90":
                rel_xyz = False
                continue
            if head in ("G2", "G3"):
                if len(unsupported_motion) < 5:
                    unsupported_motion.append(f"arc command {head} not audited for XY bounds")
                continue
            if head in pause_cmds:
                pause_cmds[head] += 1
                continue
            if head in ("M104", "M109"):
                m = re.search(r"\bS(\d+(?:\.\d+)?)", code)
                if m:
                    max_nozzle_c = max(max_nozzle_c, float(m.group(1)))
                continue
            if head in ("M140", "M190"):
                m = re.search(r"\bS(\d+(?:\.\d+)?)", code)
                if m:
                    max_bed_c = max(max_bed_c, float(m.group(1)))
                continue
            if head == "M204":
                for tag in ("P", "S", "T"):
                    m = re.search(rf"\b{tag}(\d+(?:\.\d+)?)", code)
                    if m:
                        max_accel = max(max_accel, float(m.group(1)))
                continue
            if head == "G92":
                m = re.search(r"\bE(-?\d+(?:\.\d+)?)", code)
                if m:
                    cur_e = float(m.group(1))
                continue
            if head not in ("G0", "G1"):
                continue

            mf = re.search(r"\bF(\d+(?:\.\d+)?)", code)
            if mf:
                cur_f = float(mf.group(1))
            mx = re.search(r"\bX(-?\d+(?:\.\d+)?)", code)
            my = re.search(r"\bY(-?\d+(?:\.\d+)?)", code)
            mz = re.search(r"\bZ(-?\d+(?:\.\d+)?)", code)
            me = re.search(r"\bE(-?\d+(?:\.\d+)?)", code)

            nx = (cur_x + float(mx.group(1))) if (mx and rel_xyz) else (float(mx.group(1)) if mx else cur_x)
            ny = (cur_y + float(my.group(1))) if (my and rel_xyz) else (float(my.group(1)) if my else cur_y)
            nz = (cur_z + float(mz.group(1))) if (mz and rel_xyz) else (float(mz.group(1)) if mz else cur_z)

            d_e = 0.0
            if me:
                ev = float(me.group(1))
                d_e = ev if rel_e else (ev - cur_e)
                if not rel_e:
                    cur_e = ev

            if d_e > 1e-4 and (mx or my):
                deposition_moves += 1
                total_e_mm += d_e
                min_x = min(min_x, min(cur_x, nx) - half_bead)
                max_x = max(max_x, max(cur_x, nx) + half_bead)
                min_y = min(min_y, min(cur_y, ny) - half_bead)
                max_y = max(max_y, max(cur_y, ny) + half_bead)
                min_z = min(min_z, min(cur_z, nz))
                max_z = max(max_z, max(cur_z, nz))
                dist = math.hypot(nx - cur_x, ny - cur_y)
                if dist >= 0.05 and cur_f > 0:
                    spd = cur_f / 60.0
                    peak_speed_mms = max(peak_speed_mms, spd)
                    q = (math.pi * (0.875 ** 2) * d_e * spd) / dist
                    peak_flow = max(peak_flow, q)
            cur_x, cur_y, cur_z = nx, ny, nz

    has_deposition = deposition_moves > 0
    q_cap = float(mat["qualifiedFlowMm3S"].get(n_key, 0.0))
    est_g = (math.pi * (0.875 ** 2) * total_e_mm / 1000.0) * float(mat["densityGCm3"])
    in_bounds = (
        has_deposition
        and min_x >= sb["minX"] and max_x <= sb["maxX"]
        and min_y >= sb["minY"] and max_y <= sb["maxY"]
        and min_z >= -0.05 and max_z <= sb["maxZ"]
    )
    temp_ok = (max_nozzle_c <= lim["maxNozzleTempC"]) and (max_bed_c <= lim["maxBedTempC"]) and (max_nozzle_c >= 170.0)
    flow_ok = has_deposition and (q_cap > 0.0) and (peak_flow <= q_cap * 1.05)
    speed_accel_ok = (peak_speed_mms <= lim["maxTravelSpeedMmS"]) and (max_accel <= lim["maxAccelMmS2"])

    # Missing metadata stays visible. Conflicting or multi-value headers need review.
    nozzle_ok = all(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v) and float(v) == float(n_key) for v in nozzle_headers)
    material_ok = all(MATERIAL_ALIASES.get(v, v.replace("-", "_").replace(" ", "_")) == mat_key for v in material_headers)
    expected_pause = printer.get("singleNozzleColorChange", {}).get("gcodeCommand")
    checks = [
        {"check": "no_conflicting_profile_headers", "passed": nozzle_ok and material_ok,
         "nozzleHeaders": sorted(nozzle_headers), "materialHeaders": sorted(material_headers)},
        {"check": "pause_commands", "passed": all(not count or cmd == expected_pause for cmd, count in pause_cmds.items()),
         "expected": expected_pause},
        {"check": "non_empty_deposition", "passed": has_deposition, "depositionMoves": deposition_moves},
        {"check": "supported_motion_semantics", "passed": len(unsupported_motion) == 0, "issues": unsupported_motion},
        {
            "check": "bead_inclusive_safe_bounds",
            "passed": in_bounds,
            "x": [round(min_x, 2), round(max_x, 2)] if has_deposition else None,
            "y": [round(min_y, 2), round(max_y, 2)] if has_deposition else None,
            "z": [round(min_z, 2), round(max_z, 2)] if has_deposition else None,
        },
        {"check": "volumetric_flow_cap", "passed": flow_ok, "peakFlowMm3S": round(peak_flow, 2), "capMm3S": q_cap},
        {"check": "speed_and_accel_limits", "passed": speed_accel_ok, "peakSpeedMmS": round(peak_speed_mms, 1), "maxAccelMmS2": round(max_accel, 1)},
        {"check": "thermal_limits", "passed": temp_ok, "maxNozzleC": max_nozzle_c, "maxBedC": max_bed_c},
        {"check": "zero_supports_and_prime_tower", "passed": support_hits == 0 and prime_tower_hits == 0, "supportBlocks": support_hits, "primeTowerBlocks": prime_tower_hits},
    ]
    return {
        "stage": "audit-gcode",
        "origin": origin,
        "diagnosticNote": "Includes purge lines. Check origin, missing headers, installed nozzle, spool temperatures and final layers in your slicer. Machine limits do not validate material settings.",
        "gcode": gcode_path.name,
        "printer": printer["name"],
        "material": mat_key,
        "nozzleMm": float(n_key),
        "estimatedFilamentG": round(est_g, 2),
        "pauseCommands": pause_cmds,
        "ok": all(c["passed"] for c in checks),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Stage 4: Adversarial Self-Test (Proves Every Defect Is Caught!)
# ---------------------------------------------------------------------------

def run_selftest() -> dict[str, Any]:
    np, m3d = _import_mesh_libs()
    printers_dir = Path(__file__).resolve().parents[1] / "printers"
    p_pro = _load_json(printers_dir / "flashforge_adventurer_5m_pro.json")
    p_open = _load_json(printers_dir / "flashforge_adventurer_5m.json")
    p_gen = _load_json(printers_dir / "generic_single_nozzle.json")
    tests: list[dict[str, Any]] = []

    def rec(name: str, ok: bool, detail: str = "") -> None:
        tests.append({"name": name, "ok": bool(ok), "detail": detail})

    # 1. All 3 printer profiles parse and have PLA + PETG
    rec("all_three_printer_profiles_valid", all("PLA" in p["materials"] and "PETG" in p["materials"] for p in (p_pro, p_open, p_gen)))

    # 2. Beam stiffness I = b*h^3/12
    pla = p_pro["materials"]["PLA"]
    petg = p_pro["materials"]["PETG"]
    b_good = solve_beam({"name": "truss", "loadN": 30, "spanMm": 180, "widthMm": 6, "depthMm": 24, "minSafetyFactor": 2.5}, pla)
    b_bad = solve_beam({"name": "slab", "loadN": 30, "spanMm": 180, "widthMm": 6, "depthMm": 3, "minSafetyFactor": 2.5}, pla)
    rec("beam_deep_truss_passes", b_good["passed"], f"delta={b_good['deflectionMm']}mm")
    rec("beam_shallow_slab_blocked", not b_bad["passed"], f"delta={b_bad['deflectionMm']}mm")

    # 3. Snap-fit strain + XY_FLAT anisotropy guard
    s_good = solve_snap_fit({"name": "ok", "thicknessMm": 2.0, "lengthMm": 15.0, "deflectionMm": 1.0, "printOrientation": "XY_FLAT"}, petg)
    s_z = solve_snap_fit({"name": "z_peel", "thicknessMm": 2.0, "lengthMm": 15.0, "deflectionMm": 1.0, "printOrientation": "Z_VERTICAL"}, petg)
    rec("snap_xy_flat_passes", s_good["passed"])
    rec("snap_z_vertical_blocked", not s_z["passed"])

    # 4. Active-nozzle abrasive guard & recommended 0.6mm PLA/PETG speeds pass own solver
    _, cf = _resolve_material(p_pro, "PETG-CF")
    f_unswapped = solve_flow({"name": "cf_unswapped", "nozzleMm": 0.6, "lineWidthMm": 0.62, "layerHeightMm": 0.24, "speedMmS": 60}, p_pro, cf)
    f_swapped = solve_flow({"name": "cf_swapped", "nozzleMm": 0.6, "nozzleSwapConfirmed": True, "lineWidthMm": 0.62, "layerHeightMm": 0.24, "speedMmS": 60}, p_pro, cf)
    f_pla06 = solve_flow({"name": "pla06", "nozzleMm": 0.6, "nozzleSwapConfirmed": True, "lineWidthMm": 0.62, "layerHeightMm": 0.24, "speedMmS": 95}, p_pro, pla)
    f_petg06 = solve_flow({"name": "petg06", "nozzleMm": 0.6, "nozzleSwapConfirmed": True, "lineWidthMm": 0.62, "layerHeightMm": 0.24, "speedMmS": 70}, p_pro, petg)
    rec("cf_blocked_when_active_nozzle_04", not f_unswapped["passed"])
    rec("cf_passes_with_confirmed_06_hardened", f_swapped["passed"])
    rec("pro_06_pla_recommended_speed_passes", f_pla06["passed"], f"flow={f_pla06['peakFlowMm3S']}")
    rec("pro_06_petg_recommended_speed_passes", f_petg06["passed"], f"flow={f_petg06['peakFlowMm3S']}")

    # 5. Retry-inclusive spool budget
    sp_ok = solve_spool_budget({"spoolId": "S1", "productionPlatesG": [220, 210, 200], "couponPlatesG": [14]}, p_pro)
    sp_bad = solve_spool_budget({"spoolId": "S2", "productionPlatesG": [350, 350], "couponPlatesG": [15]}, p_pro)
    rec("spool_retry_inclusive_passes", sp_ok["passed"])
    rec("spool_retry_over_880g_blocked", not sp_bad["passed"])

    # 6. Overhang check catches a 90 degree ledge
    ledge = m3d.Manifold.cube([20, 20, 10]) + m3d.Manifold.cube([40, 20, 5]).translate([0, 0, 10])
    lm = ledge.to_mesh()
    nb, ma = count_bad_overhangs(np.array(lm.vert_properties, dtype=np.float64), np.array(lm.tri_verts, dtype=np.uint32))
    rec("overhang_90deg_ledge_blocked", nb > 0 and ma >= 89.0, f"bad={nb},max={ma}")

    # 7. Gravity catches 0.30 mm floating air gap (no sloppy 0.85 mm loophole!)
    p_base = m3d.Manifold.cube([30, 30, 10])
    p_seat = m3d.Manifold.cube([20, 20, 10]).translate([5, 5, 10.0])
    p_gap = m3d.Manifold.cube([20, 20, 10]).translate([5, 5, 10.30])
    ok_g, _ = check_gravity_support([{"name": "b", "manifold": p_base, "bbox": p_base.bounding_box()}, {"name": "s", "manifold": p_seat, "bbox": p_seat.bounding_box()}])
    ok_gap, fl_gap = check_gravity_support([{"name": "b", "manifold": p_base, "bbox": p_base.bounding_box()}, {"name": "g", "manifold": p_gap, "bbox": p_gap.bounding_box()}])
    rec("gravity_seated_passes", ok_g)
    rec("gravity_030mm_airgap_blocked", not ok_gap, f"floating={fl_gap}")

    # 8. Linear assembly clearance check catches overhang trap
    c_wall = m3d.Manifold.cube([20, 20, 20]) + m3d.Manifold.cube([20, 20, 5]).translate([20, 0, 15])
    c_plug = m3d.Manifold.cube([18, 18, 10]).translate([21, 1, 0])
    ok_k_bad, _ = check_linear_assembly_clearance(
        [{"name": "wall", "manifold": c_wall}, {"name": "plug", "manifold": c_plug}],
        {"kinematicSteps": [{"name": "blocked_lift", "partName": "plug", "againstParts": ["wall"], "axis": [0, 0, 1], "travelMm": 20, "stepCount": 20}]},
    )
    rec("linear_sweep_overhang_trap_blocked", not ok_k_bad)

    # 9. Fail-closed G-code diagnostics catch EVERY Astra Ultra adversarial input
    pro_path = printers_dir / "flashforge_adventurer_5m_pro.json"
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        # Clean valid print
        g_ok = tdir / "ok.gcode"
        g_ok.write_text("M104 S215\nM140 S60\nM83\nG90\nG1 Z0.2 F1200\nG1 X50 Y50 F6000\nG1 X150 Y50 E4.2 F4800\nM25\nG1 X150 Y100 E2.1 F4800\n", encoding="utf-8")
        r_ok = run_audit_gcode(g_ok, pro_path, "PLA", nozzle_mm=0.4)
        rec("gcode_clean_pro_passes", r_ok["ok"])

        # Empty heating-only job MUST FAIL
        g_empty = tdir / "empty.gcode"
        g_empty.write_text("M104 S215\nM140 S60\nG28\n", encoding="utf-8")
        rec("gcode_empty_job_blocked", not run_audit_gcode(g_empty, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # Out-of-bounds WITHOUT ;LAYER_CHANGE MUST FAIL
        g_oob = tdir / "oob.gcode"
        g_oob.write_text("M104 S215\nM140 S60\nM83\nG90\nG1 Z0.2\nG1 X100 Y100\nG1 X240 Y100 E5.0 F3000\n", encoding="utf-8")
        rec("gcode_oob_without_layer_comment_blocked", not run_audit_gcode(g_oob, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # Relative G91 OOB MUST FAIL
        g_rel = tdir / "rel.gcode"
        g_rel.write_text("M104 S215\nM140 S60\nM83\nG90\nG1 X180 Y100 Z0.2\nG91\nG1 X50 E2.0 F3000\n", encoding="utf-8")
        rec("gcode_g91_relative_oob_blocked", not run_audit_gcode(g_rel, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # Arc G2 MUST FAIL CLOSED
        g_arc = tdir / "arc.gcode"
        g_arc.write_text("M104 S215\nM140 S60\nM83\nG90\nG1 X50 Y50 Z0.2\nG2 X100 Y50 I25 J0 E2.0 F3000\n", encoding="utf-8")
        rec("gcode_arc_g2_fails_closed", not run_audit_gcode(g_arc, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # Negative Z extrusion MUST FAIL
        g_negz = tdir / "negz.gcode"
        g_negz.write_text("M104 S215\nM140 S60\nM83\nG90\nG1 X50 Y50 Z-3.0\nG1 X100 Y50 E2.0 F3000\n", encoding="utf-8")
        rec("gcode_negative_z_blocked", not run_audit_gcode(g_negz, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # Orca `; FEATURE: Support` comment MUST FAIL
        g_sup = tdir / "sup.gcode"
        g_sup.write_text("M104 S215\nM140 S60\nM83\nG90\n; FEATURE: Support\nG1 X50 Y50 Z0.2\nG1 X100 Y50 E2.0 F3000\n", encoding="utf-8")
        rec("gcode_feature_support_comment_blocked", not run_audit_gcode(g_sup, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # Excessive speed (700 mm/s) MUST FAIL
        g_fast = tdir / "fast.gcode"
        g_fast.write_text("M104 S215\nM140 S60\nM83\nG90\nG1 X50 Y50 Z0.2\nG1 X100 Y50 E0.5 F42000\n", encoding="utf-8")
        rec("gcode_excessive_speed_blocked", not run_audit_gcode(g_fast, pro_path, "PLA", nozzle_mm=0.4)["ok"])

        # 10. Shelf-backed spool budget integration
        shelf_file = tdir / "shelf.json"
        shelf_file.write_text(json.dumps({"schemaVersion": 1, "spools": [{"id": "pla-black", "remainingG": 300.0}]}), encoding="utf-8")
        sp_shelf_fail = solve_spool_budget({"spoolId": "pla-black", "productionPlatesG": [220], "couponPlatesG": [15]}, p_pro, shelf_path=shelf_file)
        sp_shelf_pass = solve_spool_budget({"spoolId": "pla-black", "productionPlatesG": [120], "couponPlatesG": [15]}, p_pro, shelf_path=shelf_file)
        rec("spool_shelf_blocks_short_roll", not sp_shelf_fail["passed"] and sp_shelf_fail["availableSource"] == "filament_shelf")
        rec("spool_shelf_passes_sufficient_roll", sp_shelf_pass["passed"] and sp_shelf_pass["availableSource"] == "filament_shelf")

    # 11. Hidden hardware & ferromagnetic magnet safety guards + nozzle_unknown fail-closed
    hw_loose = solve_hardware({"name": "loose_mag", "kind": "magnet", "mode": "pause_embed"}, p_pro, pla)
    hw_hot = solve_hardware({"name": "hot_mag", "kind": "magnet", "mode": "blind_mating_press", "heightAboveBedMm": 2.0}, p_pro, petg)
    hw_ok = solve_hardware({"name": "press_mag", "kind": "magnet", "mode": "blind_mating_press", "hasCrushRibs": True, "heightAboveBedMm": 8.0}, p_pro, petg)
    rec("hardware_loose_pause_magnet_blocked", not hw_loose["passed"])
    rec("hardware_hot_bed_n52_blocked", not hw_hot["passed"])
    rec("hardware_blind_press_magnet_passes", hw_ok["passed"])

    p_no_nozzle = {**p_pro, "activeNozzleMm": None}
    f_unknown = solve_flow({"name": "nozzle_unset", "lineWidthMm": 0.42, "layerHeightMm": 0.20, "speedMmS": 80}, p_no_nozzle, pla)
    rec("flow_unknown_nozzle_fails_closed", not f_unknown["passed"] and f_unknown.get("error") == "nozzle_unknown")

    # 12. Hardware spec covers both 0.4 & 0.6 mm + mirrored SKILL.md parity + ready_to_print passes audit
    repo_root = Path(__file__).resolve().parents[1]
    hw_spec = _load_json(repo_root / "printers" / "hardware_spec_ad5m.json")
    rec("hardware_spec_04_and_06_present", "0.4" in hw_spec.get("nozzleProfiles", {}) and "0.6" in hw_spec.get("nozzleProfiles", {}))

    s_agents = (repo_root / ".agents/skills/cad-print-preflight/SKILL.md").read_bytes()
    s_gemini = (repo_root / ".gemini/skills/cad-print-preflight/SKILL.md").read_bytes()
    rec("mirrored_skill_files_byte_identical", s_agents == s_gemini)

    rtp_dir = repo_root / "examples" / "ready_to_print"
    rtp_audit = run_audit_3mf(rtp_dir, pro_path)
    max_rtp_tris = 0
    for f3 in sorted(rtp_dir.glob("*.3mf")):
        pts, _, _ = load_3mf_parts(f3)
        for pt in pts:
            max_rtp_tris = max(max_rtp_tris, int(len(pt["tris"])))
    rec("ready_to_print_starter_pack_passes_audit", rtp_audit["ok"] and max_rtp_tris <= 25000, f"maxTris={max_rtp_tris}")

    passed = sum(1 for t in tests if t["ok"])
    return {"ok": passed == len(tests), "passed": passed, "total": len(tests), "tests": tests}


def main() -> int:
    ap = argparse.ArgumentParser(description="Open 3D Print AI — Empirical CAD, 3MF & G-Code Preflight Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_solve = sub.add_parser("solve", help="Stage 1: Pre-CAD analytical physics solver")
    p_solve.add_argument("--spec", type=Path, required=True)
    p_solve.add_argument("--printer", type=Path, required=True)
    p_solve.add_argument("--shelf", type=Path, default=None, help="Optional filament shelf JSON")

    p_3mf = sub.add_parser("audit-3mf", help="Stage 2: 3MF Core Spec, bounds, overhang, collision & assembly check")
    p_3mf.add_argument("--project-dir", type=Path, required=True)
    p_3mf.add_argument("--printer", type=Path, required=True)
    p_3mf.add_argument("--brim-mm", type=float, default=3.0)
    p_3mf.add_argument("--max-overhang-deg", type=float, default=45.0)

    p_gc = sub.add_parser("audit-gcode", help="Stage 3: Streaming fail-closed G-code diagnostic")
    p_gc.add_argument("--gcode", type=Path, required=True)
    p_gc.add_argument("--printer", type=Path, required=True)
    p_gc.add_argument("--material", type=str, default="PLA")
    p_gc.add_argument("--origin", choices=("corner", "center"), default="corner")
    p_gc.add_argument("--nozzle-mm", type=float, default=None)

    sub.add_parser("selftest", help="Adversarial mutation test suite")

    args = ap.parse_args()
    if args.cmd == "solve":
        out = run_solve(args.spec, args.printer, shelf_path=args.shelf)
    elif args.cmd == "audit-3mf":
        out = run_audit_3mf(args.project_dir, args.printer, args.brim_mm, args.max_overhang_deg)
    elif args.cmd == "audit-gcode":
        out = run_audit_gcode(args.gcode, args.printer, args.material, args.nozzle_mm, origin=args.origin)
    else:
        out = run_selftest()

    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
