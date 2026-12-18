# First-Run Onboarding Interview ("Grill Me") — Personalize Your FlashForge Adventurer 5M Pro AI

Paste **"Run the ONBOARDING_GRILL_ME interview and customize my FlashForge Adventurer 5M Pro setup"** the first time you link Google Gemini to this repo. Gemini will ask these **10 empirical questions** (one short group at a time), then automatically generate your personalized `printers/my_ad5m_pro.json`, `my_filament_shelf.json`, and `my_build_preferences.md` so every future build fits *your* exact machine, filaments, and taste on print #1.

---

## The 10 High-Leverage Grill-Me Questions

### Hardware & Physical Calibration
1. **Nozzles on hand:** Are you running only the stock **`0.4 mm` stainless nozzle**, or do you also own FlashForge's quick-swap **`0.6 mm` / `0.8 mm` hardened-steel nozzles** (which unlock `PETG-CF`/`PLA-CF` and cut functional print times by ~40%)?
2. **Enclosure & Filtration habits:** On your **Adventurer 5M Pro**, do you print PLA with the top lid/door slightly cracked (prevents heat creep on long prints) and keep it sealed with HEPA + carbon running for **ASA/ABS**? Any build-plate upgrades beyond the stock textured PEI sheet (smooth PEI, cryogrip)?
3. **Filament drying setup:** Do you own an active filament dryer (e.g., Space Pi / Sunlu / food dehydrator) or airtight dryboxes with desiccant? *(Determines whether Gemini can safely spec hygroscopic PETG, TPU 95A, or PETG-CF without stringing/brittle layer failures.)*
4. **Measurement tools:** Do you have a digital caliper (`0.01 mm` resolution)? *(If yes, Gemini enforces caliper-verified mating dimensions; if no, Gemini designs forgiving slotted/adjustable mounts and starts with a printable gauge.)*

### Filament Inventory & Slicer Workflow
5. **Exact spools on your shelf right now:** List the brands, polymer types (PLA, Matte PLA, PETG, TPU 95A, ASA, PETG-CF), colors, and approximate remaining grams you actually own. *(Prevents Gemini from designing parts in filaments you don't have or exceeding `<= 880 g` retry-inclusive per 1 kg spool!)*
6. **Slicer & transfer workflow:** Are you slicing in **OrcaSlicer** or **Orca-FlashForge**, and sending jobs over **LAN Wi-Fi** or **USB**? Have you run Orca's built-in **Flow Rate** and **Pressure Advance** calibrations yet, or do you want Gemini to walk you through a 20-minute baseline calibration first?
7. **Single-nozzle multi-color preference:** When a project looks better in 2+ colors, which strategy do you prefer?
   - *(a) Separate snap-together color plates (zero filament swaps mid-print, zero waste — recommended)*
   - *(b) Layer-height `M600`/`PAUSE` filament swaps (great for raised text, logos, trim bands)*
   - *(c) Pure single-color functional prints (fastest)*

### Design Taste, CAD Tools & Build Goals
8. **What do you actually want to build in the next 30 days?** (e.g., workshop/garage tool mounts, desk/gaming organizers, smart-home/ESP32 enclosures, pet/home furniture, replacement broken household parts, gifts/props?) *(Lets Gemini preload the right load cases, safety factors, and aesthetic laws.)*
9. **Assembly & hardware philosophy:** Do you want **100% glue-free, hardware-free snap-together prints**, or do you stock common hardware (M3/M4 heat-set inserts, screws, `6×2 mm` / `8×3 mm` neodymium magnets, 608 bearings) that Gemini should design pockets for?
10. **How technical do you want the workflow?**
    - **Browser-only (Gemini Web Gem):** Gemini outputs ready-to-slice parametric OpenSCAD / Python + exact OrcaSlicer settings.
    - **Full terminal superpowers (Antigravity / Gemini CLI + `uv`):** Gemini automatically runs `tools/cad_preflight.py` physics, 3MF overhang/collision/SE(3) proofs, 4-view visual inspection, and G-code X-rays before handing you `.3mf` plates.

---

## What Gemini Outputs After Your Answers
1. **`printers/my_ad5m_pro.json`** — Cloned from `printers/flashforge_adventurer_5m_pro.json` with your exact active nozzle, calibrated clearance from the 12-minute Fit Coupon, and preferred speeds/accels.
2. **`my_filament_shelf.json`** — Your live spool inventory so every build respects your real polymers, colors, and `<= 880 g` retry-inclusive spool caps.
3. **Personalized `GEMINI.md` preferences block** — Locks in your aesthetic style, fastener stock (or zero-hardware rule), and multi-color workflow so you never repeat yourself.
