---
name: cad-print-preflight
description: Older-MacBook-Air-safe, beginner-friendly 3D printing preflight, FlashForge Adventurer 5M Pro nozzle-swap & first-layer safety gates, read-only Wi-Fi/camera monitoring, and standards-compliant 3MF/STL verification.
---

# CAD Print Preflight Skill (FlashForge Adventurer 5M Pro — Low-CPU & Non-Techy First)

*(Mirrored from `.agents/skills/cad-print-preflight/SKILL.md` for Gemini CLI compatibility.)*

## Guardrails (Always Enforce)
1. **Zero silent installs & no Xcode popups:** NEVER silently install `uv`, Homebrew, Blender, Docker, FreeCAD, or compilers. Always invoke `./run.sh` (validates args first, avoids Apple's `/usr/bin/python3` Xcode stub, uses `--no-build` prebuilt wheels ONLY after explicit user consent).
2. **Start with zero-install wins:** Offer the pre-built starter files in `examples/ready_to_print/` (`00_FirstLayer_TestSquare_020mm.stl` & `01_AD5M_FitCoupon.stl`) before installing anything locally.
3. **Mandatory Nozzle-Swap & First-Layer Safety (`docs/NOZZLE_SWAP_AND_FIRST_LAYER.md`):** Walk through the 5-step nozzle-swap ritual after every nozzle change and require a Layer 1 check before walking away.
4. **Honest status reporting:** Separate verified geometry checks from estimated slicer values and real-plastic fit tests.

## Workflows
- `./run.sh inspect-machine`
- `./run.sh printer-connect <ip> [serialNumber] [checkCode]` · `./run.sh printer-status` · `./run.sh camera-snap` · `./run.sh printer-selftest`
- `./run.sh solve <spec.json>` (stdlib-only)
- `./run.sh audit-gcode <plate.gcode> PLA` (stdlib-only, experimental diagnostic)
- `./run.sh audit-3mf <out_dir>` · `./run.sh selftest` (optional local `uv`, `--no-build`)
