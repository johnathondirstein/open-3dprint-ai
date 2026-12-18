# Open 3D Print AI — First-Principles Engineering Superpowers for Google Gemini & Single-Nozzle Printers

Turn **Google Gemini** (Web Gems, Gemini CLI, or Antigravity) into an empirical mechanical engineer for your **FlashForge Adventurer 5M Pro** (or Adventurer 5M / any single-nozzle FDM printer).

No guesswork. No glue. No wasted 8-hour prints. Every design is mathematically checked **before CAD**, proven collision-free & support-free on the **real exported `.3mf` triangles**, swept along real **SE(3) human assembly paths**, visually inspected in **4-view true-color renders**, and X-rayed on the **real sliced `.gcode`**.

## 30-Second Quick Start

### Option A — Using Google Gemini in Your Browser (Zero Setup!)
1. Open [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md).
2. Go to **gemini.google.com → Gems → New Gem**, paste the prompt into **Instructions**, and upload `printers/flashforge_adventurer_5m_pro.json`, `ONBOARDING_GRILL_ME.md`, and `docs/ENGINEERING_LAWS.md` as Knowledge files.
3. Say **"Grill me to set up my Adventurer 5M Pro"**—Gemini will interview you on your exact nozzles, spools, dryer, and build goals, then run physics math first on every future build.

### Option B — Full Empirical Verification Pipeline (Antigravity / Gemini CLI / Terminal)
Requires only [`uv`](https://docs.astral.sh/uv/) (works on macOS, Windows, Linux—zero global Python mess):

```bash
# 1. Verify the engineering kernel itself (15 adversarial self-tests)
uv run --with numpy --with manifold3d python tools/cad_preflight.py selftest

# 2. Run Stage 1 pre-CAD physics for FlashForge Adventurer 5M
uv run --with numpy --with manifold3d python tools/cad_preflight.py solve \
  --spec examples/sample_solve_spec.json \
  --printer printers/flashforge_adventurer_5m_pro.json

# 3. Build the starter AD5M Fit Coupon + 2-Color Glue-Free Snap Desk Box
uv run --with numpy --with manifold3d python examples/ad5m_fit_coupon_and_snap_box.py --out out/ad5m_demo

# 4. Run Stage 2 real-mesh proof (watertight, 220x220 bounds, <=45 deg overhangs, 0 collisions, gravity, SE(3) drop-in)
uv run --with numpy --with manifold3d python tools/cad_preflight.py audit-3mf \
  --project-dir out/ad5m_demo \
  --printer printers/flashforge_adventurer_5m_pro.json

# 5. Render 4-view true-color preview PNG
uv run --with numpy --with matplotlib python tools/render_preview.py \
  --input out/ad5m_demo/AD5M_SnapBox_Assembled.3mf \
  --out out/ad5m_demo/preview.png
```

Then slice `out/ad5m_demo/00_AD5M_FitCoupon.3mf` in **OrcaSlicer / Orca-FlashForge** and optionally X-ray your `.gcode` before printing:

```bash
uv run --with numpy --with manifold3d python tools/cad_preflight.py audit-gcode \
  --gcode path/to/Plate_01.gcode \
  --printer printers/flashforge_adventurer_5m_pro.json \
  --material PLA
```

## What's Inside
| File | Purpose |
|---|---|
| [`GEMINI.md`](GEMINI.md) | Drop-in repo brain for Google Gemini CLI & Antigravity |
| [`ONBOARDING_GRILL_ME.md`](ONBOARDING_GRILL_ME.md) | 10-question interactive first-run interview to customize Gemini to your exact AD5M Pro & shelf |
| [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md) | Single copy-paste System Instruction for Google Gemini Web Gems |
| [`.gemini/skills/cad-print-preflight/SKILL.md`](.gemini/skills/cad-print-preflight/SKILL.md) | Portable Antigravity / Gemini CLI engineering skill |
| [`tools/cad_preflight.py`](tools/cad_preflight.py) | Executable pre-CAD physics solver, 3MF/SE(3) proof engine, G-code X-ray, and adversarial self-test |
| [`tools/render_preview.py`](tools/render_preview.py) | 4-view true-color `.3mf` visual inspection renderer |
| [`printers/flashforge_adventurer_5m.json`](printers/flashforge_adventurer_5m.json) | Verified FlashForge Adventurer 5M hardware twin (`220×220×220 mm`, Klipper, `0.4/0.6/0.8 mm` nozzles) |
| [`printers/flashforge_adventurer_5m_pro.json`](printers/flashforge_adventurer_5m_pro.json) | FlashForge Adventurer 5M Pro twin (enclosed + HEPA/carbon for ASA) |
| [`examples/ad5m_fit_coupon_and_snap_box.py`](examples/ad5m_fit_coupon_and_snap_box.py) | 12-minute AD5M clearance Fit Coupon + single-nozzle 2-color glue-free desk box |
| [`docs/ENGINEERING_LAWS.md`](docs/ENGINEERING_LAWS.md) | 20 field-proven physics, anisotropy, kinematics & lightweighting laws |
| [`docs/ADVENTURER_5M_GUIDE.md`](docs/ADVENTURER_5M_GUIDE.md) | Empirical AD5M / 5M Pro OrcaSlicer profiles & 3 zero-waste 1-nozzle multi-color tricks |
| [`docs/GEMINI_SUPERPOWERS_PLAYBOOK.md`](docs/GEMINI_SUPERPOWERS_PLAYBOOK.md) | Prompting formula & 2-pass adversarial red-team method to 10× any AI hardware build |

## License
MIT — fork it, add your own printer twin in `printers/`, and share what you build!
