"""Verify the comparison data and media without requiring Blender or a network."""

import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "docs" / "comparison"
BRIEFS = json.loads((SITE / "protocol" / "briefs.json").read_bytes())
RESULTS = json.loads((SITE / "results.json").read_bytes())


class ComparisonTest(unittest.TestCase):
    def test_one_pair_per_task(self):
        pairs = [(r["task"], r["condition"]) for r in RESULTS["runs"]]
        self.assertCountEqual(
            pairs, [(task, side) for task in BRIEFS["tasks"] for side in ("plain", "skills")]
        )
        for task in BRIEFS["tasks"]:
            with self.subTest(task=task):
                by_side = {r["condition"]: r for r in RESULTS["runs"] if r["task"] == task}
                plain, skills = by_side["plain"], by_side["skills"]
                self.assertEqual(plain["skillsRead"], [])
                self.assertIn("blender-core", skills["skillsRead"])
                self.assertEqual(plain["checks"].keys(), skills["checks"].keys())
                self.assertEqual("movie" in plain, "movie" in skills)
                self.assertEqual(
                    plain["sourceSHA256"].get("input.blend"),
                    skills["sourceSHA256"].get("input.blend"),
                )

    def test_public_media_and_input_hashes(self):
        for run in RESULTS["runs"]:
            with self.subTest(run=run["id"]):
                self.assertEqual(run["calls"], sum(run["callsByType"].values()))
                files = {SITE / run["image"]: run["webpSHA256"]}
                if "movie" in run:
                    files[SITE / run["movie"]] = run["movieSHA256"]
                if "input.blend" in run["sourceSHA256"]:
                    source = ROOT / "examples" / "studio" / (run["task"] + ".blend")
                    files[source] = run["sourceSHA256"]["input.blend"]
                for path, digest in files.items():
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, path.name)
