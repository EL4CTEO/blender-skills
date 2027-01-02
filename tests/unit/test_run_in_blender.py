import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

MODULE_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "skills",
    "blender-core",
    "scripts",
    "run_in_blender.py",
)
spec = importlib.util.spec_from_file_location("run_in_blender", MODULE_PATH)
run_in_blender = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_in_blender)


class WslBlenderDetectionTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "WSL detection only applies on POSIX hosts")
    def test_finds_windows_blender_on_wsl_mounts(self):
        with tempfile.TemporaryDirectory() as td:
            mount_root = os.path.join(td, "mnt")
            exe = os.path.join(
                mount_root,
                "c",
                "Program Files",
                "Blender Foundation",
                "Blender 5.3",
                "blender.exe",
            )
            os.makedirs(os.path.dirname(exe))
            with open(exe, "w", encoding="utf-8") as f:
                f.write("")

            env = {"WSL_DISTRO_NAME": "Ubuntu", "WSL_MOUNT_ROOT": mount_root}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(run_in_blender.shutil, "which", return_value=None), \
                 mock.patch.object(run_in_blender, "_wslpath", return_value=None):
                self.assertEqual(run_in_blender.find_blender(), exe)

    @unittest.skipIf(os.name == "nt", "manual-install patterns only apply on POSIX hosts")
    def test_find_blender_prefers_higher_patch_version(self):
        self.assertGreater(run_in_blender._ver("/opt/blender-5.3.1/blender"),
                           run_in_blender._ver("/opt/blender-5.3.0/blender"))
        with tempfile.TemporaryDirectory() as td:
            for version in ("5.3.0", "5.3.1"):
                exe = os.path.join(td, f"blender-{version}", "blender")
                os.makedirs(os.path.dirname(exe))
                Path(exe).touch()
            with mock.patch.dict(os.environ, {"HOME": td}, clear=True), \
                 mock.patch.object(run_in_blender.shutil, "which", return_value=None), \
                 mock.patch.object(run_in_blender, "is_wsl", return_value=False):
                self.assertEqual(run_in_blender.find_blender(),
                                 os.path.join(td, "blender-5.3.1", "blender"))

    def test_ver_prefers_blender_anchored_version(self):
        self.assertEqual(run_in_blender._ver("/opt/2024.01/blender-5.3.1/blender"), (5, 3, 1))
        self.assertEqual(run_in_blender._ver("/srv/v3.11/blender-2.9/blender"), (2, 9, 0))
        self.assertEqual(run_in_blender._ver("/opt/blender/5.3.1/blender"), (5, 3, 1))
        self.assertEqual(run_in_blender._ver(r"C:\Steam\steamapps\common\Blender\blender.exe"), (0, 0, 0))

    @unittest.skipIf(os.name == "nt", "tilde expansion via HOME only applies on POSIX hosts")
    def test_blender_exe_tilde_expanded(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "myblender" / "blender"
            exe.parent.mkdir()
            exe.touch()
            with mock.patch.dict(os.environ, {"HOME": td, "BLENDER_EXE": "~/myblender/blender"}, clear=True):
                self.assertEqual(run_in_blender.find_blender(), str(exe))

    def test_unusable_blender_exe_never_falls_back_to_another_version(self):
        with mock.patch.dict(os.environ, {"BLENDER_EXE": "/nope/blender-5.2/blender"}), \
             mock.patch.object(run_in_blender.shutil, "which", return_value="/usr/bin/blender"):
            with self.assertRaisesRegex(FileNotFoundError, "BLENDER_EXE"):
                run_in_blender.find_blender()
            with mock.patch("sys.argv", ["runner", "--which"]), redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(run_in_blender.main(), 2)
        self.assertIn("/nope/blender-5.2/blender", json.loads(stdout.getvalue())["error"])

    def test_quoted_blender_exe_is_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "blender"
            exe.touch()
            with mock.patch.dict(os.environ, {"BLENDER_EXE": f'"{exe}"'}):
                self.assertEqual(run_in_blender.find_blender(), str(exe))

    def test_native_windows_patterns_cover_steam_and_x86_foundation(self):
        patterns = run_in_blender._native_windows_patterns()
        self.assertIn(r"C:\Program Files (x86)\Blender Foundation\Blender *\blender.exe", patterns)
        self.assertIn(r"C:\Program Files\Steam\steamapps\common\Blender\blender.exe", patterns)

    def test_blender_exe_override_accepts_windows_path_on_wsl(self):
        windows_exe = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
        wsl_exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        with mock.patch.dict(os.environ, {"BLENDER_EXE": windows_exe}, clear=True), \
             mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", return_value=wsl_exe), \
             mock.patch.object(os.path, "exists", return_value=True), \
             mock.patch.object(os.path, "isfile", side_effect=lambda p: p == wsl_exe):
            self.assertEqual(run_in_blender.find_blender(), wsl_exe)

    def test_blender_exe_override_still_accepts_wsl_path_on_wsl(self):
        wsl_exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        with mock.patch.dict(os.environ, {"BLENDER_EXE": wsl_exe}, clear=True), \
             mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(os.path, "isfile", side_effect=lambda p: p == wsl_exe):
            self.assertEqual(run_in_blender.find_blender(), wsl_exe)

    def test_convert_rest_paths_only_touches_known_path_flags(self):
        exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        rest = ["--save", "out.blend", "--objects", "Cube", "--output", "render.png"]
        with mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", side_effect=lambda style, value: f"WIN:{value}"):
            out = run_in_blender.convert_rest_paths(rest, exe)
        self.assertEqual(out[1], f"WIN:{os.path.abspath('out.blend')}")
        self.assertEqual(out[3], "Cube")
        self.assertEqual(out[5], f"WIN:{os.path.abspath('render.png')}")

    def test_to_windows_path_does_not_rewrite_blend_relative_or_windows_paths(self):
        exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        with mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", return_value="SHOULD_NOT_BE_USED"):
            self.assertEqual(run_in_blender.to_windows_path("//out.png", exe), "//out.png")
            self.assertEqual(run_in_blender.to_windows_path(r"C:\tmp\out.png", exe), r"C:\tmp\out.png")

    def test_convert_rest_paths_handles_lists_inline_values_and_missing_values(self):
        exe = "/mnt/c/Blender/blender.exe"
        rest = ["--save", "--spec=nodes.json", "--in", "assets/*.fbx", "more.glb",
                "--map=auto", "--map", "bones.json", "--hdri", "//sky.hdr", "--objects", "Cube",
                "--", "--image", "untouched.png"]
        with mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", side_effect=lambda style, value: f"WIN:{value}"):
            out = run_in_blender.convert_rest_paths(rest, exe)
        self.assertEqual(out, ["--save", f"--spec=WIN:{os.path.abspath('nodes.json')}", "--in",
                               f"WIN:{os.path.abspath('assets/*.fbx')}", f"WIN:{os.path.abspath('more.glb')}",
                               "--map=auto", "--map", f"WIN:{os.path.abspath('bones.json')}",
                               "--hdri", "//sky.hdr", "--objects", "Cube",
                               "--", "--image", "untouched.png"])


class RunnerCliTests(unittest.TestCase):
    def invoke(self, args, data=None, code=0):
        result = mock.MagicMock(stdout=io.StringIO((data or "") + ("\nerror detail" if code else "")))
        result.__enter__.return_value = result
        result.wait.return_value = code
        with mock.patch("sys.argv", ["runner", *args]), \
             mock.patch.object(run_in_blender, "find_blender", return_value="blender"), \
             mock.patch.object(run_in_blender.subprocess, "Popen", return_value=result) as run, \
             redirect_stdout(io.StringIO()) as stdout:
            status = run_in_blender.main()
        return status, [json.loads(s) for s in stdout.getvalue().splitlines()], run

    def test_git_bash_inline_paths_match_separate_arguments(self):
        with mock.patch.dict(os.environ, MSYSTEM="MINGW64"):
            _, _, run = self.invoke(["--tool", "qa_check", "--", "--save=/c/work/model.blend",
                                     "--output=//report.json", "--objects=/c/Cube"])
        self.assertEqual(run.call_args.args[0][-3:],
                         ["--save=C:/work/model.blend", "--output=//report.json", "--objects=/c/Cube"])

    def test_installed_tools_are_discoverable_without_blender(self):
        status, rows, run = self.invoke(["--list"])
        self.assertEqual(status, 0)
        tools = rows[0]["tools"]
        self.assertEqual(tools["qa_check"], "blender-asset-qa")
        self.assertNotIn("_bpyx", tools)
        self.assertNotIn("track_camera", tools)
        run.assert_not_called()
        status, rows, run = self.invoke(["--tool", "../unknown"])
        self.assertEqual(status, 2)
        self.assertFalse(rows[0]["ok"])
        run.assert_not_called()

    def test_partial_install_only_lists_tools_from_installed_siblings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("blender-core", "blender-framing", "blender-unfinished", "other-tools"):
                location = root / name
                (location / "scripts").mkdir(parents=True)
                if name != "blender-unfinished":
                    (location / "SKILL.md").touch()
                (location / "scripts" / (name.rpartition("-")[-1] + ".py")).touch()
            here = root / "blender-core" / "scripts" / "run_in_blender.py"
            for hidden in ("run_in_blender.py", "_bpyx.py", "track_camera.py"):
                (here.parent / hidden).touch()
            with mock.patch.object(run_in_blender, "__file__", str(here)):
                self.assertEqual(set(run_in_blender.catalog()), {"core", "framing"})
                (here.parent / "framing.py").touch()
                with self.assertRaisesRegex(ValueError, "ambiguous tool framing"):
                    run_in_blender.catalog()

    def test_legacy_and_combined_copies_can_coexist(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            here = root / "blender-core" / "scripts" / "run_in_blender.py"
            here.parent.mkdir(parents=True)
            here.with_name("skill_aliases.txt").write_text("blender-texturing blender-pbr-materials\n")
            old, new = (root / skill / "scripts" / "decal.py"
                        for skill in ("blender-texturing", "blender-pbr-materials"))
            with mock.patch.object(run_in_blender, "__file__", str(here)):
                for script in (old, new):
                    script.parent.mkdir(parents=True)
                    script.touch()
                    (script.parents[1] / "SKILL.md").touch()
                    self.assertEqual(run_in_blender.catalog(), {"decal": script})
                self.assertEqual(run_in_blender.migrated_script(str(old)), str(new))
                old.unlink()
                self.assertEqual(run_in_blender.migrated_script(str(old)), str(new))
                self.assertEqual(run_in_blender.migrated_script("custom.py"), "custom.py")

    def test_named_tool_resolves_to_the_installed_script(self):
        status, rows, run = self.invoke(["--tool", "qa_check", "--", "--help"], '@@JSON@@{"ok":true}\n')
        self.assertEqual(status, 0)
        cmd = run.call_args.args[0]
        self.assertTrue(cmd[cmd.index("-P") + 1].endswith(os.path.join("scripts", "qa_check.py")))
        self.assertEqual(cmd[-2:], ["--", "--help"])

    def test_empty_never_resets_a_supplied_file(self):
        for args in (["--empty", "--blend", "scene.blend"], ["--user-prefs", "--empty"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                self.invoke([*args, "tool.py"])
            self.assertEqual(exc.exception.code, 2)
        status, _, run = self.invoke(["--empty", "tool.py"], '@@JSON@@{"ok":true}')
        cmd = run.call_args.args[0]
        self.assertEqual(status, 0)
        self.assertLess(cmd.index("--python-expr"), cmd.index("-P"))

    def test_check_result_is_distinct_from_execution_status(self):
        data = 'Blender banner\n@@JSON@@{"ok":true,"pass":false}\n'
        self.assertEqual(self.invoke(["qa.py"], data)[0], 0)
        self.assertEqual(self.invoke(["--require-pass", "qa.py"], data)[0], 3)
        self.assertEqual(self.invoke(["--require-pass", "qa.py"], '@@JSON@@{"ok":true}')[0], 3)
        self.assertEqual(self.invoke(["--require-pass", "qa.py"], '@@JSON@@{"ok":true,"pass":true}')[0], 0)

    def test_failed_or_interrupted_stream_cannot_report_success(self):
        for data in ("Blender quit", "@@JSON@@bad", "@@JSON@@[]", '@@JSON@@{"ok":false}'):
            status, rows, _ = self.invoke(["tool.py"], data)
            self.assertEqual(status, 1)
            self.assertFalse(rows[-1]["ok"])
        status, rows, _ = self.invoke(["tool.py"], '@@JSON@@{"ok":true}\n', code=1)
        self.assertEqual(status, 1)
        self.assertEqual(rows[-1]["log_tail"], ["error detail"])
        self.assertTrue(rows[0]["ok"])

    def test_rejects_missing_option_value_before_running_blender(self):
        stderr = io.StringIO()
        with mock.patch("sys.argv", ["runner", "skill.py", "--blend"]), \
             mock.patch.object(run_in_blender, "find_blender") as find, redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as exc:
                run_in_blender.main()
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("--blend", stderr.getvalue())
        find.assert_not_called()

    def test_empty_blend_and_expr_rejected_before_blender(self):
        for argv in (["runner", "--blend=", "skill.py"], ["runner", "--expr=", "skill.py"]):
            with mock.patch("sys.argv", argv), \
                 mock.patch.object(run_in_blender, "find_blender") as find, \
                 redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    run_in_blender.main()
            self.assertEqual(exc.exception.code, 2)
            find.assert_not_called()

    def test_malformed_skill_aliases_report_json_not_traceback(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            here = root / "blender-core" / "scripts" / "run_in_blender.py"
            here.parent.mkdir(parents=True)
            here.with_name("skill_aliases.txt").write_text("onlyonetoken\n")
            with mock.patch.object(run_in_blender, "__file__", str(here)):
                status, rows, run = self.invoke(["--list"])
                run.assert_not_called()
                status2, rows2, run2 = self.invoke(["blender-texturing/scripts/x.py"])
                run2.assert_not_called()
            self.assertEqual((status, status2), (2, 2))
            self.assertIn("invalid skill alias", rows[0]["error"])
            self.assertIn("invalid skill alias", rows2[0]["error"])

    def test_factory_startup_precedes_opening_the_input_file(self):
        status, rows, run = self.invoke(["--blend", "scene.blend", "skill.py", "--", "--objects", "Cube"],
                                        '@@JSON@@{"ok":true}\n')
        self.assertEqual(status, 0)
        self.assertEqual(run.call_args.args[0], ["blender", "-b", "--factory-startup", "scene.blend",
                                                "--python-exit-code", "1", "-P", "skill.py", "--", "--objects", "Cube"])
        self.assertEqual(rows, [{"ok": True}])

    def test_batch_rows_are_visible_before_blender_exits(self):
        def lines():
            yield '@@JSON@@{"file":"first.blend","ok":true}\n'
            self.assertIn('first.blend', stdout.getvalue())
            yield '@@JSON@@{"file":"second.blend","ok":false}\n'
            yield '@@JSON@@{"ok":true,"pass":true}\n'

        with redirect_stdout(io.StringIO()) as stdout:
            process = mock.Mock(stdout=lines())
            process.wait.return_value = 0
            status = run_in_blender._forward(process, mock.Mock(expr=None, require_pass=True))
        self.assertEqual(status, 1)
        self.assertEqual(len(stdout.getvalue().splitlines()), 3)



if __name__ == "__main__":
    unittest.main()
