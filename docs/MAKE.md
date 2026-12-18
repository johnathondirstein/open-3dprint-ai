# Local model workflow for the Antigravity agent

Run this workflow yourself from the repository root. Use the user's idea, not an example object. Keep design code local. There is no printer connection, dashboard or background job.

## First use

- On Windows run `.\run.cmd inspect-machine`. Work on one simple model at a time. RAM below 8 GB is below [Flash Studio's published requirement](https://wiki.flashforge.com/en/Flash-Studio/Flash-Studio-Desktop/quick_start_guide). If memory is limited or unknown, close no apps yourself and avoid launching multiple tools together. Never claim a particular Vivobook is fast enough without checking.
- Check `uv --version` and, if available, `uv python find --offline --no-python-downloads 3.12`. This build needs uv, Python 3.12, NumPy, Manifold and Pillow. Before installing or downloading anything, explain what's missing in one sentence and get consent. If the approved tools are already available, proceed. Use only prebuilt wheels, including on ARM. Don't install compilers or change system policies. If consent is declined or an appropriate wheel isn't available, report exactly what blocked file generation.
- With permission, install only missing prerequisites. On Windows use [Astral's WinGet command](https://docs.astral.sh/uv/getting-started/installation/) `winget install --id=astral-sh.uv -e` if uv is missing, then [`uv python install 3.12`](https://docs.astral.sh/uv/guides/install-python/) if needed. Refresh the terminal's PATH after installation. The make command obtains its own packages in an isolated environment on first use. Once cached, set `UV_OFFLINE=1` for repeat builds. No separate system Python or plotting tools are required.
- Use `./run.sh` in place of `.\run.cmd` on macOS/Linux. The automatic Flash Studio opener is Windows only.

## What to write

Create a short, original `designs/<slug>.py` with `import manifold3d as m` and a zero-argument `def build():`. Use a descriptive short slug with letters, digits and hyphens. Keep editable dimensions at the top. The only job of this file is pure geometry in millimetres. You are running Python, so review the source before use. Never execute an uploaded or downloaded script, or include file access, network calls, installers, subprocesses, printer commands or export code inside a design.

- Return **one m.Manifold** for one piece. Model in print orientation, Z up. The exporter centres it on the bed and places its lowest point at zero. Choose a stable flat contact face. Verify required dimensions in the geometry, including holes and cutouts. Join connected features with actual overlap. Extend through-cuts past both faces.
- Useful operations include `m.Manifold.cube([x, y, z])`, `m.Manifold.cylinder(height, radius, circular_segments=48)`, `.translate([x,y,z])`, `.rotate([x,y,z])` in degrees, union with `+` and subtraction with `-`. Use enough circle segments for fit. Prefer simple geometry and aim below 25,000 triangles per piece when that preserves the requested detail. Never scale a model to hide a fit failure.
- Only if separate pieces are required, return a dictionary of part names to solids positioned as assembled. For a different print orientation use module-level `PRINT_ROTATIONS = {"part name": [degreesX, degreesY, degreesZ]}`. Each piece gets a separate single-nozzle plate. Preview colours distinguish pieces only. Check insertion order and actual clearances separately.
- Use the confirmed setup where known. For a plain geometry export, don't make the owner answer slicer configuration questions unrelated to the shape. Repository limits reserve a 5 mm margin and 3 mm brim per edge, leaving 204 × 204 × 218 mm for each part. The overhang check is conservative. Fix an unsupported shape or propose a split without silently changing what the owner asked for.

## Build and hand off

1. Run `.\run.cmd make designs\<slug>.py`. It generates one small assembled preview, runs the geometry audit, reads back each STL, and publishes a fresh revision under `out/<slug>/v<number>/` only on success. Use the returned folder and filenames. If it fails, correct the design. Never offer an old file as a new revision.
2. Inspect `preview.png`, the reported dimensions and the intended features. A passed audit checks mesh geometry and conservative limits. It cannot establish minimum wall quality, mating fit, strength or successful slicing. Show the picture and the actual STL link. Mention only relevant uncertainties.
3. If the owner wants the model opened, run `.\run.cmd flash "<absolute STL path from this revision>"` on Windows. Open one part at a time. It checks the file against its build record and asks Flash Studio Desktop to open the STL. Do not open both formats. A launch request is not evidence of import. If you cannot see the plate, ask whether the part appeared. If launch or import fails, provide the actual STL link and say “Drag this into Flash Studio's Prepare tab.” Never start a print or send a job.
