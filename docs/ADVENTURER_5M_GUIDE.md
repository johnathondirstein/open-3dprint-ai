# Getting more from one nozzle on the Adventurer 5M Pro

**Start with the finished object.** Ask which surfaces need to look good, where the loads go, and how much assembly or supervision the owner wants. A new nozzle or slicer is rarely the first decision.

## One nozzle, two colours

Look at a layer in the sliced preview. If that layer contains both colours, a single switch between layers cannot produce it. If only the lettering continues after the base ends, a switch can work. Check for a rim, border or peg that also continues above that point.

| Goal | Design to try | What to check |
|---|---|---|
| Flush logo on a case | Print the logo separately and seat it in a matching pocket. | Check recess depth, access for assembly and actual clearance. Tiny loose letters may be easier on a shared backing. |
| High-contrast tool labels | Print a faceplate with cut-out text and a contrasting backing. | Use stencil bridges for enclosed letter centres. Check the smallest strokes in Preview. |
| Raised lettering, no assembly | End the base before the first letter-only layer. Plan one supervised switch. | Inspect the layers immediately before and after the pause. Everything above the switch gets the second colour. |
| A colour accent without pausing | Split along a natural joint and group parts by colour. | Check that each piece has a stable print orientation and a clear insertion path. |
| One spool available | Use recessed lettering, a chamfer or a change of surface texture to catch light. | In Preview, check that small strokes survive slicing. Compare a face-down version with one that leaves the detail on top. |

These are design options. Physical fit, finish and reliable pause behaviour depend on the actual job. The [5M Pro product FAQ](https://www.flashforge.com/products/adventurer-5m-pro-3d-printer) does not support converting it to an automatic multicolour machine.

### When a manual switch makes sense

1. Confirm firmware and the exact printer preset. The [FlashForge firmware log](https://www.flashforge.com/a/docs/adventurer-5m-series/adventurer-5m-series-firmware-update-log) documents M25 in release 2.3.6 and a later change to the pause position. Both the [OrcaSlicer profile](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/resources/profiles/Flashforge/machine/fdm_adventurer5m_common.json) and [Orca-FlashForge profile](https://github.com/FlashForge/Orca-Flashforge/blob/main/resources/profiles/Flashforge/machine/fdm_adventurer5m_common.json) specify M25 for pause. Installed presets can differ.
2. In OrcaSlicer, slice, use the layer slider in Preview and look for **Add pause** at the transition. Re-slice and inspect the exported text G-code. Find an actual `M25` line between the last base extrusion and first lettering extrusion. A settings comment alone does nothing. Check every planned switch.
3. If the export instead uses `M600`, `M0` or `PAUSE`, don't assume stock firmware interprets it the same way. Owners report both [a successful M25 pause](https://www.reddit.com/r/FlashForge/comments/1ckg5fk/) and [skipped PAUSE commands](https://www.reddit.com/r/FlashForge/comments/1xc4n34/). Don't blindly edit a machine file.
4. If the exact setup hasn't been proven, verify pause, guided filament change and resume on a short supervised job before relying on it. Use the printer's controls and follow its prompts. If those steps aren't available or the owner doesn't want to attend a swap, use separate parts.

## Improve a print without changing hardware

- **Surface quality** — Duplicate the project. Rotate the part to put the show face against the plate if its texture is desirable. Compare seam placement, overhangs and support contact. If rotating just moves the damage, split it along an existing edge. See [designing for FDM](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135).
- **Strength** — Mark where the load enters and where the last part cracked. Compare a flat orientation for a bending tab against the current one. Consider a radius or a rib at the root. Recheck clearances and assembly order. A geometry check can't certify load capacity.
- **Time and material** — Save the original slice, change one thing, then compare grams, time, top surfaces and thin walls. Try orientation or a smaller support area before cutting wall thickness. [Orca's volumetric limit](https://github.com/OrcaSlicer/OrcaSlicer/wiki/material_volumetric_speed_limitation) depends on the filament profile. Raising a speed field may make little difference.
- **Stronger, cleaner joints** — For enclosures, lids or brackets that see load or repeat opening, hidden M2–M5 screws (bottom/rear entry into brass inserts or captive nuts) and post-print crush-ribbed N52 magnets beat fragile plastic clasps. See [the hidden hardware guide](HIDDEN_HARDWARE_GUIDE.md) and the ready-to-print `examples/ready_to_print/02_AD5M_Hardware_Coupon.stl`.

## Importing 256 mm MakerWorld / Printables files onto a 220 mm bed

Many downloaded `.3mf` projects target 256 mm multi-colour beds:
- **Split plates instead of scaling down** — scaling shrinks screw bores, magnet pockets and sliding joints. Move parts onto separate 220 mm plates at 100% scale.
- **Match the physical nozzle** — re-select the actual 0.4 mm or 0.6 mm 5M Pro preset rather than keeping the download's machine profile.
- **Strip prime towers and check designer supports** — remove multi-nozzle wipe towers, split accent pieces onto separate single-colour plates (or verify an actual `M25` pause for flat raised text), and inspect imported support/infill settings in Preview.

## Which settings are facts?

The [5M Pro manual, sections 1.2, 4 and 5](https://wiki.flashforge.com/resource/adventurer_series_manual/260529-ad5mp%E8%AF%B4%E6%98%8E%E4%B9%A6-%E4%B8%AD%E8%8B%B1-%E6%A0%87%E5%87%86%E7%89%88-fx.pdf) lists one extruder, a 220 mm cube, a default 0.4 mm nozzle, 0.25/0.6/0.8 mm options and 600 mm/s maximum **travel**. Confirm the installed diameter before slicing. Use the spool maker's range and a known profile. The storefront lists a 100 °C platform while that manual lists 110 °C. This repo uses 100 °C as a conservative diagnostic ceiling until the exact hardware is verified.

- For fine markings, first check whether the existing nozzle resolves the strokes. For larger walls, compare slices of the same model before choosing a wider nozzle. No fixed time saving is guaranteed.
- The manual groups PLA/PETG with 0.4 mm and TPU/PLA-CF/PETG-CF with 0.6 or 0.8 mm. Check the specific filament and installed nozzle material. For abrasive composites this project requires confirmed wear-resistant hardware. The Orca [0.6 mm](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/resources/profiles/Flashforge/machine/Flashforge%20Adventurer%205M%20Pro%200.6%20Nozzle.json) and [0.8 mm](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/resources/profiles/Flashforge/machine/Flashforge%20Adventurer%205M%20Pro%200.8%20Nozzle.json) presets specify hardened steel. A preset can't identify an installed nozzle.
- Stay with the slicer the owner knows. The [Flash Studio Desktop guide](https://wiki.flashforge.com/en/Flash-Studio/Flash-Studio-Desktop/quick_start_guide) covers Windows 10 and later. Ask for a screenshot if using FlashPrint, Orca-FlashForge or a different version. Check the Pro preset and nozzle after importing any model.

## Reading a local diagnostic

For a confirmed 0.4 mm PLA job from the centred Orca preset, the assistant can run this from the repo folder on Windows.

```powershell
.\run.cmd audit-gcode "my part.gcode" PLA printers\flashforge_adventurer_5m_pro.json --origin center --nozzle-mm 0.4
```

- The Orca profiles above use −110 to +110 mm in X and Y. Use `--origin corner` only for 0 to 220 mm files. Corner remains the legacy command default. The repo reserves 5 mm per side for model checks. Its own 3MF designs use corner coordinates.
- The diagnostic counts pause commands, compares recognized nozzle and material headers, and checks straight extrusion moves. Empty header lists mean unknown. The startup purge line in Orca's profile can trigger the edge warning even with a centred part. Inspect the flagged path before drawing a conclusion. Don't delete the purge line to make a check pass.
- Machine ceilings don't establish a safe temperature for a spool. The diagnostic can't verify physical settings, every firmware command, arc paths or a successful resume. Use the actual slicer's layer preview and the printer manual.
