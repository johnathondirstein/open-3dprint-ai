---
name: cad-print-preflight
description: Deterministic first-principles CAD physics, snap-fit mechanics, watertight 3MF & SE(3) kinematic drop-in verification, G-code X-ray auditing, and visual preview rendering for single-nozzle CoreXY printers (FlashForge Adventurer 5M / 5M Pro & generic FDM).
---

# CAD Print Preflight Skill (Open Source)

Use this skill BEFORE writing CAD, AFTER exporting `.3mf` plates, AFTER slicing `.gcode`, and BEFORE authorizing any print.

## Stage 1 — Pre-CAD Analytical Physics (`solve`)
Write a small JSON spec (`examples/sample_solve_spec.json` is a complete template) and run:
```bash
uv run --with numpy --with manifold3d python tools/cad_preflight.py solve \
  --spec <spec.json> --printer printers/flashforge_adventurer_5m.json
```
Checks:
- **Beams & Deep Trusses (`beams`, `spanPanels`):** Bending stress & deflection ($I = bh^3/12$, plus `4×` joint-slop amplification guard).
- **Snap-Fit Flexures (`snaps`):** Cantilever strain $\varepsilon = 1.5 t y / L^2 \le \varepsilon_{\max}$ + `XY_FLAT` orientation enforcement.
- **Corrugated Shells (`shells`):** Thin-wall buckling safety factor vs unbraced cylinder collapse.
- **Tip-Over Stability (`stability`):** CoM height & restoring moment margin.
- **Volumetric Flow (`flows`):** Stadium cross-section $Q = ((w - h)h + \pi h^2/4) \cdot v \cdot f_{\text{arachne}}$ vs printer/polymer cap.
- **Nozzle/Material Safety & Retry-Inclusive Spool Budget (`spools`):** $m_{\text{prod}} + m_{\text{coupon}} + \max(m_{\text{plate}}) \le \min(880\,\text{g}, m_{\text{available}})$.

## Stage 2 — Exported 3MF Geometry & SE(3) Kinematic Proof (`audit-3mf`)
```bash
uv run --with numpy --with manifold3d python tools/cad_preflight.py audit-3mf \
  --project-dir <out_dir> --printer printers/flashforge_adventurer_5m.json
```
Checks directly on the exported `.3mf` triangles:
1. Watertight 2-manifold topology (`manifold3d` status + positive volume)
2. Bed safe-bounds (`[5..215] mm` on AD5M, brim + line-width inclusive)
3. Overhang angle audit (`<= 45°` support-free printability)
4. Pairwise assembled & on-bed collision check (`0.000 mm³`)
5. `-Z` ground-rooted gravity support across every assembled part
6. Microsoft 3MF `_rels/.rels` namespace validity (prevents OrcaSlicer load errors)
7. **SE(3) Kinematic Drop-In Sweeps** along declared human assembly axes (catches impossible snap-order traps that static `t=0` checks miss!)

## Stage 2.5 — Visual Eyes-On Gate (`render_preview.py`)
```bash
uv run --with numpy --with matplotlib python tools/render_preview.py \
  --input <out_dir>/<Assembled>.3mf --out <out_dir>/preview.png
```
Always inspect the rendered 4-view PNG before slicing.

## Stage 3 — Post-Slice G-Code X-Ray (`audit-gcode`)
```bash
uv run --with numpy --with manifold3d python tools/cad_preflight.py audit-gcode \
  --gcode <plate.gcode> --printer printers/flashforge_adventurer_5m.json --material PLA
```
Audits bead-inclusive XY bounds, peak volumetric flow (`mm³/s`), max speed/accel, nozzle & bed temperatures, accidental supports/prime towers, and `M600`/`PAUSE` filament swaps.

## Stage 4 — Auditor Integrity (`selftest`)
```bash
uv run --with numpy --with manifold3d python tools/cad_preflight.py selftest
```
Run after any modification to `tools/cad_preflight.py` to prove every adversarial defect is caught.
