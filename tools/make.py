# /// script
# requires-python = "==3.12.*"
# dependencies = ["manifold3d>=3.5.3,<4", "numpy>=2,<3", "pillow>=11,<13"]
# ///
"""Build one trusted local design. No printer connection or slicing."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import tempfile

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import manifold3d as m
import numpy as np

from cad_preflight import run_audit_3mf
from model_io import write_3mf, write_binary_stl
from render_preview import thumbnail

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "printers/flashforge_adventurer_5m_pro.json"


def check_solid(name, solid):
    if not isinstance(solid, m.Manifold) or solid.status() != m.Error.NoError or solid.is_empty():
        raise ValueError(f"{name}: expected a closed, non-empty Manifold")
    if not np.isfinite(solid.bounding_box()).all() or not np.isfinite(solid.volume()) or solid.volume() <= 0:
        raise ValueError(f"{name}: invalid size or volume")
    if sum(body.volume() > 0 for body in solid.decompose()) != 1:
        raise ValueError(f"{name}: disconnected pieces. Join them or return separate named parts.")


def check_stl(path, solid):
    """Read the actual bytes back and reconstruct a solid from the stored facets."""
    blob = path.read_bytes()
    count = int.from_bytes(blob[80:84], "little")
    if len(blob) != 84 + 50 * count or count != solid.num_tri():
        raise ValueError(f"{path.name}: incomplete STL")
    triangles = np.ndarray((count, 3, 3), "<f4", blob, 96, (50, 12, 4))
    points, ids = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    imported = m.Manifold(m.Mesh(np.ascontiguousarray(points), ids.astype(np.uint32).reshape(-1, 3)))
    check_solid(path.name, imported)
    if not np.allclose(imported.bounding_box(), solid.bounding_box(), atol=0.001, rtol=0):
        raise ValueError(f"{path.name}: dimensions changed during STL export")
    return hashlib.sha256(blob).hexdigest()


def make(source: Path, output_root: Path) -> dict:
    if source.suffix != ".py" or not source.is_file() or source.stem in (".", ".."):
        raise ValueError("Provide a trusted Python design with a build() function")
    # Keep the source for each revision, even if the next edit changes the design.
    code = source.read_bytes()
    namespace = runpy.run_path(str(source))
    if not callable(namespace.get("build")):
        raise ValueError("Define build() returning a Manifold or a dictionary of named parts")
    model = namespace["build"]()
    parts = model if isinstance(model, dict) else {source.stem: model}
    angles = namespace.get("PRINT_ROTATIONS", {})
    if not parts or not isinstance(angles, dict) or not angles.keys() <= parts.keys():
        raise ValueError("Provide named parts and only use their names in PRINT_ROTATIONS")
    for name, solid in parts.items():
        if not isinstance(name, str) or not re.fullmatch(r"[\w -]{1,64}", name):
            raise ValueError("Use simple names containing letters, digits, spaces, underscores or hyphens")
        check_solid(name, solid)
    if source.read_bytes() != code:
        raise ValueError("Design changed during the build. Try again.")

    base = output_root / source.stem
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        stage = Path(tmp) / "revision"
        stage.mkdir()
        (stage / "design.py").write_bytes(code)
        lowest = min(s.bounding_box()[2] for s in parts.values())
        assembly = [(n, i % 2, s.translate([0, 0, -lowest])) for i, (n, s) in enumerate(parts.items())]
        assembled = stage / "assembled.3mf"
        write_3mf(assembled, source.stem, assembly)
        thumbnail(assembled, stage / "preview.png")

        plates = []
        for i, (name, solid) in enumerate(parts.items(), 1):
            turned = solid.rotate(angles.get(name, (0, 0, 0)))
            x, y, z, x1, y1, z1 = turned.bounding_box()
            placed = turned.translate((110 - (x + x1) / 2, 110 - (y + y1) / 2, -z))
            vertices = placed.to_mesh()
            faces = vertices.vert_properties[vertices.tri_verts, 2]
            if not np.any(np.all(np.abs(faces) < 0.001, axis=1)):
                raise ValueError(f"{name}: no flat face touching the bed. Change print orientation.")
            stem = f"{i:02d}-{name.strip()}"
            # The auditor reserves 'preview' and 'assembled' in filenames.
            if any(word in stem.lower() for word in ("preview", "assembled")):
                stem = f"{i:02d}-part"
            write_3mf(stage / f"{stem}.3mf", name, [(name, 0, placed)], neutral=True)
            stl = stage / f"{stem}.stl"
            write_binary_stl(stl, [placed])
            plates.append({"stl": stl.name, "3mf": f"{stem}.3mf", "sha256": check_stl(stl, placed),
                           "sizeMm": [round(v, 3) for v in (x1 - x, y1 - y, z1 - z)], "triangles": placed.num_tri()})

        audit = run_audit_3mf(stage, PROFILE)
        if not audit["ok"]:
            failed = [c for c in audit["checks"] if not c["passed"]]
            raise ValueError("Model needs revision before handoff: " + json.dumps(failed))
        assembled.unlink()  # Keep the picture, never offer the assembled layout for slicing.
        report = {"plates": plates, "audit": audit}
        (stage / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        revision = 1
        while (base / f"v{revision}").exists():
            revision += 1
        destination = base / f"v{revision}"
        stage.rename(destination)
    return {"folder": str(destination.resolve()), "preview": "preview.png", "plates": plates,
            "geometryChecksPassed": audit["passed"], "sliced": False, "printed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(make(args.design, ROOT / "out"), indent=2))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Build stopped. {exc}\n")
