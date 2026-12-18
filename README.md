# Open 3D Print AI — Push-Button 3D Printing Superpowers for Google Gemini & FlashForge Adventurer 5M Pro

Turn **Google Gemini** into your personal 3D printing engineer for your **FlashForge Adventurer 5M Pro** (or any single-nozzle printer).

**No coding. No terminal commands. No glue. No wasted prints. Featherweight on older laptops (including older MacBook Airs).**

Just tell Gemini what you want to print in plain English. The AI automatically checks your Mac's specs and which FlashForge slicer you have (**Orca-FlashForge** or **FlashPrint 5**), handles all the engineering math, creates ready-to-slice `.3mf` files, proves every piece fits together with zero supports, shows you a picture first, and gives you the exact 3 buttons to click in your FlashForge slicer.

---

## Pick Your Setup (Both Are Idiot-Proof!)

### Option 1 — Easiest & Uses **0% of Your MacBook Air CPU** (Browser Only!)
Nothing to download or install on your Mac. Everything runs inside Google's cloud.

1. Download or copy these 4 small text files from this page:
   - [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md)
   - [`printers/flashforge_adventurer_5m_pro.json`](printers/flashforge_adventurer_5m_pro.json)
   - [`ONBOARDING_GRILL_ME.md`](ONBOARDING_GRILL_ME.md)
   - [`docs/ENGINEERING_LAWS.md`](docs/ENGINEERING_LAWS.md)
2. Go to **[gemini.google.com](https://gemini.google.com) → Gems → New Gem** (name it **"5M Pro Engineer"**).
3. Copy-paste the text inside [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md) into the **Instructions** box, and attach the other 3 files under **Knowledge**.
4. Hit **Save**, open your new Gem, and type:
   > **"Grill me to set up my FlashForge Adventurer 5M Pro"**

That's it! Gemini will ask you a few simple questions about your nozzles and spools, remember your setup, and walk you through every print in plain English.

---

### Option 2 — Full Auto-Pilot in Antigravity / Gemini CLI (AI Does Everything For You!)
If you use **Google Antigravity** or **Gemini CLI** on your MacBook Air, the AI can actually build the 3D `.3mf` files, test-fit them mathematically, and show you preview images automatically — **without you ever typing a command**.

1. Click **Code → Download ZIP** (or open this GitHub link directly inside Antigravity).
2. Open the folder in Antigravity and paste this exact message into chat:
   > **"I'm not techy and I'm on an older MacBook Air. Handle all setup for me quietly on low CPU, then grill me to set up my FlashForge Adventurer 5M Pro."**
3. **Never touch the terminal.** The AI reads [`GEMINI.md`](GEMINI.md) automatically, keeps CPU usage featherweight (`1` thread, low priority, no heavy apps like Blender or Docker), and creates ready-to-print `.3mf` files for OrcaSlicer.

#### What Your First Chat Looks Like
- You: *"Make me a snap-together desk stand for my iPhone and AirPods, black and gray, no glue."*
- AI: Asks 2 quick questions if needed → calculates strength & clearances → checks that every part fits your `220×220 mm` 5M Pro bed with zero supports → shows you a 4-angle preview image → hands you ready-to-print `.3mf` plates + a quick 12-minute **Fit Test Coupon** so you never waste a whole spool.

---

## Built Specifically to Keep Older MacBook Airs Cool & Fast
- **Auto-adapts to your Mac & slicer:** On chat #1, Gemini runs a 0.1-second check (`./run.sh inspect-machine`) to see your MacBook Air's CPU/RAM and whether you use **FlashPrint 5** or **Orca-FlashForge**, so it never overloads your laptop and always uses your slicer's exact menu names.
- **Zero bloat:** Never installs Blender, Docker, FreeCAD, Homebrew, Conda, or heavy background apps.
- **Single-threaded & quiet:** Every local check runs through [`./run.sh`](run.sh) at low OS priority (`nice -n 10`, `1` CPU thread) so Safari, Finder, and your FlashForge slicer never lag and your fans stay quiet.
- **Fast 1-second previews:** Uses a tiny lightweight 3D preview renderer (~60 MB RAM, <1 second) instead of heavy GPU rendering.

---

## What's Inside (Your AI Reads All of This Automatically)
| File | What It Does |
|---|---|
| [`GEMINI.md`](GEMINI.md) | The AI's rulebook: handles everything for you, speaks plain English, protects your laptop CPU |
| [`ONBOARDING_GRILL_ME.md`](ONBOARDING_GRILL_ME.md) | The 10 quick setup questions Gemini asks on day 1 to match your exact printer & filament shelf |
| [`PROMPT_FOR_GEMINI_WEB.md`](PROMPT_FOR_GEMINI_WEB.md) | One-click copy-paste brain for Google Gemini in your browser (0% Mac CPU) |
| [`run.sh`](run.sh) | Low-CPU, single-threaded helper script the AI runs silently behind the scenes |
| [`tools/cad_preflight.py`](tools/cad_preflight.py) | Automatic math & 3D fit checker (checks strength, bed fit, zero supports, zero collisions, real assembly order, and G-code safety) |
| [`tools/render_preview.py`](tools/render_preview.py) | Fast, ultra-light 4-view preview image generator |
| [`printers/flashforge_adventurer_5m_pro.json`](printers/flashforge_adventurer_5m_pro.json) | Exact FlashForge Adventurer 5M Pro specs (`220×220×220 mm`, enclosed HEPA/carbon, `0.4 / 0.6 / 0.8 mm` quick-swap nozzles) |
| [`examples/ad5m_fit_coupon_and_snap_box.py`](examples/ad5m_fit_coupon_and_snap_box.py) | Starter 12-minute Fit Test Coupon + 2-color glue-free snap desk box |
| [`docs/ENGINEERING_LAWS.md`](docs/ENGINEERING_LAWS.md) | 20 field-tested 3D printing physics & design laws |
| [`docs/ADVENTURER_5M_GUIDE.md`](docs/ADVENTURER_5M_GUIDE.md) | Tested Orca-FlashForge / FlashPrint 5 settings + 3 zero-waste multi-color tricks for a 1-nozzle printer |
| [`docs/GOLDMINE_RESEARCH_PROMPTS.md`](docs/GOLDMINE_RESEARCH_PROMPTS.md) | Copy-paste prompts to have Gemini scout GitHub, Reddit, X.com & Google for open-source goldmines, slicer tricks, and 5M Pro mods |
| [`docs/GEMINI_SUPERPOWERS_PLAYBOOK.md`](docs/GEMINI_SUPERPOWERS_PLAYBOOK.md) | Simple prompting tips to get industrial-grade prints from Gemini |

## License
MIT — free to share, remix, and fork for any 3D printer.
