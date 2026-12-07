import base64
import importlib.util
import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

MODULE_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "skills",
    "blender-ai-generation",
    "scripts",
    "meshy_api.py",
)
spec = importlib.util.spec_from_file_location("meshy_api", MODULE_PATH)
meshy_api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(meshy_api)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_urlopen(responses, calls):
    def urlopen(req, timeout=None):
        calls.append(req)
        body = responses.pop(0)
        if isinstance(body, Exception):
            raise body
        return FakeResponse(body if isinstance(body, bytes) else json.dumps(body).encode())
    return urlopen


class PayloadTests(unittest.TestCase):
    def test_text_defaults_to_latest_textured_glb(self):
        endpoint, body = meshy_api.payload(prompt="a chest")
        self.assertEqual(endpoint, "/text-to-3d")
        self.assertEqual(body, {"ai_model": "latest", "should_texture": True, "target_formats": ["glb"],
                                "prompt": "a chest", "texture_model": "meshy-7"})

    def test_mesh_only_omits_texture_options(self):
        _, body = meshy_api.payload(prompt="a chest", texture=False, texture_prompt="gold", pbr=True)
        self.assertFalse(body["should_texture"])
        self.assertNotIn("texture_model", body)
        self.assertNotIn("texture_prompt", body)
        self.assertNotIn("enable_pbr", body)

    def test_local_image_becomes_data_uri(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ref.png")
            with open(path, "wb") as f:
                f.write(b"\x89PNG")
            endpoint, body = meshy_api.payload(image=path, polycount=3000, topology="quad", pose="a-pose")
        self.assertEqual(endpoint, "/image-to-3d")
        self.assertEqual(body["image_url"], "data:image/png;base64," + base64.b64encode(b"\x89PNG").decode())
        self.assertEqual((body["target_polycount"], body["topology"], body["pose_mode"]), (3000, "quad", "a-pose"))
        self.assertTrue(body["should_remesh"])

    def test_smart_topology_is_not_remeshed(self):
        _, body = meshy_api.payload(prompt="a tree", ai_model="meshy-t2.5", polycount=3000)
        self.assertEqual(body["target_polycount"], 3000)
        self.assertNotIn("should_remesh", body)

    def test_url_image_passes_through(self):
        _, body = meshy_api.payload(image="https://example.com/a.jpg")
        self.assertEqual(body["image_url"], "https://example.com/a.jpg")

    def test_needs_exactly_one_source(self):
        with self.assertRaises(meshy_api.MeshyError):
            meshy_api.payload()
        with self.assertRaises(meshy_api.MeshyError):
            meshy_api.payload(prompt="a", image="https://example.com/a.jpg")


class GenerateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = os.path.join(self.tmp.name, "sub", "chest.glb")

    def run_generate(self, responses, **kw):
        calls = []
        with mock.patch.dict(os.environ, {"MESHY_API_KEY": "test-key"}), \
                mock.patch.object(meshy_api.urllib.request, "urlopen", fake_urlopen(responses, calls)):
            res = meshy_api.generate(out=self.out, sleep=lambda s: None, **kw)
        return res, calls

    def test_creates_polls_and_downloads(self):
        done = {"id": "t1", "status": "SUCCEEDED", "consumed_credits": 30,
                "output": {"model_urls": {"glb": "https://assets.meshy.ai/t1.glb"}}}
        res, calls = self.run_generate([{"id": "t1"}, {"id": "t1", "status": "IN_PROGRESS"}, done, b"glTF"],
                                       prompt="a chest")
        self.assertEqual(res, {"task_id": "t1", "status": "SUCCEEDED", "credits": 30, "ai_model": "latest",
                               "file": self.out})
        with open(self.out, "rb") as f:
            self.assertEqual(f.read(), b"glTF")
        create, poll = calls[0], calls[1]
        self.assertEqual((create.get_method(), create.full_url),
                         ("POST", "https://api.meshy.ai/openapi/v2/text-to-3d"))
        self.assertEqual(json.loads(create.data)["prompt"], "a chest")
        self.assertEqual(create.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(poll.full_url, "https://api.meshy.ai/openapi/v2/tasks/t1")
        for req in calls:
            self.assertTrue(req.get_header("User-agent").startswith("blender-skills/"))
        self.assertIsNone(calls[3].get_header("Authorization"))

    def test_failed_task_reports_task_error(self):
        failed = {"id": "t2", "status": "FAILED", "task_error": {"type": "invalid_input", "message": "bad prompt"}}
        with self.assertRaisesRegex(meshy_api.MeshyError, "t2 FAILED: bad prompt"):
            self.run_generate([{"id": "t2"}, failed], prompt="x")

    def test_http_error_message(self):
        err = urllib.error.HTTPError("u", 402, "Payment Required", {},
                                     io.BytesIO(b'{"type":"payment_required","message":"Not enough credits"}'))
        with self.assertRaisesRegex(meshy_api.MeshyError, "HTTP 402 POST /text-to-3d: Not enough credits"):
            self.run_generate([err], prompt="x")

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(meshy_api.MeshyError, "MESHY_API_KEY"):
                meshy_api.generate(out=self.out, prompt="x")

    def test_cli_prints_json(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = meshy_api.main(["--prompt", "x", "--out", self.out])
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
