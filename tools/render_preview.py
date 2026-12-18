#!/usr/bin/env python3
"""True-Color 4-View Visual Gate Renderer for 3MF Assembled Models.

Uses NumPy and Matplotlib
to render Front 3/4, Top 3/4, Rear/Interior 3/4, and Side Silhouette contact sheet PNGs so
you and Gemini ALWAYS visually inspect the real mesh before slicing.
"""

from __future__ import annotations

import argparse
import os
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

# Limit background CPU use while the slicer is open.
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

import numpy as np

NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def _hex_to_rgb(hx: str) -> np.ndarray:
    h = hx.strip().lstrip("#")
    if len(h) >= 6:
        return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float64) / 255.0
    return np.array([0.75, 0.75, 0.75], dtype=np.float64)


def load_3mf_colored(path: Path) -> tuple[list[dict], dict[int, np.ndarray]]:
    palette: dict[int, np.ndarray] = {
        0: np.array([0.93, 0.91, 0.87]),
        1: np.array([0.58, 0.67, 0.60]),
        2: np.array([0.16, 0.18, 0.21]),
        3: np.array([0.32, 0.34, 0.37]),
    }
    parts: list[dict] = []
    with zipfile.ZipFile(path, "r") as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        for idx, b in enumerate(root.findall(".//m:basematerials/m:base", NS)):
            dc = b.attrib.get("displaycolor", "")
            if dc:
                palette[idx] = _hex_to_rgb(dc)
        for obj in root.findall(".//m:resources/m:object", NS):
            mesh = obj.find("m:mesh", NS)
            if mesh is None:
                continue
            verts = np.array(
                [[float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                 for v in mesh.findall("./m:vertices/m:vertex", NS)],
                dtype=np.float64,
            )
            tris_el = mesh.findall("./m:triangles/m:triangle", NS)
            if len(verts) == 0 or not tris_el:
                continue
            tris = np.array([[int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])] for t in tris_el], dtype=np.int32)
            p1 = int(tris_el[0].attrib.get("p1", obj.attrib.get("pindex", "0")))
            parts.append({"name": obj.attrib.get("name", "part"), "p1": p1, "verts": verts, "tris": tris})
    return parts, palette


def project(
    parts: list[dict],
    palette: dict[int, np.ndarray],
    width: int,
    height: int,
    elev: float,
    azim: float,
    max_tris: int = 1500,
) -> np.ndarray:
    light = np.array([0.45, -0.35, 0.82])
    light /= np.linalg.norm(light)
    all_v = np.vstack([p["verts"] for p in parts])
    ctr = 0.5 * (all_v.min(axis=0) + all_v.max(axis=0))

    # Project the meshes together. A depth buffer keeps hidden parts behind the
    # visible surface even when triangles overlap across different objects.
    az, el = np.radians([azim, elev])
    eye = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    right = np.array([-np.sin(az), np.cos(az), 0.0])
    basis = np.stack((right, np.cross(eye, right), eye), axis=1)
    projected = (all_v - ctr) @ basis
    lo, hi = projected[:, :2].min(axis=0), projected[:, :2].max(axis=0)
    scale = 0.94 * np.min(np.array([width, height]) / np.maximum(hi - lo, 1e-9))
    projected *= scale
    projected[:, :2] += (np.array([width, height]) - (hi + lo) * scale) / 2
    depth = np.full((height, width), -np.inf)
    pixels = np.full((height, width, 3), [244, 243, 240], dtype=np.uint8)
    offset = 0
    for p in parts:
        vs = projected[offset:offset + len(p["verts"])]
        offset += len(vs)
        base = palette.get(p["p1"], np.array([0.7, 0.7, 0.7]))
        # Batch large meshes instead of dropping faces and creating holes.
        for first in range(0, len(p["tris"]), max_tris):
            poly = vs[p["tris"][first:first + max_tris]]
            normals = np.cross(poly[:, 1] - poly[:, 0], poly[:, 2] - poly[:, 0])
            shade = 0.52 + 0.48 * np.clip((normals @ (light @ basis)) /
                                        np.maximum(np.linalg.norm(normals, axis=1), 1e-9), 0, 1)
            for tri, normal, brightness in zip(poly, normals, shade):
                if abs(normal[2]) < 1e-9:
                    continue
                x0, y0 = np.floor(tri[:, :2].min(axis=0)).astype(int)
                x1, y1 = np.ceil(tri[:, :2].max(axis=0)).astype(int)
                a, b, c = tri
                ab, ac = b - a, c - a
                y, x = np.ogrid[y0:y1, x0:x1]
                u = ((x - a[0]) * ac[1] - (y - a[1]) * ac[0]) / normal[2]
                v = ((y - a[1]) * ab[0] - (x - a[0]) * ab[1]) / normal[2]
                z = a[2] + u * ab[2] + v * ac[2]
                region = depth[y0:y1, x0:x1]
                visible = (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1.00000001) & (z > region)
                region[visible] = z[visible]
                pixels[y0:y1, x0:x1][visible] = 255 * base * brightness
    return pixels


def thumbnail(source: Path, output: Path) -> None:
    """One small CPU view, without loading the optional plotting stack."""
    from PIL import Image

    parts, palette = load_3mf_colored(source)
    Image.fromarray(project(parts, palette, 640, 420, 32, -54)[::-1]).save(output)


def main() -> int:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ap = argparse.ArgumentParser(description="Render fast, low-CPU 4-view true-color preview of a 3MF model")
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dpi", type=int, default=110, help="Output image DPI (default 110 for low CPU/RAM)")
    ap.add_argument("--max-tris", type=int, default=1500, help="Triangles per rendering batch (default 1500)")
    args = ap.parse_args()

    if args.max_tris < 1:
        ap.error("--max-tris must be positive")
    parts, palette = load_3mf_colored(args.input)
    if not parts:
        raise SystemExit(f"No mesh objects found in {args.input}")

    fig = plt.figure(figsize=(10, 8.2), facecolor="#F4F3F0")
    views = [
        (221, "Front 3/4 View", 22, -35),
        (222, "Top 3/4 View", 50, -40),
        (223, "Rear / Opposite 3/4", 20, 145),
        (224, "Side Silhouette", 6, -90),
    ]
    for pos, title, elev, azim in views:
        ax = fig.add_subplot(pos)
        ax.imshow(project(parts, palette, 850, 540, elev, azim, args.max_tris), origin="lower")
        ax.set_axis_off()
        ax.set_facecolor("#F4F3F0")
        ax.set_title(title, fontsize=11, fontweight="bold", pad=6)

    fig.suptitle(f"Visual Preview — {args.input.name} ({len(parts)} parts)", fontsize=12, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=args.dpi)
    plt.close(fig)
    print(f"RENDER_OK: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
