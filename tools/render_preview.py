#!/usr/bin/env python3
"""True-Color 4-View Visual Gate Renderer for 3MF Assembled Models.

Uses Matplotlib (zero external installs required via `uv run --with numpy --with matplotlib`)
to render Front 3/4, Top 3/4, Rear/Interior 3/4, and Side Silhouette contact sheet PNGs so
you and Gemini ALWAYS visually inspect the real mesh before slicing.
"""

from __future__ import annotations

import argparse
import os
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

# Older MacBook Air / low-power laptop guard: stay cool, quiet, and single-threaded.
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

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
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
            p1 = int(tris_el[0].attrib.get("p1", "0"))
            parts.append({"name": obj.attrib.get("name", "part"), "p1": p1, "verts": verts, "tris": tris})
    return parts, palette


def _render_panel(
    ax,
    parts: list[dict],
    palette: dict[int, np.ndarray],
    title: str,
    elev: float,
    azim: float,
    max_tris: int = 1500,
) -> None:
    light = np.array([0.45, -0.35, 0.82])
    light /= np.linalg.norm(light)
    all_v = np.vstack([p["verts"] for p in parts])
    ctr = 0.5 * (all_v.min(axis=0) + all_v.max(axis=0))
    span = float(np.max(all_v.max(axis=0) - all_v.min(axis=0))) * 0.58

    for p in parts:
        vs, ts = p["verts"], p["tris"]
        if len(ts) > max_tris:
            step = max(1, len(ts) // max_tris)
            ts = ts[::step]
        poly = vs[ts]
        nrm = np.cross(poly[:, 1] - poly[:, 0], poly[:, 2] - poly[:, 0])
        nl = np.linalg.norm(nrm, axis=1, keepdims=True)
        nrm = np.divide(nrm, np.maximum(nl, 1e-9))
        shade = 0.42 + 0.58 * np.clip(nrm @ light, 0.0, 1.0)
        base = palette.get(p["p1"], np.array([0.7, 0.7, 0.7]))
        cols = np.clip(base[None, :] * shade[:, None], 0.0, 1.0)
        pc = Poly3DCollection(poly, facecolors=cols, edgecolors="none", linewidths=0.0, shade=False)
        ax.add_collection3d(pc)

    ax.set_xlim(ctr[0] - span, ctr[0] + span)
    ax.set_ylim(ctr[1] - span, ctr[1] + span)
    ax.set_zlim(ctr[2] - span, ctr[2] + span)
    ax.set_box_aspect([1, 1, 1])
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_facecolor("#F4F3F0")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=6)


def main() -> int:
    ap = argparse.ArgumentParser(description="Render fast, low-CPU 4-view true-color preview of a 3MF model")
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dpi", type=int, default=110, help="Output image DPI (default 110 for low CPU/RAM)")
    ap.add_argument("--max-tris", type=int, default=1500, help="Max plotted triangles per part (default 1500)")
    args = ap.parse_args()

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
        ax = fig.add_subplot(pos, projection="3d")
        _render_panel(ax, parts, palette, title, elev, azim, max_tris=args.max_tris)

    fig.suptitle(f"Visual Preview — {args.input.name} ({len(parts)} parts)", fontsize=12, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=args.dpi)
    plt.close(fig)
    print(f"RENDER_OK: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
