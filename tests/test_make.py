"""Build real models in an isolated folder. No printer or slicer is contacted."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.flash import open_plate

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("uv"), "model generation requires uv")
class ModelWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="model test ")
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.launcher = self.workspace / ("run.cmd" if os.name == "nt" else "run.sh")
        shutil.copy2(ROOT / self.launcher.name, self.launcher)
        for folder in ("tools", "printers"):
            shutil.copytree(ROOT / folder, self.workspace / folder, ignore=shutil.ignore_patterns("my_*", "__pycache__"))
        self.design = self.workspace / "my part.py"

    def build(self, body, status=0):
        self.design.write_text("import manifold3d as m\n\ndef build():\n    " + body + "\n", encoding="utf-8")
        result = subprocess.run([str(self.launcher), "make", self.design.name], cwd=self.workspace,
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        if status:
            return result.stderr
        data = json.loads(result.stdout)
        folder = Path(data["folder"])
        self.assertFalse(data["sliced"])
        self.assertTrue((folder / "preview.png").read_bytes().startswith(b"\x89PNG"))
        self.assertEqual((folder / "design.py").read_bytes(), self.design.read_bytes())
        self.assertTrue(json.loads((folder / "checks.json").read_text())["audit"]["ok"])
        for part in data["plates"]:
            stl = (folder / part["stl"]).read_bytes()
            self.assertEqual(len(stl), 84 + 50 * struct.unpack_from("<I", stl, 80)[0])
            with zipfile.ZipFile(folder / part["3mf"]) as archive:
                self.assertIn(b'millimeter', archive.read("3D/3dmodel.model"))
        return folder, data["plates"]

    def test_custom_model_and_revision(self):
        first, plates = self.build("return m.Manifold.cylinder(4, 46, circular_segments=96) - "
                                   "m.Manifold.cylinder(3, 42, circular_segments=96).translate([0,0,2])")
        self.assertEqual(plates[0]["sizeMm"], [92, 92, 4])
        old = (first / plates[0]["stl"]).read_bytes()
        second, plates = self.build("return m.Manifold.cube([32, 24, 8])")
        self.assertEqual(plates[0]["sizeMm"], [32, 24, 8])
        self.assertNotEqual(first, second)
        self.assertEqual((first / plates[0]["stl"]).read_bytes(), old)

    def test_parts_on_separate_plates(self):
        _, plates = self.build('return {"base": m.Manifold.cube([30,30,4]), '
                               '"top": m.Manifold.cube([20,20,5]).translate([5,5,4])}')
        self.assertEqual([p["sizeMm"] for p in plates], [[30, 30, 4], [20, 20, 5]])

    def test_failed_models_never_publish(self):
        for body, error in [
            ("m.Manifold()", "non-empty"),
            ("m.Manifold.cube([211,40,6])", "plates_bed_bounds"),
            ("m.Manifold.cube([2,2,2]) + m.Manifold.cube([2,2,2]).translate([0,0,8])", "disconnected"),
            ('{"one":m.Manifold.cube([5,5,5]),"two":m.Manifold.cube([4,4,4])}', "assembled_zero_collisions"),
            ("m.Manifold.cube([10,10,5]) + m.Manifold.cube([20,10,5]).translate([0,0,4])", "overhangs"),
        ]:
            with self.subTest(error=error):
                self.assertIn(error, self.build("return " + body, status=1))
        self.assertFalse(list(self.workspace.rglob("*.stl")))
        self.assertFalse(list(self.workspace.rglob("*.3mf")))

    def test_checked_flash_handoff(self):
        folder, plates = self.build("return m.Manifold.cube([18, 22, 4])")
        stl = folder / plates[0]["stl"]
        root = self.workspace / "out"
        with self.assertRaises(FileNotFoundError):
            open_plate(stl, [], root)
        with patch("tools.flash.subprocess.Popen") as launch:
            exe = self.workspace / "Flash Studio.exe"
            exe.touch()
            reply = open_plate(stl, [self.workspace], root)
            self.assertFalse(reply["importConfirmed"])
            self.assertEqual(launch.call_args.args[0], [str(exe), str(stl)])
            stl.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                open_plate(stl, [self.workspace], root)
            launch.assert_called_once()
        if os.name == "nt":
            result = subprocess.run([str(self.launcher), "flash", str(stl)], cwd=self.workspace,
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no longer matches", result.stderr)
