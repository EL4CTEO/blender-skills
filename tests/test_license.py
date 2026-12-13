"""license_audit tests: sidecar detection, strict mode, copyleft, permissive OR, LGPL."""
import os
import tempfile

from run_all import skill_module


def _write(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def _fake_assets(folder, names=("mesh.fbx",)):
    """Empty placeholder binaries: the audit lists assets, never reads their bytes."""
    for name in names:
        with open(os.path.join(folder, name), "wb") as handle:
            handle.write(b"")


def test_license_mit_sidecar_passes():
    with tempfile.TemporaryDirectory() as tmp:
        _fake_assets(tmp)
        _write(tmp, "LICENSE.txt", "MIT License\n\nPermission is hereby granted, free of charge.\n")
        audit = skill_module("blender-pipeline-automation", "license_audit")
        result = audit.run(root=tmp)
        assert result["pass"], result
        assert len(result["assets"]) == 1, result["assets"]
        assert result["assets"][0]["license_file"] == "LICENSE.txt", result["assets"][0]
        assert result["assets"][0]["verdict"] == "ok", result["assets"][0]


def test_missing_license_warns_and_strict_fails():
    with tempfile.TemporaryDirectory() as tmp:
        _fake_assets(tmp, ("mesh.fbx", "tex.png"))
        audit = skill_module("blender-pipeline-automation", "license_audit")
        relaxed = audit.run(root=tmp, strict=False)
        assert relaxed["pass"], relaxed
        assert relaxed["missing"], relaxed
        assert relaxed["assets"][0]["verdict"] == "warn", relaxed["assets"][0]
        strict = audit.run(root=tmp, strict=True)
        assert not strict["pass"], strict
        assert strict["missing"], strict


def test_gnu_gpl_license_is_forbidden():
    with tempfile.TemporaryDirectory() as tmp:
        _fake_assets(tmp)
        _write(tmp, "LICENSE", "GNU General Public License\nVersion 3, 29 June 2007\n")
        audit = skill_module("blender-pipeline-automation", "license_audit")
        result = audit.run(root=tmp)
        assert not result["pass"], result
        assert result["forbidden"], result


def test_gpl_or_mit_is_warning_not_forbidden():
    with tempfile.TemporaryDirectory() as tmp:
        _fake_assets(tmp)
        _write(tmp, "LICENSE", "GPL-3.0 OR MIT\n")
        audit = skill_module("blender-pipeline-automation", "license_audit")
        result = audit.run(root=tmp)
        assert result["pass"], result
        assert result["assets"][0]["verdict"] == "warn", result["assets"][0]
        assert result["forbidden"] == [], result


def test_lgpl_license_is_not_forbidden():
    with tempfile.TemporaryDirectory() as tmp:
        _fake_assets(tmp)
        _write(tmp, "LICENSE", "LGPL-3.0\n")
        audit = skill_module("blender-pipeline-automation", "license_audit")
        result = audit.run(root=tmp)
        assert result["pass"], result
        assert result["forbidden"] == [], result
