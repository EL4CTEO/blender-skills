import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

MODULE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "skills", "blender-core", "scripts")
)
sys.path.insert(0, MODULE_DIR)
MODULE_PATH = os.path.join(MODULE_DIR, "run_in_blender.py")
spec = importlib.util.spec_from_file_location("run_in_blender", MODULE_PATH)
run_in_blender = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_in_blender)


class WslBlenderDetectionTests(unittest.TestCase):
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

    def test_convert_rest_paths_handles_lists_and_keywords(self):
        exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        rest = ["--in", "assets", "more.fbx", "--clips", "a.mp4", "b.mp4",
                "--map", "auto", "--map", "rig.json", "--cage", "Crate"]
        with mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", side_effect=lambda style, value: f"WIN:{value}"):
            out = run_in_blender.convert_rest_paths(rest, exe)
        win = lambda value: f"WIN:{os.path.abspath(value)}"
        self.assertEqual(out, ["--in", win("assets"), win("more.fbx"),
                               "--clips", win("a.mp4"), win("b.mp4"),
                               "--map", "auto", "--map", win("rig.json"),
                               "--cage", "Crate"])

    def test_convert_rest_paths_handles_scalar_paths(self):
        exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        rest = ["--hdri", "sky.hdr", "--image", "decal.png", "--spec", "nodes.json",
                "--curvature-map", "curv.png", "--export-splat", "splat.png",
                "--texture", "2048", "--cage", "Crate"]
        with mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", side_effect=lambda style, value: f"WIN:{value}"):
            out = run_in_blender.convert_rest_paths(rest, exe)
        win = lambda value: f"WIN:{os.path.abspath(value)}"
        self.assertEqual(out, ["--hdri", win("sky.hdr"), "--image", win("decal.png"),
                               "--spec", win("nodes.json"), "--curvature-map", win("curv.png"),
                               "--export-splat", win("splat.png"),
                               "--texture", "2048", "--cage", "Crate"])

    def test_to_windows_path_does_not_rewrite_blend_relative_or_windows_paths(self):
        exe = "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
        with mock.patch.object(run_in_blender, "is_wsl", return_value=True), \
             mock.patch.object(run_in_blender, "_wslpath", return_value="SHOULD_NOT_BE_USED"):
            self.assertEqual(run_in_blender.to_windows_path("//out.png", exe), "//out.png")
            self.assertEqual(run_in_blender.to_windows_path(r"C:\tmp\out.png", exe), r"C:\tmp\out.png")


if __name__ == "__main__":
    unittest.main()
