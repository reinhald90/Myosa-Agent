"""CLI Motion Script: `motion run|svg|png|gif|mp4|live|check|fmt`."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .errors import MotionError
from .interpreter import Interpreter, run_file
from .render import render_animated, render_at

BANNER = r"""
  __  __       _   _            ____            _       _   
 |  \/  | ___ | |_(_) ___  _ __/ ___|  ___ _ __(_)_ __ | |_ 
 | |\/| |/ _ \| __| |/ _ \| '_ \___ \ / __| '__| | '_ \| __|
 | |  | | (_) | |_| | (_) | | | |___) | (__| |  | | |_) | |_ 
 |_|  |_|\___/ \__|_|\___/|_| |_|____/ \___|_|  |_| .__/ \__|
                                                  |_|   v{version}
"""


def _load(path: str):
    env = run_file(path)
    return env


def _scene_of(env):
    if not env.scenes:
        raise MotionError("skrip tidak membuat adegan. Panggil adegan(lebar, tinggi) lebih dulu.")
    return env.scenes[-1]


def cmd_run(args) -> int:
    env = _load(args.file)
    for line in env.output:
        pass  # sudah dicetak saat eksekusi
    for i, sc in enumerate(env.scenes):
        print(f"[adegan {i + 1}] {int(sc.width)}x{int(sc.height)}  "
              f"{len(sc.elements)} elemen  durasi {sc.duration:.2f}s")
    return 0


def cmd_svg(args) -> int:
    env = _load(args.file)
    sc = _scene_of(env)
    t = sc.duration if args.time is None else float(args.time)
    out = args.out or os.path.splitext(args.file)[0] + ".svg"
    svg = render_at(sc, t)
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"SVG disimpan: {out}  ({len(svg)} byte, t={t:.2f}s)")
    return 0


def cmd_anim(args) -> int:
    env = _load(args.file)
    sc = _scene_of(env)
    out = args.out or os.path.splitext(args.file)[0] + ".anim.svg"
    svg = render_animated(sc, loop=not args.once)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"SVG beranimasi disimpan: {out} ({len(svg)} byte) — buka di browser")
    return 0


def cmd_png(args) -> int:
    from .raster import export_png
    env = _load(args.file)
    sc = _scene_of(env)
    out = args.out or os.path.splitext(args.file)[0] + ".png"
    export_png(sc, out, args.time, workdir=args.workdir, scale=args.scale)
    print(f"PNG disimpan: {out}")
    return 0


def cmd_gif(args) -> int:
    from .raster import export_gif
    env = _load(args.file)
    sc = _scene_of(env)
    out = args.out or os.path.splitext(args.file)[0] + ".gif"
    export_gif(sc, out, fps=args.fps, scale=args.scale, colors=args.colors,
               workdir=args.workdir)
    size = os.path.getsize(out)
    print(f"GIF disimpan: {out} ({size / 1024:.0f} KB, {args.fps} fps)")
    return 0


def cmd_mp4(args) -> int:
    from .raster import export_video
    from .video import export_webm
    env = _load(args.file)
    sc = _scene_of(env)
    out = args.out or os.path.splitext(args.file)[0] + ".mp4"
    try:
        hasil = export_video(sc, out, fps=args.fps, scale=args.scale, workdir=args.workdir)
    except Exception:
        # ffmpeg tidak memadai -> rekam lewat Chromium
        hasil = export_webm(sc, out, fps=min(args.fps, 25), scale=args.scale,
                            workdir=args.workdir)
    ext = os.path.splitext(hasil)[1].lstrip(".").upper()
    print(f"{ext} disimpan: {hasil} ({os.path.getsize(hasil) / 1024:.0f} KB)")
    return 0


def cmd_frames(args) -> int:
    from .raster import export_frames
    env = _load(args.file)
    sc = _scene_of(env)
    pattern = args.out or "out/frame_%04d.png"
    paths = export_frames(sc, pattern, fps=args.fps, scale=args.scale, workdir=args.workdir)
    print(f"{len(paths)} frame disimpan mengikuti pola {pattern}")
    return 0


def cmd_check(args) -> int:
    try:
        env = _load(args.file)
    except MotionError as exc:
        print(exc.pretty(), file=sys.stderr)
        return 1
    sc = _scene_of(env)
    print(f"OK — {args.file}")
    print(f"  adegan   : {int(sc.width)}x{int(sc.height)}, latar {sc.bg}")
    print(f"  elemen   : {len(sc.elements)}")
    print(f"  durasi   : {sc.duration:.2f}s @ {sc.fps} fps")
    names = {}
    for el in sc.elements:
        names[el.kind] = names.get(el.kind, 0) + 1
    if names:
        print("  bentuk   : " + ", ".join(f"{k}={v}" for k, v in sorted(names.items())))
    return 0


def cmd_live(args) -> int:
    """Sajikan pratinjau animasi di browser lokal."""
    import http.server
    import socketserver
    import tempfile
    import webbrowser

    env = _load(args.file)
    sc = _scene_of(env)
    anim = render_animated(sc, loop=True)
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>Motion Script — {os.path.basename(args.file)}</title>
<style>
body{{margin:0;background:#05070f;display:flex;align-items:center;justify-content:center;
min-height:100vh;font-family:system-ui,sans-serif;color:#94a3b8;flex-direction:column;gap:14px}}
.wrap{{box-shadow:0 20px 60px rgba(56,189,248,.25);border-radius:18px;overflow:hidden;line-height:0}}
small{{opacity:.7}}
</style></head><body>
<div class="wrap">{anim}</div>
<small>{os.path.basename(args.file)} · {int(sc.width)}×{int(sc.height)} · {sc.duration:.2f}s ·
{len(sc.elements)} elemen · refresh halaman untuk mengulang</small>
</body></html>"""
    tmp = os.path.join(tempfile.gettempdir(), "motion_live.html")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(html)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())

        def log_message(self, *a):
            pass

    port = args.port
    with socketserver.TCPServer(("127.0.0.1", port), Handler) as httpd:
        url = f"http://127.0.0.1:{port}/"
        print(f"Pratinjau: {url}  (Ctrl+C untuk berhenti)")
        try:
            webbrowser.open(url)
        except Exception:
            pass
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nberhenti.")
    return 0


def cmd_info(args) -> int:
    print(BANNER.format(version=__version__))
    print("Bahasa animasi dengan sintaks gabungan Python/Rust/TS/C++.")
    print("\nPerintah:")
    print("  motion run   file.motion           jalankan skrip, tampilkan ringkasan")
    print("  motion check file.motion           periksa sintaks & tipe dasar")
    print("  motion svg   file.motion -o a.svg  SVG diam pada detik terakhir")
    print("  motion anim  file.motion -o a.svg  SVG beranimasi (buka di browser)")
    print("  motion png   file.motion -o a.png  render satu frame")
    print("  motion gif   file.motion -o a.gif  ekspor GIF")
    print("  motion mp4   file.motion -o a.mp4  ekspor video (butuh ffmpeg penuh)")
    print("  motion frames file.motion          ekspor deretan PNG")
    print("  motion live  file.motion           pratinjau di browser lokal")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="motion", description="Motion Script — bahasa animasi")
    p.add_argument("-v", "--version", action="version", version=f"Motion Script {__version__}")
    sub = p.add_subparsers(dest="cmd")

    def common(sp):
        sp.add_argument("file")
        sp.add_argument("-o", "--out", default=None)
        sp.add_argument("--workdir", default="out/_work")
        sp.add_argument("--scale", type=float, default=1.0)

    sp = sub.add_parser("run", help="jalankan skrip")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("check", help="periksa skrip")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("svg", help="ekspor SVG diam")
    common(sp)
    sp.add_argument("-t", "--time", type=float, default=None)
    sp.set_defaults(func=cmd_svg)

    sp = sub.add_parser("anim", help="ekspor SVG beranimasi")
    common(sp)
    sp.add_argument("--once", action="store_true", help="putar sekali saja")
    sp.set_defaults(func=cmd_anim)

    sp = sub.add_parser("png", help="ekspor PNG satu frame")
    common(sp)
    sp.add_argument("-t", "--time", type=float, default=None)
    sp.set_defaults(func=cmd_png)

    sp = sub.add_parser("gif", help="ekspor GIF")
    common(sp)
    sp.add_argument("--fps", type=int, default=15)
    sp.add_argument("--colors", type=int, default=128)
    sp.set_defaults(func=cmd_gif)

    sp = sub.add_parser("mp4", help="ekspor MP4")
    common(sp)
    sp.add_argument("--fps", type=int, default=30)
    sp.set_defaults(func=cmd_mp4)

    sp = sub.add_parser("frames", help="ekspor deretan PNG")
    common(sp)
    sp.add_argument("--fps", type=int, default=30)
    sp.set_defaults(func=cmd_frames)

    sp = sub.add_parser("live", help="pratinjau di browser")
    sp.add_argument("file")
    sp.add_argument("--port", type=int, default=8765)
    sp.set_defaults(func=cmd_live)

    sp = sub.add_parser("info", help="bantuan & versi")
    sp.set_defaults(func=cmd_info)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "cmd", None):
        return cmd_info(args)
    try:
        return args.func(args)
    except MotionError as exc:
        print(exc.pretty(), file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"Error: berkas tidak ditemukan: {exc.filename}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ndihentikan.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
