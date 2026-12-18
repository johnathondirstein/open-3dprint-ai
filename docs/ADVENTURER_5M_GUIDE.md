# FlashForge Adventurer 5M / 5M Pro — Empirical Tuning & Single-Nozzle Playbook

## Verified Hardware Envelope
| Parameter | Adventurer 5M (Open) | Adventurer 5M Pro (Enclosed) |
|---|---|---|
| Build Volume | `220 × 220 × 220 mm` | `220 × 220 × 220 mm` |
| Safe XY (bead + brim margin) | `[5 .. 215] × [5 .. 215] mm` | `[5 .. 215] × [5 .. 215] mm` |
| Kinematics / Firmware | CoreXY / Klipper | CoreXY / Klipper |
| Max Hotend / Bed Temp | `280 °C` / `110 °C` | `280 °C` / `110 °C` |
| Quick-Swap Nozzles | `0.25, 0.4, 0.6*, 0.8* mm` | `0.25, 0.4, 0.6*, 0.8* mm` |
| Peak Hotend Melt Rating | `32 mm³/s` (50 W ceramic) | `32 mm³/s` (50 W ceramic) |
| Filtration / Chamber | Open frame (printable DIY enclosure available) | Full enclosure + HEPA 13 / carbon |

`*` `0.6 mm` and `0.8 mm` quick-swap nozzles are **hardened steel** — required for `PETG-CF`, `PLA-CF`, glow, or wood-fill. Never run CF/GF through the stock `0.4 mm` stainless nozzle!

## Empirical OrcaSlicer / Orca-FlashForge Starting Profiles

The AD5M advertises `600 mm/s` and `20,000 mm/s²` max travel, which is great for fast travel moves — **but functional dimensional accuracy and interlayer weld strength come from capping print speeds and volumetric flow**:

| Filament | Nozzle | Bed | Qualified Flow (`0.4` / `0.6 mm`) | Outer Wall Speed | Max Part Fan | Notes |
|---|---|---|---|---|---|---|
| **PLA / Matte PLA** | `215 °C` | `60 °C` | `18` / `22 mm³/s` | `120 mm/s` | `100%` | Crack door on 5M Pro to avoid heat creep |
| **PETG** | `250 °C` | `75 °C` | `12` / `14.5 mm³/s` | `80 mm/s` | `35–45%` | Low fan = strong layer weld + glossy/clean finish |
| **TPU 95A** | `230 °C` | `45 °C` | `4.0` / `5.5 mm³/s` | `25–35 mm/s` | `45%` | Direct-drive handles 95A well; cap retract `<= 15 mm/s`, `0.6 mm` |
| **PETG-CF** (`0.6 mm` hardened ONLY) | `255 °C` | `78 °C` | N/A / `13.5 mm³/s` | `60 mm/s` | `30–35%` | Dry `65 °C` for 6 h first; unreal stiffness (`E ≈ 4500 MPa`) |
| **ASA** (5M Pro enclosed ONLY) | `260 °C` | `100 °C` | `14` / `18 mm³/s` | `90 mm/s` | `15–25%` | Preheat bed 15 min with doors shut; `0.55%` shrinkage |

**Recommended Functional Accelerations (Precision over Speed):**
- Outer walls: **`4,000–4,500 mm/s²`** (eliminates ringing on dovetails & snap clips)
- Inner walls / infill: **`7,000–8,000 mm/s²`**
- First layer: **`1,000 mm/s²`**, **`35–45 mm/s`**
- Travel: **`12,000 mm/s²`**, **`450–500 mm/s`** (fast air moves without shaking tall narrow parts loose!)
- **Wall generator:** **Arachne** (produces seamless single/double thin walls without gap-fill vibration)
- **Elephant-foot compensation:** **`0.12 mm`** (paired with `0.40 mm × 45°` CAD bottom chamfers)

## 3 Ways to Get Multi-Color Boutique Prints on a 1-Nozzle AD5M (Zero Purge Waste!)

1. **Color-Split Snap Assemblies (Best for Furniture, Docks & Enclosures):**
   - Print the body in Color A (e.g., Matte Ivory PLA), trim bezel/lid in Color B (e.g., Sage Green PETG), and non-slip feet/coasters in Black TPU on separate single-color plates.
   - Lock them together with `42°` vertical sliding dovetails or `XY_FLAT` snap clips (`0.25–0.30 mm` clearance). **Zero filament swaps during a print, zero prime tower, zero purge poop!**
2. **Layer-Height Filament Swap (`M600` / `PAUSE`):**
   - In OrcaSlicer Preview, drag the right-hand layer slider to the exact layer where raised text, a trim band, or a two-tone rim begins → Right-click `+` → **Add Pause** (or **Change Filament**).
   - The AD5M parks the head cleanly, you swap the spool in 30 seconds, purge a tiny curl, and hit Resume.
3. **Face-Down 2-Layer Inlay (Pro Flush Logos):**
   - Model a `0.40 mm` deep logo recess on the bottom face (`Z = 0..0.40 mm`), print the logo first in Color A (`2` layers = `0.40 mm`) with `z-hop = 0.6 mm`, swap filament to Color B without removing the plate, and print the main part directly over it (`0.20 mm` clearance around the inlay outline) for a completely glass-smooth flush two-color face!

## FlashPrint 5 vs. Orca-FlashForge Quick Button Map
Both official FlashForge slicers work cleanly with `.3mf` and `.stl` files generated here:

| Setting | In **Orca-FlashForge** | In **FlashPrint 5** |
|---|---|---|
| Turn supports OFF | `Support` → uncheck `Enable support` | `Supports` → **Off** |
| Solid outer walls (sandwich skin) | `Strength` → `Wall loops: 2` (or `3` on `0.4 mm`) | `Shells` → `Shell Count: 2` (or `3` on `0.4 mm`) |
| Lightweight strong core | `Strength` → `Sparse infill: 10%`, Pattern: **Gyroid** | `Infill` → `Fill Density: 10%`, Pattern: **3D Infill** (or **Hexagon**) |
| Mid-print color swap | `Preview` → drag right layer slider → right-click `+` → **Add Pause** | `Others` → **Pause at Layers** (enter layer number) |
| Elephant-foot fix | `Quality` → `Elephant foot compensation: 0.12 mm` | `First Layer` → `External Compensation: -0.10 mm` |

## The `0.6 mm` Hardened-Steel Upgrade Tip
If you print mostly **functional parts, organizers, brackets, or furniture**, buying FlashForge's official **`0.6 mm` hardened-steel quick-swap nozzle** (~30-second tool-free click-in swap) is the single highest-ROI upgrade on the AD5M:
- Cuts print time by **`35–45%`** (`0.62 mm` road × `0.24 mm` layers vs `0.42 × 0.20 mm`).
- **2 perimeters = `1.24 mm`** solid wall (same thickness as 3 perimeters on `0.4 mm`, with stronger interlayer fusion!).
- Unlocks **`PETG-CF`** (over `2×` stiffer than PETG, matte carbon look, almost zero warping!).
