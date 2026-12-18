---
name: cad-print-preflight
description: Featherweight, older-MacBook-Air-safe first-principles CAD physics, snap-fit mechanics, watertight 3MF & SE(3) kinematic drop-in verification, G-code X-ray auditing, and fast 4-view preview rendering for single-nozzle CoreXY printers (FlashForge Adventurer 5M Pro & generic FDM).
---

# CAD Print Preflight Skill (Open Source — Low-CPU & Non-Techy Friendly)

Use this skill silently behind the scenes BEFORE writing CAD, AFTER exporting `.3mf` plates, AFTER slicing `.gcode`, and BEFORE authorizing any print.

## Older MacBook Air & Non-Techy Guardrails
- **ALWAYS invoke via `./run.sh`** — enforces `nice -n 10` and `1` CPU thread (`OMP_NUM_THREADS=1`, `VECLIB_MAXIMUM_THREADS=1`) so older laptops stay cool and responsive.
- **Run strictly 1 job at a time.** Never spawn parallel heavy jobs, and NEVER install Blender, Docker, FreeCAD, Conda, or Homebrew compilers.
- **Never make the user run terminal commands.** Execute every step automatically and report back in plain English with a simple ✅ checklist.

## Stage 1 — Pre-CAD Analytical Physics (`solve`)
Write a small JSON spec (`examples/sample_solve_spec.json` is a complete template) and run:
```bash
./run.sh solve <spec.json>
```
*(Automatically uses `printers/my_ad5m_pro.json` if personalized, else `printers/flashforge_adventurer_5m_pro.json`.)*

Checks:
- **Beams & Deep Trusses (`beams`, `spanPanels`):** Bending stress & deflection ($I = bh^3/12$, plus `4×` joint-slop amplification guard).
- **Snap-Fit Flexures (`snaps`):** Cantilever strain $\varepsilon = 1.5 t y / L^2 \le \varepsilon_{\max}$ + `XY_FLAT` orientation enforcement.
- **Corrugated Shells (`shells`):** Thin-wall buckling safety factor vs unbraced cylinder collapse.
- **Tip-Over Stability (`stability`):** CoM height & restoring moment margin.
- **Volumetric Flow (`flows`):** Stadium cross-section $Q = ((w - h)h + \pi h^2/4) \cdot v \cdot f_{\text{arachne}}$ vs printer/polymer cap.
- **Nozzle/Material Safety & Retry-Inclusive Spool Budget (`spools`):** $m_{\text{prod}} + m_{\text{coupon}} + \max(m_{\text{plate}}) \le \min(880\,\text{g}, m_{\text{available}})$.

## Stage 2 — Exported 3MF Geometry & SE(3) Kinematic Proof (`audit-3mf`)
```bash
./run.sh audit-3mf <out_dir>
```
Checks directly on the exported `.3mf` triangles:
1. Watertight 2-manifold topology (`manifold3d` status + positive volume)
2. Bed safe-bounds (`[5..215] mm` on AD5M Pro, brim + line-width inclusive)
3. Overhang angle audit (`<= 45°` support-free printability)
4. Pairwise assembled & on-bed collision check (`0.000 mm³`)
5. `-Z` ground-rooted gravity support across every assembled part
6. Microsoft 3MF `_rels/.rels` namespace validity (prevents OrcaSlicer load errors)
7. **SE(3) Kinematic Drop-In Sweeps** along declared human assembly axes

## Stage 2.5 — Fast, Low-RAM Visual Preview (`preview`)
```bash
./run.sh preview <out_dir>/<Assembled>.3mf <out_dir>/preview.png
```
Renders a lightweight 4-view PNG (~60 MB RAM, `< 1 s`, `110` DPI) for eyes-on visual sign-off before slicing.

## Stage 3 — Post-Slice G-Code X-Ray (`audit-gcode`)
```bash
./run.sh audit-gcode <plate.gcode> PLA
```
Audits bead-inclusive XY bounds, peak volumetric flow (`mm³/s`), max speed/accel, nozzle & bed temperatures, accidental supports/prime towers, and `M600`/`PAUSE` filament swaps.

## Stage 4 — Auditor Integrity (`selftest`)
```bash
./run.sh selftest
```
Run after any modification to `tools/cad_preflight.py` to prove every adversarial defect is caught.
