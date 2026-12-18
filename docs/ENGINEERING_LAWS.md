# 20 Field-Proven 3D Printing & Engineering Laws

Every law below was learned the hard way on real multi-part functional builds and encoded into `tools/cad_preflight.py`.

## Structural Physics & Lightweighting
1. **Geometry Beats Mass ($I \propto h^3$):** Doubling the depth $h$ of a rib or truss multiplies stiffness by **8×** while only doubling mass. Tuck deep flat-printed trusses inside existing vertical envelopes instead of thickening flat slabs.
2. **Sandwich-Beam Core Law (Never Strip Aesthetics to Save Filament):** Keep continuous solid outer skins (`2–3` perimeters) on every surface humans or pets see or touch. Outer skins carry `>92%` of bending stiffness ($EI$); drop interior core infill to **`8–10%` 3D Gyroid** to save 20–35% filament with virtually zero stiffness loss.
3. **Corrugated Monocoque + Closed Hoops:** Broad, deep flutes (`5–6 mm` crest-to-valley) paired with closed horizontal hoop bands yield `+80%` buckling strength at `-20%` mass vs double-walled smooth cylinders. Never leave a tall thin corrugated shell unbraced by hoops.
4. **Off-Center Point-Load + `4×` Joint-Slop Law:** Check local plate bending *between* main ribs where a mug, tool, or pet paw lands—add a thin bisecting mid-spine rib. Keep truss-to-hub radial slop `<= 0.15 mm`, because every `0.10 mm` of chord play amplifies center sag by `~0.40 mm`.
5. **Closed-Rim Tension Collectors:** Never slice slots all the way through the outer perimeter of a tension hub ring—an open C-slot peels apart under radial load. Always keep a continuous closed outer hoop (`>= 2× line_width`, ideally `5–7 mm` solid) resting on top of truss bottom chords with upward shear fingers.

## Printability & Anisotropy
6. **Print Flexures & Beams `XY_FLAT`:** FDM parts are 2–4× weaker across Z-layer lines than along XY extrusions. Always orient snap-fit arms, structural trusses, and vertical tie rails **flat on the PEI bed** so extruded strands run 100% along the tension axis.
7. **Snap-Fit Strain Budget:** Calculate $\varepsilon = \frac{1.5 \cdot t \cdot y}{L^2}$ before modeling. Keep $\varepsilon \le 1.2\%$ (PLA), $\le 2.0\%$ (PETG), $\le 0.9\%$ (PETG-CF). Include `<= 43°` lead-in bevels on BOTH insertion and removal faces—never leave a flat `90°` hook underside.
8. **Inverted Archway Printing = `0°` Overhang:** Print arched walls, portals, or bridge frames **upside-down** (solid crown flat on the bed) so the semicircular cutout opens upward as a `0°` self-supporting valley instead of a `90°` ceiling overhang.
9. **Single-Revolve Transitions:** Never stack mismatched-facet cylinders to flare a collar or lip—use one continuous `revolve` polygon overlapping into the parent wall to avoid microscopic `90°` overhang slivers.
10. **Elephant-Foot Relief & Pin+Slot Mates:** Put a `0.40 mm × 45°` chamfer on every `Z=0` mating base edge so first-layer squish never ruins a fit. For two-point alignment, always use **1 round pin + 1 elongated slot** (never two tight round pins) to absorb `0.2–0.5%` polymer thermal shrinkage.

## Multi-Part Kinematics & Reliability
11. **SE(3) Insertion Proof (Static Clearance ≠ Assemblable):** Zero overlap at `t = 0` does NOT prove a human can assemble the part! Sweep every mating component along its real physical insertion path (`-Z` drop-in, `+R` clip slide) against already-installed neighbors.
12. **100% Ground-Rooted `-Z` Gravity Support:** Every single part in an assembly must rest on a physical shelf, shoe, or lower part tracing continuously to the floor (`Z = 0`). Never rely on friction alone to hold a hoop, clip, or liner from dropping.
13. **Captive Detent Pockets with End-Stops:** A snap clip retained only in `±Z` can slide out sideways. Always add `±Y_tan` end-stops (`<= 43°` sloped gravity ledges) and cut radial pass-through notches in mating collars.
14. **Polymer Compatibility & Tribology:** PLA and PETG do **not** chemically weld—use mechanical dovetails/clips (never glue) between them, and use PLA as a zero-gap peel-away support interface for PETG if needed. Avoid heavy dry sliding of PETG-on-PETG (galling); pair PETG with PLA or PETG-CF.
15. **Nozzle & Abrasive Physics:** Carbon-fiber (`PETG-CF`, `PLA-CF`) and glass-fiber filaments destroy brass/stainless `0.4 mm` nozzles and clog easily. Always step up to **`0.6 mm+` hardened steel** (`0.24 mm` layers, `65°C` drying for 6 h before printing).

## Slicer, Aesthetics & Verification
16. **Arachne `1.35×` Bead-Widening Flow Guard:** With Arachne variable line widths and scarf seams, thin walls can widen up to `1.35×` nominal width and spike volumetric flow (`mm³/s`). Size `outer_wall_speed` and `top_surface_speed` with a `1.35×` width safety factor so prints never under-extrude.
17. **Valid 3MF `_rels/.rels` Namespace:** Always emit `xmlns="http://schemas.microsoft.com/package/2006/relationships"` and `Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"` in `_rels/.rels` so OrcaSlicer / Orca-FlashForge never rejects generated `.3mf` archives.
18. **Hide Structural Hardware Inside Furniture & Enclosures:** Keep dark/structural rails, hoops, and trusses strictly inside decorative shells so exteriors stay clean and seamless.
19. **Paw & Hand Contact Continuity:** Inspect entry sills, handles, and rims in opaque 3D renders before slicing—close open structural gutters across touch thresholds over a `<= 43°` underside slope so surfaces feel solid and comfortable.
20. **10-Minute Fit Coupon + Retry-Inclusive Spool Gate:** Print a 1:1 miniature Fit Coupon testing all tight clearances (`0.15 / 0.20 / 0.25 / 0.30 mm`) and snap clips BEFORE launching multi-hour plates, and budget every spool as `production + coupon + heaviest_single_plate <= 880 g` (1 kg spool) so one failed plate never strands a build mid-project.
