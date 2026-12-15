"""Hermes adapter contract, exercised without installing the host into CI."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("blender_hermes", ROOT / ".hermes-plugin/__init__.py")
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)


class HermesTests(unittest.TestCase):
    def test_registration_matches_installed_skills(self):
        context = mock.Mock(spec=["register_skill", "register_system_prompt_section"])
        adapter.register(context)
        paths = sorted(ROOT.glob("skills/*/SKILL.md"))
        calls = context.register_skill.call_args_list
        self.assertEqual([c.args[1] for c in calls], paths)
        version = json.loads((ROOT / "package.json").read_text("utf-8"))["version"]
        for call in calls:
            name, path = call.args
            meta = call.kwargs["frontmatter"]
            self.assertEqual(name, path.parent.name)
            self.assertEqual(name, meta["name"])
            self.assertEqual(meta["metadata"]["version"], version)
            self.assertTrue(call.kwargs["description"])
            self.assertEqual(meta["description"], call.kwargs["description"])
        context.register_system_prompt_section.assert_called_once()
        section = context.register_system_prompt_section.call_args
        self.assertIn(str(ROOT / "skills/blender-core/scripts/run_in_blender.py"), section.args[1])
        self.assertLessEqual(len(section.args[1]), section.kwargs["max_chars"])

    def test_incomplete_checkout_leaves_no_partial_registration(self):
        with tempfile.TemporaryDirectory(prefix="Blender plugin ") as tmp:
            root = Path(tmp) / "skills"
            context = mock.Mock()
            with mock.patch.object(adapter, "_skills_root", return_value=root):
                with self.assertRaisesRegex(RuntimeError, "skills"):
                    adapter.register(context)
                for name in ("blender-animation", "blender-core"):
                    (root / name).mkdir(parents=True)
                    (root / name / "SKILL.md").touch()
                    with self.assertRaisesRegex(RuntimeError, "blender-core"):
                        adapter.register(context)
                    self.assertFalse(context.mock_calls)
