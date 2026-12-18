"""Rasterisasi SVG Motion Script menjadi PNG / GIF / video.

Strategi:
1. Render SVG per frame (murni Python, cepat).
2. Rasterkan dengan Chromium/Playwright headless bila tersedia.
3. Rangkai jadi GIF (encoder murni Python) atau MP4 (ffmpeg bila ada).
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess

from .errors import RenderError
from .gif import save_gif as _save_gif
from .pngread import PNGError, read_png
from .render import render_at
from .scene import Scene


# ---------------------------------------------------------------------------
# cari browser
# ---------------------------------------------------------------------------
def find_python_with_playwright() -> str | None:
    cands = []
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cands.append(os.path.join(here, ".venv-browser", "bin", "python"))
    cands.append(os.path.join(os.path.expanduser("~"), "Myosa-Agent", ".venv-browser", "bin", "python"))
    for c in cands:
        if os.path.exists(c):
            return c
    return None


def find_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    pattern = os.path.join(os.path.expanduser("~"), ".cache", "ms-playwright",
                           "ffmpeg-*", "ffmpeg*")
    for path in glob.glob(pattern):
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


_RASTER_SCRIPT = r'''
import sys, json, os
from playwright.sync_api import sync_playwright

def main():
    spec = json.load(open(sys.argv[1]))
    frames = spec["frames"]          # daftar path SVG
    w, h = spec["width"], spec["height"]
    outdir = spec["outdir"]
    scale = spec.get("scale", 1)
    os.makedirs(outdir, exist_ok=True) if False else None
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-color-profile=srgb"])
        page = browser.new_page(viewport={"width": w, "height": h},
                                device_scale_factor=scale)
        paths = []
        for i, path in enumerate(frames):
            svg = open(path, "r", encoding="utf-8").read()
            page.set_content(
                "<html><body style='margin:0;padding:0;background:transparent'>"
                + svg + "</body></html>")
            page.wait_for_timeout(10)
            png = os.path.join(outdir, f"f{i:05d}.png")
            page.screenshot(path=png, clip={"x": 0, "y": 0, "width": w, "height": h},
                            omit_background=False)
            paths.append(png)
        browser.close()
    json.dump({"png": paths}, open(spec["result"], "w"))

main()
'''

import json


class Rasterizer:
    def __init__(self, scale: float = 1.0):
        self.py = find_python_with_playwright()
        self.scale = scale
        if not self.py:
            raise RenderError(
                "Playwright tidak ditemukan. Pasang dengan:\n"
                "  python3 -m venv .venv-browser && .venv-browser/bin/pip install playwright\n"
                "  .venv-browser/bin/playwright install chromium")

    def render_frames(self, scene: Scene, times: list[float], workdir: str,
                      verbose: bool = False) -> list[str]:
        os.makedirs(workdir, exist_ok=True)
        svg_dir = os.path.join(workdir, "svg")
        png_dir = os.path.join(workdir, "png")
        os.makedirs(svg_dir, exist_ok=True)
        os.makedirs(png_dir, exist_ok=True)
        svg_paths = []
        for i, t in enumerate(times):
            p = os.path.join(svg_dir, f"f{i:05d}.svg")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(render_at(scene, t))
            svg_paths.append(p)
        script = os.path.join(workdir, "raster.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(_RASTER_SCRIPT)
        spec_path = os.path.join(workdir, "spec.json")
        result_path = os.path.join(workdir, "result.json")
        spec = {
            "frames": svg_paths,
            "width": int(scene.width),
            "height": int(scene.height),
            "outdir": png_dir,
            "result": result_path,
            "scale": self.scale,
        }
        with open(spec_path, "w", encoding="utf-8") as fh:
            json.dump(spec, fh)
        proc = subprocess.run([self.py, script, spec_path], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RenderError(
                "rasterisasi gagal:\n" + (proc.stderr or proc.stdout or "")[-2000:])
        with open(result_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data["png"]

    def render_one(self, scene: Scene, t: float, workdir: str) -> str:
        paths = self.render_frames(scene, [t], workdir)
        return paths[0]


# ---------------------------------------------------------------------------
# ekspor
# ---------------------------------------------------------------------------
def frame_times(scene: Scene, fps: int | None = None, start: float = 0.0,
                end: float | None = None) -> list[float]:
    fps = int(fps or scene.fps or 30)
    fps = max(1, min(60, fps))
    end = scene.duration if end is None else float(end)
    count = max(1, int(round((end - start) * fps)) + 1)
    return [start + i / fps for i in range(count)]


def export_png(scene: Scene, path: str, t: float | None = None, workdir: str = "out/_work",
               scale: float = 1.0) -> str:
    r = Rasterizer(scale)
    png = r.render_one(scene, scene.duration if t is None else float(t), workdir)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    shutil.copyfile(png, path)
    return path


def export_frames(scene: Scene, pattern: str, fps: int = 30, scale: float = 1.0,
                  workdir: str = "out/_work") -> list[str]:
    times = frame_times(scene, fps)
    r = Rasterizer(scale)
    pngs = r.render_frames(scene, times, workdir)
    out = []
    os.makedirs(os.path.dirname(os.path.abspath(pattern)) or ".", exist_ok=True)
    for i, png in enumerate(pngs):
        target = pattern.replace("%04d", f"{i:04d}").replace("%d", str(i))
        shutil.copyfile(png, target)
        out.append(target)
    return out


def export_gif(scene: Scene, path: str, fps: int = 15, scale: float = 1.0,
               colors: int = 128, loop: int = 0, workdir: str = "out/_work") -> str:
    times = frame_times(scene, fps)
    r = Rasterizer(scale)
    pngs = r.render_frames(scene, times, workdir)
    w = int(scene.width * scale)
    h = int(scene.height * scale)
    frames: list[bytes] = []
    for png in pngs:
        pw, ph, rgb = read_png(open(png, "rb").read())
        if (pw, ph) != (w, h):
            w, h = pw, ph
        frames.append(rgb)
    delay = int(round(1000 / max(1, fps)))
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    return _save_gif(path, frames, w, h, palette_size=colors, delay_ms=delay, loop=loop)


def ffmpeg_codecs(ffmpeg: str) -> str:
    try:
        proc = subprocess.run([ffmpeg, "-hide_banner", "-encoders"],
                              capture_output=True, text=True)
        return proc.stdout
    except OSError:
        return ""


def export_video(scene: Scene, path: str, fps: int = 30, scale: float = 1.0,
                 workdir: str = "out/_work") -> str:
    """Ekspor video: MP4 (libx264) bila tersedia, kalau tidak WebM/VP8/VP9."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RenderError(
            "ffmpeg tidak ditemukan. Pasang ffmpeg (punya libx264/vp9) untuk ekspor video, "
            "atau pakai --gif.")
    encoders = ffmpeg_codecs(ffmpeg)
    times = frame_times(scene, fps)
    r = Rasterizer(scale)
    r.render_frames(scene, times, workdir)
    src = os.path.join(workdir, "png", "f%05d.png")

    pilihan = []
    if "libx264" in encoders:
        pilihan.append(("mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium"]))
    if "libvpx-vp9" in encoders:
        pilihan.append(("webm", ["-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-b:v", "2M"]))
    if "libvpx" in encoders:
        pilihan.append(("webm", ["-c:v", "libvpx", "-pix_fmt", "yuv420p", "-b:v", "2M"]))
    pilihan.append(("webm", ["-c:v", "vp8", "-b:v", "2M"]))

    ext_wanted = os.path.splitext(path)[1].lower().lstrip(".")
    pilihan.sort(key=lambda p: 0 if p[0] == ext_wanted else 1)

    last_err = ""
    for ext, args in pilihan:
        target = path if ext == ext_wanted else os.path.splitext(path)[0] + "." + ext
        extra = ["-movflags", "+faststart"] if ext == "mp4" else []
        cmd = [
            ffmpeg, "-y", "-loglevel", "error",
            "-framerate", str(fps), "-i", src,
            *args, *extra, target,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0 and os.path.exists(target) and os.path.getsize(target) > 0:
            return target
        last_err = (proc.stderr or "")[-1200:]
    raise RenderError("ffmpeg gagal membuat video:\n" + last_err)


def export_mp4(scene: Scene, path: str, fps: int = 30, scale: float = 1.0,
               workdir: str = "out/_work") -> str:
    """Alias lama; kini otomatis memilih MP4 atau WebM."""
    return export_video(scene, path, fps=fps, scale=scale, workdir=workdir)
