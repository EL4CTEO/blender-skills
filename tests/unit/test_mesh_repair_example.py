"""The optional handoff must fail closed on uncertainty and ambiguous selections."""
import copy
import importlib.util
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "skills/blender-asset-qa/examples/mesh_repair_mcp.py"
SPEC = importlib.util.spec_from_file_location("mesh_repair_example", EXAMPLE)
example = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(example)


class MeshRepairExampleTests(unittest.TestCase):
    def inventories(self):
        loops = {"fingerprint": "current", "version": 0, "total": 4,
                 "next_offset": None, "warnings": [], "elements": []}
        vertices = {"fingerprint": "current", "version": 0, "next_offset": None, "elements": []}
        for row, (radius, z) in enumerate(((1, -.25), (1, .25), (.5, -.25), (.5, .25))):
            ids = list(range(row*16, (row+1)*16))
            loops["elements"].append({"vertex_indices": ids, "complete": True, "closed": True,
                                      "incident_winding": "same" if row % 2 else "opposite"})
            vertices["elements"].extend({"index": index, "position": [
                radius*math.cos(2*math.pi*j/16), radius*math.sin(2*math.pi*j/16), z]}
                for j, index in enumerate(ids))
        return loops, vertices

    def test_review_opt_in_never_accepts_failure_or_unrecognized_verdict(self):
        for status in ("failed", "unknown", "pass", None):
            self.assertFalse(example.delivery_allowed(status, True))
        self.assertFalse(example.delivery_allowed("needs_review", False))
        self.assertTrue(example.delivery_allowed("needs_review", True))
        self.assertTrue(example.delivery_allowed("ready", False))

    def test_mixed_radius_loop_cannot_cap_or_cross_the_bore(self):
        loops, vertices = self.inventories()
        vertices["elements"][1]["position"][0] *= .5
        vertices["elements"][1]["position"][1] *= .5
        with self.assertRaisesRegex(ValueError, "collar band"):
            example.bridge_operations(loops, vertices)

    def test_stale_and_incomplete_elements_are_rejected(self):
        loops, vertices = self.inventories()
        stale = copy.deepcopy(vertices)
        stale["version"] = 1
        with self.assertRaisesRegex(ValueError, "different revisions"):
            example.bridge_operations(loops, stale)
        loops["elements"][0]["complete"] = False
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            example.bridge_operations(loops, vertices)

    def test_reversed_angular_pairing_is_not_silently_bridged(self):
        loops, vertices = self.inventories()
        ids = loops["elements"][1]["vertex_indices"]
        loops["elements"][1]["vertex_indices"] = ids[:1] + ids[:0:-1]
        with self.assertRaisesRegex(ValueError, "correspondence"):
            example.bridge_operations(loops, vertices)

    def test_each_band_is_joined_to_its_matching_radius(self):
        loops, vertices = self.inventories()
        operations = example.bridge_operations(loops, vertices)
        self.assertEqual(len(operations), 2)
        for operation in operations:
            a, b = (operation["parameters"][key] for key in ("loop_a", "loop_b"))
            self.assertEqual({index//16 for index in a+b}, {0, 1} if a[0] == 0 else {2, 3})

    def test_help_requires_no_third_party_site_packages(self):
        result = subprocess.run([sys.executable, "-S", str(EXAMPLE), "--help"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--accept-needs-review", result.stdout)


if __name__ == "__main__":
    unittest.main()
