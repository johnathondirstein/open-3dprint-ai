# Open 3D Print AI — Friendly 3D Printing Co-Pilot for Google Antigravity & FlashForge Adventurer 5M Pro

Turn **Google Antigravity** (or Gemini in your browser) into a calm, plain-English 3D printing co-pilot for your **FlashForge Adventurer 5M Pro**.

**Start printing in 2 minutes with ZERO coding, ZERO terminal commands, and ZERO forced software installs** — designed to be super gentle on older MacBook Airs.

---

## Quick Start (Pick One!)

### Option 1 — In Google Antigravity (Recommended!)
1. Download or open this repo folder in **Antigravity**.
2. Paste this exact message into chat:
   > **"I'm using a FlashForge Adventurer 5M Pro and an older MacBook Air. Help me get my first great print. Ask me two simple questions at a time. Use the FlashForge slicer I already have. Don't install anything or connect to my printer without asking. Show me what to click and how to recognize a good first layer."**
3. Antigravity automatically reads [`GEMINI.md`](GEMINI.md) and [`.agents/skills/cad-print-preflight/SKILL.md`](.agents/skills/cad-print-preflight/SKILL.md), detects your Mac specs and which FlashForge slicer you already have (**FlashPrint 5**, **Orca-FlashForge**, or **Flash Studio Desktop**), and guides you step-by-step in plain English.

### Option 2 — Ready-To-Print Starter Files Right Now (Zero Python / Zero Installs!)
Drag these straight into **FlashPrint 5**, **Orca-FlashForge**, or **Flash Studio Desktop**:
- **[`examples/ready_to_print/00_FirstLayer_TestSquare_020mm.stl`](examples/ready_to_print/00_FirstLayer_TestSquare_020mm.stl)** — 3-minute single-layer square to verify bed adhesion and nozzle height.
- **[`examples/ready_to_print/01_AD5M_FitCoupon.stl`](examples/ready_to_print/01_AD5M_FitCoupon.stl)** (or [`.3mf`](examples/ready_to_print/01_AD5M_FitCoupon.3mf)) — Labelled clearance gauge (`1 / 2 / 3 / 4` raised dots = `0.15 / 0.20 / 0.25 / 0.30 mm`, corner orientation notch, and handled test peg) so future custom parts fit your exact printer on print #1!

### Option 3 — Google Gemini in Your Browser (Runs in the Cloud)
Paste [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md) into **[gemini.google.com](https://gemini.google.com) → Gems → New Gem**, attach `printers/flashforge_adventurer_5m_pro.json`, `ONBOARDING_GRILL_ME.md`, and `docs/NOZZLE_SWAP_AND_FIRST_LAYER.md`, and say *"Grill me to set up my FlashForge Adventurer 5M Pro"*.

---

## Why It's Safe on Older MacBook Airs & Beginners
- **Zero silent installs:** Never downloads software behind your back, never triggers macOS's Xcode Command Line Tools popup, and bans heavy apps (no Blender, Docker, FreeCAD, Homebrew, or C++ compiles).
- **Mandatory 5M Pro Nozzle-Swap & First-Layer Safety ([`docs/NOZZLE_SWAP_AND_FIRST_LAYER.md`](docs/NOZZLE_SWAP_AND_FIRST_LAYER.md)):** Prevents the #1 5M Pro `0.6 mm` nozzle-snap trap (flush red latches, rear 4-pin connector check, matching touchscreen + slicer nozzle size, full Bed Leveling + PID calibration, and Layer 1 photo checks).
- **Optional Read-Only Wi-Fi & Built-In Camera Monitor ([`tools/ad5m_wifi.py`](tools/ad5m_wifi.py)):** Uses built-in Python only (zero extra packages) to check live temps/progress and grab a bed snapshot to spot obvious detachment or spaghetti — strictly read-only, with credentials stored privately in `.gitignore`d `0600` config.
- **Goldmine Research Prompts ([`docs/GOLDMINE_RESEARCH_PROMPTS.md`](docs/GOLDMINE_RESEARCH_PROMPTS.md)):** Copy-paste prompts so Gemini scouts GitHub, Reddit (`r/FlashForge`, `r/3Dprinting`, `r/functionalprint`), X.com, and Google for real verified tricks and open-source models.

---

## What's Inside
| File | What It Does |
|---|---|
| [`GEMINI.md`](GEMINI.md) | Root workspace rulebook Antigravity loads automatically |
| [`.agents/skills/cad-print-preflight/SKILL.md`](.agents/skills/cad-print-preflight/SKILL.md) | Antigravity workspace skill (mirrored in `.gemini/skills/` for Gemini CLI) |
| [`docs/NOZZLE_SWAP_AND_FIRST_LAYER.md`](docs/NOZZLE_SWAP_AND_FIRST_LAYER.md) | 1-page survival guide: 5-step nozzle-swap ritual, PEI dish-soap wash, PLA lid-open rule, Layer 1 photo guide |
| [`ONBOARDING_GRILL_ME.md`](ONBOARDING_GRILL_ME.md) | 3-round beginner-first onboarding interview |
| [`examples/ready_to_print/`](examples/ready_to_print/) | Ready-to-slice `.stl` & `.3mf` First-Layer Test Square + Labelled Fit Coupon (zero Python required) |
| [`tools/ad5m_wifi.py`](tools/ad5m_wifi.py) | Optional zero-dependency read-only Wi-Fi & built-in camera monitor |
| [`tools/cad_preflight.py`](tools/cad_preflight.py) | Stdlib physics & fail-closed G-code diagnostic + standards-valid 3MF geometry checker |
| [`printers/flashforge_adventurer_5m_pro.json`](printers/flashforge_adventurer_5m_pro.json) | FlashForge Adventurer 5M Pro hardware twin (`220×220×220 mm`, `0.25/0.4/0.6/0.8 mm` nozzles, PLA/PETG/TPU/PETG-CF/ASA/ABS) |
| [`docs/ADVENTURER_5M_GUIDE.md`](docs/ADVENTURER_5M_GUIDE.md) | FlashPrint 5 & Orca-FlashForge / Flash Studio Desktop button map & profiles |
| [`docs/GOLDMINE_RESEARCH_PROMPTS.md`](docs/GOLDMINE_RESEARCH_PROMPTS.md) | Prompts for scouting open-source tools, Reddit, X.com & Google tricks |
| [`docs/ENGINEERING_LAWS.md`](docs/ENGINEERING_LAWS.md) | 20 field-tested 3D printing physics & design laws |
| [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md) | Copy-paste setup for Google Gemini in the browser |

## License
MIT — free to share, fork, and adapt for any 3D printer.
