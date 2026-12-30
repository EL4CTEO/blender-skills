"""Meshy API client (stdlib only, no Blender): text or image to a 3D model file.

Needs MESHY_API_KEY (https://www.meshy.ai/settings/api). One task per call, polled until done.
Usage:
  python meshy_api.py --prompt "a wooden treasure chest" --out chest.glb
  python meshy_api.py --image ref.png --out ref.glb --no-texture      # mesh only, cheaper
  python meshy_api.py --prompt "a lamp" --ai-model meshy-6-lite --texture-model meshy-6-lite --out lamp.glb
Prints one JSON line: task id, status, credits, saved file.
"""
import argparse
import base64
import json
import mimetypes
import os
import time
import urllib.error
import urllib.request

API = "https://api.meshy.ai/openapi/v2"
USER_AGENT = "blender-skills/1.4.2"
DONE = ("SUCCEEDED", "FAILED", "CANCELED")
SMART_TOPOLOGY = ("meshy-t", "meshy-smart-topology")


class MeshyError(RuntimeError):
    pass


def _key(key=None):
    key = key or os.environ.get("MESHY_API_KEY")
    if not key:
        raise MeshyError("set MESHY_API_KEY (https://www.meshy.ai/settings/api)")
    return key


def request(method, path, key=None, body=None, timeout=60):
    """JSON request to the Meshy v2 API; raises MeshyError with the API message on HTTP errors."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {_key(key)}", "Content-Type": "application/json",
        "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("message", "")
        except Exception:
            msg = ""
        raise MeshyError(f"HTTP {e.code} {method} {path}: {msg or e.reason}") from None


def image_ref(image):
    """Public URL or data URI as-is; a local file becomes a data URI."""
    if image.startswith(("http://", "https://", "data:")):
        return image
    mime = mimetypes.guess_type(image)[0] or "image/png"
    with open(image, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def payload(prompt=None, image=None, ai_model="latest", texture=True, texture_model="meshy-7",
            texture_prompt=None, pbr=False, polycount=None, topology=None, pose=None, fmt="glb"):
    """(endpoint, body) for a one-call text-to-3d or image-to-3d task."""
    if bool(prompt) == bool(image):
        raise MeshyError("give exactly one of prompt or image")
    body = {"ai_model": ai_model, "should_texture": bool(texture), "target_formats": [fmt]}
    if prompt:
        endpoint, body["prompt"] = "/text-to-3d", prompt
    else:
        endpoint, body["image_url"] = "/image-to-3d", image_ref(image)
    if texture:
        body["texture_model"] = texture_model
        if texture_prompt:
            body["texture_prompt"] = texture_prompt
        if pbr:
            body["enable_pbr"] = True
    if polycount:
        body["target_polycount"] = int(polycount)
    if topology:
        body["topology"] = topology
    if (polycount or topology) and not ai_model.startswith(SMART_TOPOLOGY):
        body["should_remesh"] = True  # standard models keep the raw mesh unless remeshed
    if pose:
        body["pose_mode"] = pose
    return endpoint, body


def wait(task_id, key=None, timeout=900, interval=5, sleep=time.sleep):
    """Poll GET /tasks/{id} until SUCCEEDED/FAILED/CANCELED or timeout."""
    end = time.monotonic() + timeout
    while True:
        task = request("GET", f"/tasks/{task_id}", key)
        if task.get("status") in DONE:
            return task
        if time.monotonic() > end:
            raise MeshyError(f"task {task_id} still {task.get('status')} after {timeout}s")
        sleep(interval)


def download(url, out, timeout=300):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(out, "wb") as f:
        f.write(r.read())
    return out


def generate(out, key=None, timeout=900, sleep=time.sleep, **kw):
    """Create the task, wait, save the model file to out. Returns a summary dict."""
    fmt = os.path.splitext(out)[1].lstrip(".").lower() or "glb"
    endpoint, body = payload(fmt=fmt, **kw)
    task_id = request("POST", endpoint, key, body)["id"]
    task = wait(task_id, key, timeout, sleep=sleep)
    res = {"task_id": task_id, "status": task["status"], "credits": task.get("consumed_credits"),
           "ai_model": body["ai_model"]}
    if task["status"] != "SUCCEEDED":
        err = (task.get("task_error") or {}).get("message") or task["status"]
        raise MeshyError(f"task {task_id} {task['status']}: {err}")
    url = ((task.get("output") or {}).get("model_urls") or {}).get(fmt)
    if not url:
        raise MeshyError(f"task {task_id} has no {fmt} file")
    res["file"] = download(url, out)
    return res


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--prompt")
    src.add_argument("--image", help="local image, URL or data URI")
    p.add_argument("--out", required=True, help="model file (.glb .fbx .obj .stl .usdz)")
    p.add_argument("--ai-model", default="latest")
    p.add_argument("--no-texture", dest="texture", action="store_false")
    p.add_argument("--texture-model", default="meshy-7")
    p.add_argument("--texture-prompt")
    p.add_argument("--pbr", action="store_true")
    p.add_argument("--polycount", type=int)
    p.add_argument("--topology", choices=("triangle", "quad"))
    p.add_argument("--pose", choices=("a-pose", "t-pose"))
    p.add_argument("--timeout", type=int, default=900)
    a = vars(p.parse_args(argv))
    try:
        res = {"ok": True, **generate(**a)}
    except MeshyError as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
