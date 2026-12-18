"""Shared millimetre mesh writers for one-nozzle slicers."""
from __future__ import annotations

import struct
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape, quoteattr

import manifold3d as m3d
import numpy as np

COLORS = [
    ("ColorA_Ivory_PLA", "#EFECE4FF"),
    ("ColorB_Sage_Accent", "#94AA9BFF"),
]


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
        fh.write(b"Open 3D Print AI - FlashForge Adventurer 5M Pro".ljust(80, b" "))
        fh.write(struct.pack("<I", len(tris)))
        # STL uses float32 triangles, a unit normal and a two-byte attribute.
        record = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])
        for start in range(0, len(tris), 4096):
            v = verts[tris[start:start + 4096]]
            n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
            lengths = np.linalg.norm(n, axis=1)
            if not np.all(np.isfinite(lengths) & (lengths > 0)):
                raise ValueError("STL contains a collapsed or non-finite triangle")
            rows = np.zeros(len(v), dtype=record)
            rows["normal"] = n / lengths[:, None]
            rows["vertices"] = v
            fh.write(rows.tobytes())


def write_3mf(out_path: Path, title: str, parts: list[tuple[str, int, m3d.Manifold]], *, neutral: bool = False) -> None:
    """Writes a 3MF Core Specification compliant archive (OPC openxmlformats _rels + pid/pindex)."""
    mat_lines = [f'      <base name="{("Model" if neutral else name)}" displaycolor="{color}"/>'
                 for name, color in (COLORS[:1] if neutral else COLORS)]
    obj_lines: list[str] = []
    build_lines: list[str] = []
    for idx, (name, color_idx, solid) in enumerate(parts, start=2):
        mesh = solid.to_mesh()
        verts = mesh.vert_properties
        tris = mesh.tri_verts
        v_lines = [f'          <vertex x="{verts[i, 0]:.9g}" y="{verts[i, 1]:.9g}" z="{verts[i, 2]:.9g}"/>' for i in range(len(verts))]
        t_lines = [f'          <triangle v1="{int(tris[i, 0])}" v2="{int(tris[i, 1])}" v3="{int(tris[i, 2])}"/>' for i in range(len(tris))]
        obj_lines.extend([
            f'    <object id="{idx}" type="model" name={quoteattr(name)} pid="1" pindex="{color_idx}">',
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
