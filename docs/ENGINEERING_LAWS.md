# 20 design checks for one-nozzle printing

Treat these as design hypotheses. The local checks cover only part of this list. Check the [printer guide](ADVENTURER_5M_GUIDE.md), the actual material and the layer preview before applying them.

## Structural Physics & Lightweighting
1. **Geometry Beats Mass ($I \propto h^3$):** Doubling the depth $h$ of a rib or truss multiplies stiffness by **8×** while only doubling mass. Tuck deep flat-printed trusses inside existing vertical envelopes instead of thickening flat slabs.
2. Preserve visible skins. Compare a lower-infill slice against the original for top coverage, weight and stiffness.
3. For a wall that buckles, compare a folded section or a closed rim with a thicker flat wall.
4. Check point loads between ribs. Measure play at the working end of an assembled joint.
5. **Closed-Rim Tension Collectors:** Never slice slots all the way through the outer perimeter of a tension hub ring—an open C-slot peels apart under radial load. Always keep a continuous closed outer hoop (`>= 2× line_width`, ideally `5–7 mm` solid) resting on top of truss bottom chords with upward shear fingers.

## Printability & Anisotropy
6. Orient a flexing tab so the expected tension follows the printed roads. Inspect which layers could peel apart.
7. **Hidden M2–M5 Hardware Beats Fragile Snap Clasps:** Prefer concealed M2–M5 socket-head screws (bottom/rear entry into blind heat-set inserts or captive nuts, or hidden under rubber feet/flush plugs) and post-print crush-ribbed `blind_mating_press` N52 magnets over plastic snap clips (see `docs/HIDDEN_HARDWARE_GUIDE.md`). Whenever a snap flexure *is* used, calculate $\varepsilon = \frac{1.5 \cdot t \cdot y}{L^2}$ before modeling ($\varepsilon \le 1.2\%$ PLA, $\le 2.0\%$ PETG, $\le 0.9\%$ PETG-CF) and include `<= 43°` lead-in bevels on both faces.
8. Compare both orientations of an arch. Check the first unsupported layer and any ceiling span.
9. **Single-Revolve Transitions:** Never stack mismatched-facet cylinders to flare a collar or lip—use one continuous `revolve` polygon overlapping into the parent wall to avoid microscopic `90°` overhang slivers.
10. **Elephant-Foot Relief & Pin+Slot Mates:** Put a `0.40 mm × 45°` chamfer on every `Z=0` mating base edge so first-layer squish never ruins a fit. For two-point alignment, always use **1 round pin + 1 elongated slot** (never two tight round pins) to absorb `0.2–0.5%` polymer thermal shrinkage.

## Multi-Part Kinematics & Reliability
11. Check the insertion path as well as the assembled position. The local auditor samples specified straight paths only.
12. **100% Ground-Rooted `-Z` Gravity Support:** Every single part in an assembly must rest on a physical shelf, shoe, or lower part tracing continuously to the floor (`Z = 0`). Never rely on friction alone to hold a hoop, clip, or liner from dropping.
13. **Captive Detent Pockets with End-Stops:** A snap clip retained only in `±Z` can slide out sideways. Always add `±Y_tan` end-stops (`<= 43°` sloped gravity ledges) and cut radial pass-through notches in mating collars.
14. Print dissimilar materials as separate parts on this machine. Check joint fit and wear instead of assuming the plastics will bond.
15. For abrasive composites check the actual nozzle material and diameter against the spool requirements. See the [5M Pro guide](ADVENTURER_5M_GUIDE.md).

## Slicer, Aesthetics & Verification
16. Inspect variable-width lines and flow in Preview. The solver uses a 1.35 width factor by default as an estimate.
17. **Valid 3MF `_rels/.rels` Namespace:** Always emit `xmlns="http://schemas.openxmlformats.org/package/2006/relationships"` and `Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"` in `_rels/.rels` so OrcaSlicer / Orca-FlashForge never rejects generated `.3mf` archives.
18. **Hide Structural Hardware Inside Furniture & Enclosures:** Keep dark/structural rails, hoops, and trusses strictly inside decorative shells so exteriors stay clean and seamless.
19. **Paw & Hand Contact Continuity:** Inspect entry sills, handles, and rims in opaque 3D renders before slicing—close open structural gutters across touch thresholds over a `<= 43°` underside slope so surfaces feel solid and comfortable.
20. Allow for the heaviest plate to fail once. Add any planned samples and compare the total with the available spool. The repo uses an 880 g planning cap for a 1 kg spool.
