#!/usr/bin/env python3
"""FlashForge Adventurer 5M Pro Starter Pack Generator (Standards-Valid 3MF + Binary STL).

Builds three zero-support, glue-free starter prints sized for the 220x220 mm bed:
  1. `00_FirstLayer_TestSquare_020mm` (100x100x0.20 mm single-layer adhesion & Z-offset check)
  2. `01_AD5M_FitCoupon` (labelled 1/2/3/4 dot markers for 0.15/0.20/0.25/0.30 mm clearances,
     orientation corner notch, and a generous-handle test peg)
  3. `AD5M_DropIn_Organizer` (honest 2-color drop-in desk organizer: Color A body + Color B
     stepped-lip drop-in lid + Color B seated divider — 0.00 mm vertical air gaps, zero supports!)

Reads custom clearances automatically from `printers/my_ad5m_pro.json` when present.
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

for _env_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_env_var, "1")
try:
    os.nice(10)
except (AttributeError, OSError):  # Windows has no os.nice.
    pass

import manifold3d as m3d
import numpy as np

BED_CX = 110.0
BED_CY = 110.0

COLORS = [
    ("ColorA_Ivory_PLA", "#EFECE4FF"),
    ("ColorB_Sage_Accent", "#94AA9BFF"),
]


def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> m3d.Manifold:
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def write_binary_stl(out_path: Path, solids: list[m3d.Manifold]) -> None:
    """Writes a standard binary STL readable directly by FlashPrint 5 & Flash Studio Desktop."""
    merged = solids[0]
    for s in solids[1:]:
        merged = merged + s
    mesh = merged.to_mesh()
    verts = np.asarray(mesh.vert_properties, dtype=np.float32)
    tris = np.asarray(mesh.tri_verts, dtype=np.uint32)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as fh:
        fh.write(b"Open 3D Print AI - FlashForge Adventurer 5M Pro Starter".ljust(80, b" "))
        fh.write(struct.pack("<I", len(tris)))
        for i0, i1, i2 in tris:
            v0, v1, v2 = verts[i0], verts[i1], verts[i2]
            n = np.cross(v1 - v0, v2 - v0)
            nl = float(np.linalg.norm(n))
            n = (n / nl) if nl > 1e-12 else np.zeros(3, dtype=np.float32)
            fh.write(struct.pack("<12fH", *n, *v0, *v1, *v2, 0))


def write_3mf(out_path: Path, title: str, parts: list[tuple[str, int, m3d.Manifold]]) -> None:
    """Writes a 3MF Core Specification compliant archive (OPC openxmlformats _rels + pid/pindex)."""
    mat_lines = [f'      <base name="{COLORS[i][0]}" displaycolor="{COLORS[i][1]}"/>' for i in range(len(COLORS))]
    obj_lines: list[str] = []
    build_lines: list[str] = []
    for idx, (name, color_idx, solid) in enumerate(parts, start=2):
        mesh = solid.to_mesh()
        verts = mesh.vert_properties
        tris = mesh.tri_verts
        v_lines = [f'          <vertex x="{verts[i, 0]:.4f}" y="{verts[i, 1]:.4f}" z="{verts[i, 2]:.4f}"/>' for i in range(len(verts))]
        t_lines = [f'          <triangle v1="{int(tris[i, 0])}" v2="{int(tris[i, 1])}" v3="{int(tris[i, 2])}"/>' for i in range(len(tris))]
        obj_lines.extend([
            f'    <object id="{idx}" type="model" name="{xml_escape(name)}" pid="1" pindex="{color_idx}">',
            "      <mesh>",
            "        <vertices>", *v_lines, "        </vertices>",
            "        <triangles>", *t_lines, "        </triangles>",
            "      </mesh>",
            "    </object>",
        ])
        build_lines.append(f'    <item objectid="{idx}"/>')

    model_xml = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        f'  <metadata name="Title">{xml_escape(title)}</metadata>',
        '  <resources>',
        '    <basematerials id="1">', *mat_lines, '    </basematerials>',
        *obj_lines,
        '  </resources>',
        '  <build>', *build_lines, '  </build>',
        '</model>',
    ])
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        '</Relationships>'
    )
    ct_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '</Types>'
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("3D/3dmodel.model", model_xml)


def build_first_layer_square(layer_h: float = 0.20) -> m3d.Manifold:
    """100x100 mm single-layer calibration patch centered on the 220x220 bed."""
    return box(BED_CX - 50.0, BED_CX + 50.0, BED_CY - 50.0, BED_CY + 50.0, 0.0, layer_h)


def build_fit_coupon() -> list[tuple[str, int, m3d.Manifold]]:
    """Labelled clearance coupon: 1/2/3/4 raised dots = 0.15/0.20/0.25/0.30 mm per side + orientation notch + handled peg."""
    block = box(0.0, 88.0, 0.0, 32.0, 0.0, 8.0)
    # Corner orientation notch at x=0, y=0 (marks tightest 0.15 mm slot end!)
    block = block - box(-1.0, 4.0, -1.0, 4.0, -0.5, 9.0)

    # 4 calibrated slots for a 10.00 x 10.00 mm test peg, each marked with 1..4 raised tactile pips on top
    clearances = [0.15, 0.20, 0.25, 0.30]
    for idx, clr in enumerate(clearances):
        cx = 13.0 + idx * 20.5
        w = 10.0 + 2.0 * clr
        block = block - box(cx - w * 0.5, cx + w * 0.5, 11.0, 21.0 + 2.0 * clr, -0.5, 9.0)
        # Raised tactile pips (1 dot = 0.15, 2 dots = 0.20, 3 dots = 0.25, 4 dots = 0.30)
        n_dots = idx + 1
        spacing = 3.2
        x_start = cx - 0.5 * (n_dots - 1) * spacing
        for d in range(n_dots):
            px = x_start + d * spacing
            block = block + box(px - 0.9, px + 0.9, 4.0, 5.8, 8.0, 9.2)

    # Test peg with comfortable finger handle (10.00 x 10.00 mm gauge shaft + 18 x 18 mm flat handle on bed)
    peg = box(0.0, 18.0, 0.0, 18.0, 0.0, 4.0) + box(4.0, 14.0, 4.0, 14.0, 4.0, 16.0)

    block_bed = block.translate([BED_CX - 44.0, BED_CY - 28.0, 0.0])
    peg_bed = peg.translate([BED_CX - 9.0, BED_CY + 14.0, 0.0])
    return [("AD5M_FitCoupon_Block", 0, block_bed), ("AD5M_FitCoupon_Peg", 0, peg_bed)]


def build_dropin_organizer(clr: float = 0.30) -> tuple[list[tuple[str, int, m3d.Manifold]], dict[str, list[tuple[str, int, m3d.Manifold]]]]:
    """Honest 2-color drop-in desk organizer: 0.00 mm vertical air gaps, zero supports, zero fake snap claims."""
    L, W, H = 120.0, 80.0, 46.0
    wall = 3.2
    floor_h = 3.2

    # Color A Body with full-height divider channels (0 deg overhangs + clean straight +Z drop-in!)
    body = box(0.0, L, 0.0, W, 0.0, H) - box(wall, L - wall, wall, W - wall, floor_h, H + 1.0)
    slot_w = 2.6 + 2.0 * clr
    body = body - box(L * 0.5 - slot_w * 0.5, L * 0.5 + slot_w * 0.5, wall - 1.2, W - wall + 1.2, floor_h, H + 1.0)

    # Color B Drop-In Divider — sits DIRECTLY on the body floor at z = floor_h (0.00 mm vertical gap!)
    div_w = 2.6
    divider = box(
        L * 0.5 - div_w * 0.5,
        L * 0.5 + div_w * 0.5,
        wall - 1.2 + clr,
        W - wall + 1.2 - clr,
        floor_h,
        H - 5.5,
    )

    # Color B Stepped-Lip Drop-In Lid — flat textured-PEI top face (0 deg overhangs when printed inverted!)
    # and outer flange rests DIRECTLY on the body rim at z = H (0.00 mm vertical gap!)
    lid_h = 3.6
    lip_h = 4.5
    lid_top = box(0.0, L, 0.0, W, H, H + lid_h)
    lid_lip = (
        box(wall + clr, L - wall - clr, wall + clr, W - wall - clr, H - lip_h, H)
        - box(wall + clr + 2.8, L - wall - clr - 2.8, wall + clr + 2.8, W - wall - clr - 2.8, H - lip_h - 0.5, H + 0.5)
    )
    lid = lid_top + lid_lip

    # Assembled preview centered on bed
    dx, dy = BED_CX - L * 0.5, BED_CY - W * 0.5
    assembled = [
        ("ColorA_Organizer_Body", 0, body.translate([dx, dy, 0.0])),
        ("ColorB_Organizer_Divider", 1, divider.translate([dx, dy, 0.0])),
        ("ColorB_Organizer_Lid", 1, lid.translate([dx, dy, 0.0])),
    ]

    # Plate 1: Color A Body upright (0 deg overhangs)
    plate_a = [("ColorA_Organizer_Body", 0, body.translate([dx, dy, 0.0]))]

    # Plate 2: Color B Lid inverted face-down (0 deg overhangs) + Divider flat on XY bed, well inside [5..215] mm
    lid_inv = lid.rotate([180.0, 0.0, 0.0])
    lbb = lid_inv.bounding_box()
    lid_bed = lid_inv.translate([BED_CX - 0.5 * (lbb[0] + lbb[3]), 20.0 - lbb[1], -lbb[2]])

    div_flat = divider.rotate([0.0, 90.0, 0.0])
    dbb = div_flat.bounding_box()
    div_bed = div_flat.translate([BED_CX - 0.5 * (dbb[0] + dbb[3]), 116.0 - dbb[1], -dbb[2]])
    plate_b = [("ColorB_Organizer_Lid", 1, lid_bed), ("ColorB_Organizer_Divider", 1, div_bed)]

    return assembled, {"Plate_01_ColorA_Body": plate_a, "Plate_02_ColorB_Lid_Divider": plate_b}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("out/ad5m_demo"))
    ap.add_argument("--printer", type=Path, default=None, help="Optional printer JSON to read calibrated clearances")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    repo_root = Path(__file__).resolve().parents[1]
    clr = 0.30
    for cand in [args.printer, repo_root / "printers/my_ad5m_pro.json", repo_root / "printers/flashforge_adventurer_5m_pro.json"]:
        if cand and cand.exists():
            data = json.loads(cand.read_text(encoding="utf-8"))
            clr = float(data.get("clearancesMm", {}).get("crossPolymerSliding", clr))
            break

    # 1. Single-layer first-layer test square
    sq = build_first_layer_square(0.20)
    write_3mf(args.out / "00_FirstLayer_TestSquare_020mm.3mf", "AD5M First-Layer Test Square (0.20 mm)", [("FirstLayer_TestSquare", 0, sq)])
    write_binary_stl(args.out / "00_FirstLayer_TestSquare_020mm.stl", [sq])

    # 2. Labelled Fit Test Coupon
    coupon = build_fit_coupon()
    write_3mf(args.out / "01_AD5M_FitCoupon.3mf", "AD5M Pro Labelled Fit Coupon (1-4 dots = 0.15..0.30 mm)", coupon)
    write_binary_stl(args.out / "01_AD5M_FitCoupon.stl", [p[2] for p in coupon])

    # 3. Drop-In Two-Color Organizer (0.00 mm vertical air gaps)
    assembled, plates = build_dropin_organizer(clr=clr)
    write_3mf(args.out / "AD5M_DropIn_Organizer_Assembled.3mf", "AD5M Drop-In Organizer (Assembled Preview)", assembled)
    for pname, parts in plates.items():
        write_3mf(args.out / f"{pname}.3mf", pname, parts)
        write_binary_stl(args.out / f"{pname}.stl", [p[2] for p in parts])

    contract = {
        "schemaVersion": 1,
        "project": "ad5m-starter-dropin-organizer",
        "clearanceUsedMm": clr,
        "assembledFile": "AD5M_DropIn_Organizer_Assembled.3mf",
        "kinematicSteps": [
            {
                "name": "Lift ColorB Lid straight up (+Z) off ColorA Body",
                "partName": "ColorB_Organizer_Lid",
                "againstParts": ["ColorA_Organizer_Body", "ColorB_Organizer_Divider"],
                "axis": [0.0, 0.0, 1.0],
                "travelMm": 35.0,
                "stepCount": 35,
            },
            {
                "name": "Lift ColorB Divider straight up (+Z) out of ColorA Body channels",
                "partName": "ColorB_Organizer_Divider",
                "againstParts": ["ColorA_Organizer_Body"],
                "axis": [0.0, 0.0, 1.0],
                "travelMm": 50.0,
                "stepCount": 40,
            },
        ],
    }
    (args.out / "contract.json").write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    print(f"EXPORT_OK: {args.out} (clearance={clr:.2f} mm; 3MF + STL + contract.json)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
