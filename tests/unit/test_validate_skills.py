import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock


MODULE_PATH = Path(__file__).resolve().parents[2] / "tools" / "validate_skills.py"
spec = importlib.util.spec_from_file_location("validate_skills", MODULE_PATH)
validate_skills = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate_skills)


class HostExampleValidationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.skill = self.root / "skills" / "blender-example"
        (self.skill / "examples").mkdir(parents=True)
        (self.skill / "agents").mkdir()
        (self.skill / "SKILL.md").write_text(
            "---\nname: blender-example\ndescription: Inspect a Blender example.\n---\n"
            "Run the optional [host example](examples/host_example.py).\n",
            encoding="utf-8",
        )
        (self.skill / "agents" / "openai.yaml").write_text(
            'interface:\n  display_name: "Example"\n'
            '  short_description: "Inspect an optional Blender example"\n'
            '  default_prompt: "Use $blender-example to inspect this asset."\n',
            encoding="utf-8",
        )
        self.example = self.skill / "examples" / "host_example.py"
        patch = mock.patch.object(validate_skills, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def errors(self):
        errors, warnings = [], []
        validate_skills.check_skill(self.skill, errors, warnings)
        self.assertEqual(warnings, [])
        return errors

    def test_documented_host_example_is_checked_without_importing_dependencies(self):
        self.example.write_text(
            '"""Usage: python host_example.py"""\n'
            "import optional_dependency_that_is_not_installed\n",
            encoding="utf-8",
        )
        self.assertEqual(self.errors(), [])

    def test_invalid_host_example_syntax_fails_validation(self):
        self.example.write_text(
            '"""Usage: python host_example.py"""\ndef broken(:\n', encoding="utf-8"
        )
        errors = self.errors()
        self.assertTrue(any("examples/host_example.py: syntax error" in e for e in errors), errors)

    def test_host_example_needs_usage_guidance(self):
        self.example.write_text('"""Optional example without instructions."""\n', encoding="utf-8")
        errors = self.errors()
        self.assertTrue(any("examples/host_example.py: docstring lacks 'Usage'" in e for e in errors), errors)
