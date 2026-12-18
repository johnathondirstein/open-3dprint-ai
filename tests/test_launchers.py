"""Exercise the native launcher. No real printer, downloads or local profile needed."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / ("run.cmd" if os.name == "nt" else "run.sh")
PRO = ROOT / "printers/flashforge_adventurer_5m_pro.json"


class Launchers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="printer checks ")
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def launch(self, *args, status=0, **env):
        result = subprocess.run([str(LAUNCHER), *map(str, args)], cwd=self.folder,
                                env={**os.environ, **env}, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout

    def test_inspect(self):
        report = json.loads(self.launch("inspect-machine"))
        self.assertIn(report["recommendedMaxPartTriangles"], (25000, 50000))
        self.assertEqual(report["hasRealPython3"], "yes")
        self.assertIn("detectedFlashForgeSlicers", report)

    @unittest.skipUnless(os.name == "nt", "Windows app detection")
    def test_no_python_or_uv(self):
        (self.folder / "Programs" / "Orca-FlashForge").mkdir(parents=True)
        system = Path(os.environ["SystemRoot"]) / "System32"
        env = {"PATH": os.pathsep.join(map(str, (system, system / "WindowsPowerShell/v1.0"))),
               "LOCALAPPDATA": str(self.folder)}
        report = json.loads(self.launch("inspect-machine", **env))
        self.assertEqual(report["hasRealPython3"], "no")
        self.assertEqual(report["hasUv"], "no")
        self.assertIn("Orca-FlashForge", report["detectedFlashForgeSlicers"])
        self.launch("solve", "missing.json", status=1, **env)

    def test_invalid_request(self):
        for args in [(), ("bogus",), ("solve",), ("preview", "missing.3mf"), ("printer-connect",)]:
            self.launch(*args, status=2)

    def test_sample_and_legacy_clearances(self):
        partial = self.folder / "my_ad5m_pro.json"
        partial.write_text('{"clearancesMm":{"samePolymerSliding":0.2}}', encoding="utf-8")
        for profile in (PRO, partial):
            report = json.loads(self.launch("solve", ROOT / "examples/sample_solve_spec.json", profile))
            self.assertTrue(report["ok"])
            self.assertEqual(report["passed"], 6)

    def test_readonly_simulator(self):
        self.assertIn('"passed": 8', self.launch("printer-selftest"))

    def test_single_nozzle_diagnostics(self):
        # Synthetic moves, never sent to a printer.
        job = self.folder / "two colours.gcode"
        good = ("; nozzle_diameter = 0.40\n; filament_type = PLA\nM104 S215\nM140 S60\n"
                "G90\nM83\nG1 X-50 Y-50 Z0.2 F3000\nG1 X50 Y-50 E4 F3000\nM25\n")
        for change, replacement, origin, status in [
            ("M25", "M25", "center", 0),
            ("M25", "M25", "corner", 1),
            ("M25", "M600", "center", 1),
            ("M25", "PAUSE", "center", 1),
            ("M25", "M0", "center", 1),
            ("0.40", "0.6", "center", 1),
            ("PLA", "PETG", "center", 1),
            ("X50", "X106", "center", 1),
        ]:
            with self.subTest(replacement=replacement, origin=origin):
                job.write_text(good.replace(change, replacement), encoding="utf-8")
                report = json.loads(self.launch("audit-gcode", job, "PLA", PRO, "--origin", origin,
                                                "--nozzle-mm", "0.4", status=status))
                self.assertEqual(report["ok"], status == 0)
                if not status:
                    self.assertEqual(report["pauseCommands"]["M25"], 1)
