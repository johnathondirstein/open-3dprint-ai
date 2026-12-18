# FlashForge Adventurer 5M Pro — Nozzle-Swap & First-Layer Survival Guide

Read this **before** swapping nozzles (`0.4 mm -> 0.6 mm`) or hitting print on a new spool. Following these 5 minutes of habits prevents 95% of broken nozzles, scratched PEI sheets, and failed prints.

---

## 1. The 5-Step "Never Snap Another 5M Pro Nozzle" Ritual
The Adventurer 5M Pro quick-swap nozzle is awesome — **unless it sits even 1 mm low or uses the old nozzle's Z-height**, which scrapes razor-thin lines across the PEI sheet, snaps the nozzle sideways, and throws an **"Extruder Temperature Error"** beep!

1. **Power the printer completely OFF** and let the nozzle cool before pulling or inserting a nozzle.
2. **If you just had a nozzle crash or bent/snapped nozzle:** Shine your phone flashlight up into the printhead and inspect the **rear 4-pin connector** *before* inserting a new nozzle. If any pin got bent sideways, gently straighten it with tweezers first while powered off.
3. **Do NOT squeeze the red clips while pushing the new nozzle in:** Push the nozzle straight up firmly until you hear a **loud, solid click**, visually confirm **both red latches snapped completely flush** with the housing, and give a gentle downward tug to confirm it will not budge.
4. **Update the nozzle size in BOTH places:**
   - On the **5M Pro touchscreen** (select `0.4 mm` or `0.6 mm` to match the installed nozzle), AND
   - In your **FlashForge slicer** (**FlashPrint 5**, **Orca-FlashForge**, or **Flash Studio Desktop**). Never slice `0.4 mm` G-code for a `0.6 mm` nozzle!
5. **Run FULL Auto-Calibration after EVERY nozzle swap:** On the touchscreen, run **Bed Leveling + Vibration Compensation + PID / Temperature Calibration**. *(Every quick-swap nozzle varies slightly in exact tip length and thermal mass!)*

---

## 2. Brand-New Printer & Clean-Plate Checklist
- **Brand-new machine?** Make sure the **4 bottom build-platform shipping screws** and all packing foam are removed before powering on.
- **Built-in PLA test first:** Run one of the printer's built-in PLA sample prints first (~15 min) so you know the printer and spool are healthy before troubleshooting slicers or Wi-Fi.
- **PEI plate wash ritual (fixes 80% of lifting/detaching prints):**
  1. Let the plate cool completely.
  2. Wash with warm water and plain mild dish soap (removes finger oils that isopropyl alcohol only smears around!).
  3. Rinse well, dry completely, and hold it only by the edges.
  4. Brush stray bits off the magnet bed underneath and seat both rear alignment notches before lowering it flat.
  *(Note: "Glue-free assembly" means our parts snap or drop together without superglue — using FlashForge's supplied build-plate adhesive on textured PEI when needed for tricky filaments is totally fine!)*
- **PLA = Open the Top Lid or Front Door:** On the enclosed 5M Pro, crack the top lid or front door (and use external circulation) when printing PLA to prevent heat-creep clogs. Keep ABS/ASA for later once PLA is dialed in.

---

## 3. Never Walk Away on Layer 1 (2-Minute Diagnostic)
Watch the first 1–2 minutes of Layer 1 (or take a **well-lit close-up phone photo** and drop it into Antigravity so Gemini can diagnose it for you!):

| What Layer 1 Looks Like | What It Means | What To Do |
|---|---|---|
| **Smooth, flat, fused ribbons** with no gaps or ridges | **Perfect!** Safe to let it finish | Keep going |
| **Razor-thin, see-through, scraped, or barely extruding** | **Nozzle is too close or unseated!** (Danger of nozzle crash!) | **STOP IMMEDIATELY!** Power off, check that both red nozzle latches are flush, and re-run Bed Leveling |
| **Rough ripples / plowed ridges** | Slightly too close | Clean plate, re-level, and check Z-offset in tiny `0.025 mm` steps per your touchscreen arrows |
| **Round separate strands with gaps between lines** | Too far from bed | Clean plate, check nozzle is flush, re-level |
| **One corner curls up** | Finger oils on PEI or draft | Wash PEI plate with dish soap + warm water |
| **Popping/crackling sounds or spiderweb stringing** | Wet filament (common with PETG) | Test fresh dry PLA first, or dry PETG per manufacturer spec (e.g., FlashForge HS PETG: `70 °C` for `5 h`) |

*(Tip: The built-in 5M Pro camera is great for catching big detachment or spaghetti from your desk, while a close-up phone photo is best for inspecting fine first-layer squish!)*
