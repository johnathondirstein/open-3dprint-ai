# Hidden M2–M5 Screws & Crush-Ribbed N52 Magnets (Elegant, Zero-Clasp Joinery)

Printed plastic snap clasps work for light desk organizers, **but on anything you open repeatedly or put weight on, cheap hidden metal hardware beats plastic clips every single time** — stronger, slimmer, never snaps off along layer lines, and **completely invisible from the outside**.

Single source of truth for your FlashForge Adventurer 5M Pro (`0.4 mm` stock stainless **and** `0.6 mm` hardened steel): [`printers/hardware_spec_ad5m.json`](../printers/hardware_spec_ad5m.json).

---

## Six Rules to Keep Every Screw Invisible
1. **Bottom-entry or rear-entry only:** Drive M2–M5 socket-head screws upward from the underside (or back face) into blind brass heat-set inserts or captive nuts inside the show part so front/top/side surfaces have **zero visible holes**.
2. **Rubber-foot screw hide:** On flat bottoms, seat the screw head inside a `10–12 mm × 0.6 mm` circular recess and stick a cheap adhesive silicone foot right over it.
3. **Magnetic closing panel:** Let the final lid, faceplate, or trim cover snap shut with hidden press-fit **N52 magnets** so every structural screw stays tucked behind it.
4. **Flush face-down plugs (only when an outer screw is unavoidable):** Use a deep plugged counterbore (`depthPlugged`) plus a `1.6 mm` thick color-matched plug printed **face-down on your textured PEI sheet** (`0.15 mm` clearance, `0.2 mm` shadow chamfer).
5. **Alignment pins take shear; screws & magnets only clamp:** Pair joints with two alignment pins (a snipped `1.75 mm` filament peg or `3 mm` dowel) so side loads never fight threads or magnets.
6. **Zero supports inside screw holes:** Use `45°` teardrop crowns on horizontal holes and a single `1`-layer sacrificial bridge above inverted counterbores (just poke it through with the screw!).

---

## ⚠️ 5M Pro Ferromagnetic Nozzle Warning (Magnets!)
FlashForge's **`0.6 mm` / `0.8 mm` hardened-steel nozzles are strongly ferromagnetic** (and even the stock `0.4 mm` stainless nozzle can tug loose N52 magnets). Plain N52 magnets also start losing strength around **`80 °C`** (right near a `75 °C` PETG bed).

- **Best & safest default (`blind_mating_press`):** Print the part completely with blind pockets on the hidden mating face featuring **3 radial crush ribs (`0.15 mm` proud)**, then press the magnets in **after** the print finishes! Zero risk of a magnet jumping onto your nozzle mid-print.
- **Only if you must embed mid-print:** Lock the magnet with crush ribs + a tiny drop of CA glue during a supervised `M25` pause, and keep plain N52 magnets **`>= 5 mm` above any `>= 75 °C` bed**.

---

## Calibrate Once in 10 Minutes (Zero Python Needed!)
Drag **[`examples/ready_to_print/02_AD5M_Hardware_Coupon.stl`](../examples/ready_to_print/02_AD5M_Hardware_Coupon.stl)** straight into Flash Studio Desktop (or Orca-FlashForge / FlashPrint 5):
- **Row 1 (1–4 raised dots):** `M2 / M3 / M4 / M5` blind heat-set insert pockets
- **Row 2:** `M2 / M3 / M4 / M5` DIN 912 screw clearance bores + flush counterbores
- **Row 3:** `M3` captive hex nut trap + `6×3`, `8×3`, `10×3 mm` crush-ribbed N52 magnet pockets
- **Right edge:** `1.75 mm` filament stub shear-pin holes (press-fit & slip-fit)

Test your actual screws/magnets once and tell Gemini which fits feel crisp — it saves your exact offset in private `printers/my_ad5m_pro.json`.

### Great $20 Starter Hardware Box (Covers 95% of Projects)
- **1× M2–M5 black oxide socket-head cap screw + hex nut assortment** (DIN 912 / DIN 934)
- **1× M3 brass heat-set inserts** (`M3 × 5.7 × 4.6 mm`, installs cleanly with a cheap soldering iron)
- **1× pack of `6×3 mm` and `8×3 mm` N52 disc magnets**
- **1× sheet of `10 mm` adhesive clear/black silicone bumper feet**

### Quick CLI Lookup (Stdlib-Only, `< 0.05 s`)
```powershell
.\run.cmd hardware-spec --nozzle 0.4 --material PLA --size M3
.\run.cmd hardware-spec --nozzle 0.6 --material PETG --magnet 8x3
```
*(Use `./run.sh` in place of `.\run.cmd` on macOS/Linux.)*
