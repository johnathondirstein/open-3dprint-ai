"""Exercise hidden M2-M5/N52 hardware spec, filament shelf inventory, and preflight guards."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / ("run.cmd" if os.name == "nt" else "run.sh")
PRO = ROOT / "printers/flashforge_adventurer_5m_pro.json"


class HardwareAndInventory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="hw shelf checks ")
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def launch(self, *args, status=0):
        result = subprocess.run([str(LAUNCHER), *map(str, args)], cwd=self.folder,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout

    def test_hardware_spec_04_and_06(self):
        m3 = json.loads(self.launch("hardware-spec", "--nozzle", "0.4", "--material", "PLA", "--size", "M3"))
        self.assertTrue(m3["ok"])
        self.assertEqual(m3["clearanceHolesMm"]["standard"], 3.4)
        self.assertEqual(m3["heatSetInsertBossMm"]["holeDia"], 4.0)

        mag = json.loads(self.launch("hardware-spec", "--nozzle", "0.6", "--material", "PETG", "--magnet", "8x3"))
        self.assertTrue(mag["ok"])
        self.assertEqual(mag["pocketDiaMm"], 8.3)
        self.assertEqual(mag["recommendedMode"], "blind_mating_press")
        self.assertEqual(mag["ferromagneticRisk"], "high")

    def test_inventory_selftest_and_cli(self):
        out = json.loads(self.launch("inventory", "selftest"))
        self.assertTrue(out["ok"])
        self.assertEqual(out["passed"], out["total"])

        shelf = self.folder / "shelf.json"
        added = json.loads(self.launch("inventory", "--shelf", shelf, "add", "pla-black", "PLA", "Matte Black", "--tare-g", "200", "--gross-g", "750"))
        self.assertTrue(added["ok"])
        self.assertEqual(added["spool"]["remainingG"], 550.0)

        weighed = json.loads(self.launch("inventory", "--shelf", shelf, "weigh", "pla-black", "450"))
        self.assertTrue(weighed["ok"])
        self.assertEqual(weighed["spool"]["remainingG"], 250.0)

        deducted = json.loads(self.launch("inventory", "--shelf", shelf, "deduct", "pla-black", "100"))
        self.assertTrue(deducted["ok"])
        self.assertEqual(deducted["spool"]["remainingG"], 150.0)
        self.assertEqual(deducted["spool"]["status"], "low")

    def test_solve_hardware_and_shelf_guards(self):
        spec = self.folder / "hw_spec.json"
        spec.write_text(json.dumps({
            "hardware": [
                {"name": "unsafe_pause", "kind": "magnet", "mode": "pause_embed", "material": "PLA"},
                {"name": "safe_press", "kind": "magnet", "mode": "blind_mating_press", "hasCrushRibs": True, "heightAboveBedMm": 8.0, "material": "PETG"},
            ]
        }), encoding="utf-8")
        report = json.loads(self.launch("solve", spec, PRO, status=1))
        self.assertFalse(report["ok"])
        by_name = {c["check"]: c["passed"] for c in report["checks"]}
        self.assertFalse(by_name["hardware:unsafe_pause"])
        self.assertTrue(by_name["hardware:safe_press"])

    def test_ready_to_print_includes_hardware_coupon(self):
        rtp = ROOT / "examples/ready_to_print"
        self.assertTrue((rtp / "02_AD5M_Hardware_Coupon.3mf").is_file())
        self.assertTrue((rtp / "02_AD5M_Hardware_Coupon.stl").is_file())
