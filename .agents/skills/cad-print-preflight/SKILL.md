---
name: cad-print-preflight
description: Help a FlashForge Adventurer 5M Pro owner use AI for one-nozzle designs, slicer decisions, local checks and optional read-only monitoring on a Windows ASUS Vivobook.
---

# CAD print preflight

Follow GEMINI.md and ONBOARDING_GRILL_ME.md. The owner knows printing. Answer their question directly. When context is missing, ask up to two questions at once. Use PROMPT_FOR_GEMINI_WEB.md for practical design and troubleshooting guidance. Use actual dimensions, spool, nozzle and slicer. Never require a coupon or restart printer setup.

Read docs/ADVENTURER_5M_GUIDE.md before giving slicer or colour-change guidance. Check which colours share a layer. Verify pause behaviour for the actual profile. For nozzle changes or faults use docs/NOZZLE_SWAP_AND_FIRST_LAYER.md. Keep hardware assumptions, model checks, sliced results and physical fit distinct.

Run from the repository root on Windows. Use `./run.sh` instead of `.\run.cmd` in native Bash. Run only what's relevant. Ask before editing, downloading packages, running scripts from others or accessing the printer.

- Laptop and possible slicers — `.\run.cmd inspect-machine`. If tools are missing, work from screenshots and measurements.
- Local calculations — `.\run.cmd solve <spec.json> [printer.json]`.
- Experimental diagnostic — `.\run.cmd audit-gcode <file.gcode> PLA <printer.json> --origin center --nozzle-mm 0.4` only for that confirmed coordinate system and nozzle. See the guide for limits.
- Optional uv commands with permission — `.\run.cmd preview <assembled.3mf> <out.png>`, `.\run.cmd audit-3mf <folder>`, `.\run.cmd selftest`.
- Read-only, only on request — `.\run.cmd printer-connect <ip>`, `.\run.cmd printer-status`, `.\run.cmd camera-snap`. Keep secrets out of chat and command lines. The owner can use `--prompt` locally for private entry.
- Local simulator — `.\run.cmd printer-selftest`. A simulator pass says nothing about a real printer connection.
