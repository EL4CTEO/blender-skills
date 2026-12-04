import importlib.util
import io
import os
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
    def test_rejects_missing_option_value_before_running_blender(self):
        stderr = io.StringIO()
        with mock.patch("sys.argv", ["runner", "skill.py", "--blend"]), \
             mock.patch.object(run_in_blender, "find_blender") as find, redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as exc:
                run_in_blender.main()
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("--blend", stderr.getvalue())
        find.assert_not_called()

    def test_factory_startup_precedes_opening_the_input_file(self):
        result = mock.Mock(returncode=0, stdout='@@JSON@@{"ok":true}\n')
        with mock.patch("sys.argv", ["runner", "--blend", "scene.blend", "skill.py", "--", "--objects", "Cube"]), \
             mock.patch.object(run_in_blender, "find_blender", return_value="blender"), \
             mock.patch.object(run_in_blender.subprocess, "run", return_value=result) as run, \
             redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(run_in_blender.main(), 0)
        self.assertEqual(run.call_args.args[0], ["blender", "-b", "--factory-startup", "scene.blend",
                                                "--python-exit-code", "1", "-P", "skill.py", "--", "--objects", "Cube"])
        self.assertEqual(stdout.getvalue(), '{"ok":true}\n')


if __name__ == "__main__":
    unittest.main()
