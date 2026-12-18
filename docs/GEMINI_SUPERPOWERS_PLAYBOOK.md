# Google Gemini Superpowers Playbook for 3D Printing

How to turn Google Gemini (Web Gems, Gemini CLI, or Antigravity) from a "generic advice chatbot" into a **10× first-principles hardware engineering partner**.

## 1. The 4-Part Prompt Formula That 10×s Gemini's Output
Never prompt: *"Design me a headphone stand for my desk."*
Instead, give Gemini **Constraints + Invariants + Materials + Proof Bar**:

> **Template:**
> "Design a `[object]` for my FlashForge Adventurer 5M (`220×220×220 mm` bed, `0.4 mm` nozzle, PLA + PETG).
> **Measured constraints:** `[exact caliper measurements in mm, e.g., desk thickness = 28.4 mm, load = 1.5 kg]`.
> **Invariants:** zero glue, zero supports (`<= 45°` overhangs), all snap arms printed `XY_FLAT`, `<= 120 g` filament, `SF >= 2.5`.
> **Proof bar:** First run Stage 1 physics (`solve`), then write parametric `manifold3d` Python that outputs an assembled `.3mf`, bed plates, and a 10-minute Fit Coupon, then pass `audit-3mf` (`0` collisions, `0` overhangs `>45°`, SE(3) insertion sweep PASS) and inspect the 4-view render."

## 2. The Adversarial "Red-Team" Trick (Catch Bugs Before Printing!)
AI models rarely catch their own subtle traps in the same breath they wrote the code. After Gemini generates a `.3mf` or script, run a **fresh second chat/turn** with this exact prompt:

> "Act as a ruthless mechanical QA auditor. Assume this design WILL fail to assemble or break on layer 1. Check the actual code & mesh coordinates for:
> 1. Can every part physically slide/drop together in sequence without hitting an already-installed lip or flange (SE(3) assembly order)?
> 2. Is every part supported against `-Z` gravity from the ground up?
> 3. Do any snap-fit arms flex across Z-layers instead of XY-flat, or exceed `1.2%` PLA / `2.0%` PETG strain?
> 4. Are there any flat `90°` overhangs, unchamfered `Z=0` elephant-foot mates, or thin ribs under high point loads?
> Cite exact coordinates and numbers—no praise."

This single 2-pass habit catches **>90% of wasted prints** before you ever heat the bed.

## 3. Calibrate Your Exact Printer Once (The 12-Minute Fit Coupon)
Every printer and filament spool shrinks slightly differently (`0.15%–0.40%`). Before building a big multi-part project:
1. Run `examples/ad5m_fit_coupon_and_snap_box.py` to generate `00_AD5M_FitCoupon.3mf`.
2. Slice in OrcaSlicer (`0.20 mm` layers, `0.42 mm` line width, Arachne) and print (~12 min, ~14 g).
3. Test the `0.15`, `0.20`, `0.25`, and `0.30 mm` clearance gauges and the `XY_FLAT` snap clip with your fingers.
4. Record whichever clearance feels "crisp sliding fit" into `printers/flashforge_adventurer_5m.json` (`clearancesMm.samePolymerSliding`). From that day on, **every part Gemini generates will click together on the first try!**

## 4. How to Ask for Lighter Prints Without Ruining the Look
Don't say *"make it use less plastic"* (AI will shrink dimensions or strip decorative walls!). Instead say:
> "Keep 100% of the outer & inner look and solid touch surfaces. Cut mass 20–30% using sandwich-beam physics: thin solid skins + deep hidden ribs ($I \propto h^3$) + `8–10%` 3D gyroid core infill, and prove stiffness stays `>= L/300`."
