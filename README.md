# Gemini for the FlashForge Adventurer 5M Pro

**[Copy these instructions into Gemini](PROMPT_FOR_GEMINI_WEB.md)** to give it the context it needs to help with your own prints. That's all you need to get started on your ASUS Vivobook. You can use the instructions in a regular chat without downloading anything.

Already have a question? Add it under the instructions. Otherwise Gemini starts with a short [interview](ONBOARDING_GRILL_ME.md) about what you print, your slicer and what you'd like to improve. You can use it just to learn what's possible with one nozzle.

## Ways to ask for help

| What you'd like to do | What to ask |
|---|---|
| Make a two-colour badge | “Compare raised letters with a single colour change against a separately printed insert. Show where the colours share a layer and what that rules out.” |
| Get a cleaner visible face | “Here's my sliced preview. Compare two orientations. Show where the seam, supports and bed texture will land.” |
| Use less filament | “Keep the mounting holes and outside dimensions. Suggest one change, then compare the grams and time in my two slicer screenshots.” |
| Rescue a weak part | “Here's where it cracked and how it was loaded. What would you change first, and what result would prove you wrong?” |
| Fit a larger part | “Find a split that hides the joint. Show the assembly order and which dimensions you need from me before you model it.” |

For better follow-ups, tell Gemini what must stay the same. If you share a slicer screenshot, crop out printer codes and account details. Ask for a reusable summary of your setup so you can bring it to another chat.

## Optional local tools

If you use Google Antigravity on Windows 10 or 11, extract the ZIP in File Explorer, open the folder and ask it to read [GEMINI.md](GEMINI.md) before answering your question. Only use local checks when you want them.

- The [single-nozzle guide](docs/ADVENTURER_5M_GUIDE.md) covers colour changes, separate parts, slicer previews and what FlashForge documents. The [follow-up prompts](docs/GEMINI_SUPERPOWERS_PLAYBOOK.md) show how to refine an answer.
- On Windows, the assistant uses [run.cmd](run.cmd). The laptop check uses built-in Windows tools. Existing Bash users can keep using [run.sh](run.sh). Python 3.9+ enables local calculations, G-code diagnostics and optional read-only monitoring. Generating geometry and previews requires optional Python 3.12 and uv with prebuilt packages. Ask what will be downloaded before agreeing.
- Keep using your slicer. The [printer profile](printers/flashforge_adventurer_5m_pro.json) contains **starting assumptions**. Confirm the installed nozzle and filament. The [diagnostics](tools/cad_preflight.py) can't verify hardware, predict a perfect fit or authorize printing. Check your final sliced layers.
- For an actual nozzle change or a first-layer problem, see [FlashForge's procedure and troubleshooting notes](docs/NOZZLE_SWAP_AND_FIRST_LAYER.md).
- [Wi-Fi and camera](tools/ad5m_wifi.py) are opt-in. Never paste a serial number, check code or connection file into chat. Windows stores local settings and the default snapshot under `%LOCALAPPDATA%\Open3DPrintAI`. Settings are plain text, so keep them private. You stay in control of printing.

## License

[MIT](LICENSE)
