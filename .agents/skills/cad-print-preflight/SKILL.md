---
name: cad-print-preflight
description: Older-MacBook-Air-safe, beginner-friendly 3D printing preflight, FlashForge Adventurer 5M Pro nozzle-swap & first-layer safety gates, read-only Wi-Fi/camera monitoring, and standards-compliant 3MF/STL verification.
---

# CAD Print Preflight Skill (FlashForge Adventurer 5M Pro — Low-CPU & Non-Techy First)

## Guardrails (Always Enforce)
1. **Zero silent installs & no Xcode popups:** NEVER silently install `uv`, Homebrew, Blender, Docker, FreeCAD, or compilers. Always invoke `./run.sh` (validates args first, avoids Apple's `/usr/bin/python3` Xcode stub, uses `--no-build` prebuilt wheels ONLY after explicit user consent).
2. **Start with zero-install wins:** If local Python/uv isn't installed yet (or the MacBook Air is constrained), immediately offer the pre-built starter files in `examples/ready_to_print/` (`00_FirstLayer_TestSquare_020mm.stl` & `01_AD5M_FitCoupon.stl`) — they drag straight into **FlashPrint 5**, **Orca-FlashForge**, or **Flash Studio Desktop**.
3. **Mandatory Nozzle-Swap & First-Layer Safety (`docs/NOZZLE_SWAP_AND_FIRST_LAYER.md`):** Before ANY print after a nozzle swap (`0.4 -> 0.6 mm`, etc.), walk through the 5-step safety ritual (power OFF, push straight up without squeezing red clips until loud click + flush latches + tug test, check rear 4-pin connector after any crash, update nozzle size on BOTH printer screen and slicer, run full Bed Leveling + Vibration + PID calibration, and inspect Layer 1).
4. **Honest status reporting:** Clearly separate **verified** checks from **estimated / awaiting slicing / awaiting real-plastic test**.

## Workflows (Run Only What Is Needed, One Job At A Time)
- **Detect Mac & FlashForge slicer (`< 0.1 s`, zero installs):** `./run.sh inspect-machine`
- **Read-only Wi-Fi status & built-in camera (stdlib-only, optional):**
  - `./run.sh printer-connect <ip> [serialNumber] [checkCode]`
  - `./run.sh printer-status`
  - `./run.sh camera-snap`
  - `./run.sh printer-selftest`
- **Stage 1 — Analytical Physics (stdlib-only):** `./run.sh solve <spec.json>`
- **Stage 2 — Standards-Valid 3MF & Geometry Audit (optional local `uv`):** `./run.sh audit-3mf <out_dir>`
- **Stage 3 — Streaming Fail-Closed G-Code Diagnostic (stdlib-only, experimental):** `./run.sh audit-gcode <plate.gcode> PLA`
- **Auditor Self-Test:** `./run.sh selftest`
