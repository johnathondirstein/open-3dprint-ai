# Adventurer 5M Pro nozzle changes and first-layer problems

Use this when changing hardware or investigating a problem. There is no need to repeat setup to start a design conversation.

## Changing the nozzle

Follow the illustrated [FlashForge 5M Pro FAQ, questions 2 and 3](https://www.flashforge.com/a/docs/adventurer-5m-series/faq-for-adventurer-5m-pro) and [user manual, sections 4 and 5 and troubleshooting](https://wiki.flashforge.com/resource/adventurer_series_manual/260529-ad5mp%E8%AF%B4%E6%98%8E%E4%B9%A6-%E4%B8%AD%E8%8B%B1-%E6%A0%87%E5%87%86%E7%89%88-fx.pdf).

1. Stop printing, power off and let hot parts cool. For damage, a bent connector or a persistent temperature error, leave the machine off and contact FlashForge support. Don't attempt to straighten electrical contacts.
2. Remove the guide tube, cut the filament, press both release buckles and remove the nozzle. Trim the filament at the top as illustrated in the manual.
3. Seat the replacement fully. Check for the click, inspect both red buckles and compare the slot with the bottom of the extruder. It should sit flush. If alignment is unclear, check the manufacturer's illustrations before powering up.
4. Power on, check the nozzle model on the printer and choose the matching slicer profile. Follow the touchscreen loading instructions and confirm smooth extrusion. Re-slice for the new diameter.
5. Clear the platform and nozzle tip. FlashForge's FAQ calls for levelling, vibration testing and PID calibration after replacement. The touchscreen may call PID **Nozzle temperature calibration**. See the [calibration screen](https://wiki.flashforge.com/resource/adventurer_series_manual/adventurer_5m_pro_manual.pdf#page=30).

## Checking a problem

- **Scraping, impacts or a temperature alarm** — Stop the job at the printer. Let it cool before inspection. Check seating and calibration before retrying. Don't compensate for a loose nozzle with an offset.
- **Uneven lines or gaps** — Compare a well-lit close-up with the sliced first layer. Check plate seating, nozzle diameter, extrusion and levelling. One photo rarely identifies a single cause.
- **Corner lift** — Check plate cleanliness and the material's recommended bed settings. Inspect the first contact area in Preview before changing several settings at once.
- **Airflow & enclosure climate** — Section 5.2 of the manual describes external circulation for PLA/PETG and internal circulation for ABS/ASA. Quick reference for the enclosed 5M Pro:

| Material | Door / Top Lid | Filtration Mode | Preheat / Cooldown |
|---|---|---|---|
| **PLA / TPU 95A** | Open or cracked | External circulation | None |
| **PETG** | Closed *(crack on 4 h+ prints)* | Internal HEPA / carbon | 3 min post-print |
| **PETG-CF** *(confirmed 0.6 mm+ hardened)* | Closed | Internal HEPA / carbon | 5 min post-print |
| **ASA / ABS** | Closed | Internal HEPA / carbon | 15 min bed preheat + 10 min post-print vent |

Check the selection when using third-party sliced files and follow filament ventilation requirements.

A camera can reveal large defects. It cannot establish safe operation or replace supervision.
