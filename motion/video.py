"""Perekaman video Motion Script memakai Chromium headless (tanpa ffmpeg).

Chromium bisa merekam halaman jadi WebM lewat MediaRecorder, sehingga pengguna
tanpa ffmpeg tetap bisa mengekspor video.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import tempfile

from .errors import RenderError
from .raster import find_python_with_playwright, frame_times
from .render import render_at
from .scene import Scene

_RECORD_SCRIPT = r'''
import sys, json, os
from playwright.sync_api import sync_playwright

def main():
    spec = json.load(open(sys.argv[1]))
    html = spec["html"]
    vdir = spec["vdir"]
    w, h = spec["width"], spec["height"]
    durasi = spec["durasi"]
    os.makedirs(vdir, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-color-profile=srgb",
                                          "--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": w, "height": h},
                                  record_video_dir=vdir,
                                  record_video_size={"width": w, "height": h})
        page = ctx.new_page()
        page.goto("file://" + html)
        page.wait_for_function("window.__motion_selesai === true", timeout=120000)
        page.wait_for_timeout(300)
        ctx.close()
        browser.close()
    files = [f for f in glob.glob(os.path.join(vdir, "*.webm"))]
    json.dump({"webm": files[0] if files else None}, open(spec["result"], "w"))

import glob
main()
'''


def export_webm(scene: Scene, path: str, fps: int = 25, scale: float = 1.0,
                workdir: str = "out/_work") -> str:
    py = find_python_with_playwright()
    if not py:
        raise RenderError(
            "butuh Chromium/Playwright untuk merekam video.\n"
            "Pasang: python3 -m venv .venv-browser && .venv-browser/bin/pip install playwright "
            "&& .venv-browser/bin/playwright install chromium")
    fps = max(5, min(30, int(fps)))
    times = frame_times(scene, fps)
    frames = [render_at(scene, t) for t in times]
    width = int(scene.width * scale)
    height = int(scene.height * scale)

    os.makedirs(workdir, exist_ok=True)
    html_path = os.path.abspath(os.path.join(workdir, "rekam.html"))
    payload = json.dumps(frames)
    dur = max(0.2, float(scene.duration))
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;background:#000;overflow:hidden}}
#panggung{{width:{width}px;height:{height}px}}
#panggung svg{{width:100%;height:100%;display:block}}
</style></head><body><div id="panggung"></div>
<script>
const FRAMES = {payload};
const TOTAL = {dur:.4f};
const FPS = {fps};
const el = document.getElementById('panggung');
let i = 0;
window.__motion_selesai = false;
function gambar(idx) {{
  el.innerHTML = FRAMES[Math.min(idx, FRAMES.length - 1)];
}}
gambar(0);
const mulai = performance.now();
function loop(now) {{
  const t = (now - mulai) / 1000;
  const idx = Math.min(FRAMES.length - 1, Math.floor(t * FPS));
  if (idx !== i) {{ i = idx; gambar(i); }}
  if (t < TOTAL) {{
    requestAnimationFrame(loop);
  }} else {{
    gambar(FRAMES.length - 1);
    window.__motion_selesai = true;
  }}
}}
requestAnimationFrame(loop);
</script></body></html>"""
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(html)

    vdir = os.path.join(workdir, "video_raw")
    shutil.rmtree(vdir, ignore_errors=True)
    result = os.path.join(workdir, "video_result.json")
    spec_path = os.path.join(workdir, "video_spec.json")
    script_path = os.path.join(workdir, "rekam.py")
    with open(script_path, "w", encoding="utf-8") as fh:
        fh.write(_RECORD_SCRIPT)
    with open(spec_path, "w", encoding="utf-8") as fh:
        json.dump({"html": html_path, "vdir": vdir, "width": width, "height": height,
                   "durasi": dur, "result": result}, fh)
    proc = subprocess.run([py, script_path, spec_path], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RenderError("perekaman video gagal:\n" +
                          (proc.stderr or proc.stdout or "")[-1500:])
    with open(result, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    webm = data.get("webm")
    if not webm or not os.path.exists(webm):
        raise RenderError("Chromium tidak menghasilkan berkas video")
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    target = os.path.splitext(path)[0] + ".webm"
    shutil.copyfile(webm, target)
    return target
