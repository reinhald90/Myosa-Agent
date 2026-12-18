"""Pustaka bawaan Motion Script: bentuk, teks, efek, waktu."""

from __future__ import annotations

import math
import os
import random as _random

from .errors import RuntimeMotionError
from .scene import (
    EASINGS, Element, Gradient, Scene, make_linear_gradient, make_radial_gradient,
    parse_color,
)
from .values import MotionFunction, fmt, is_number, truthy


class Env:
    """Lingkungan runtime kecil yang dipakai fungsi bawaan."""

    def __init__(self):
        self.scenes: list[Scene] = []
        self.scene: Scene | None = None
        self.exports: dict = {}
        self.output: list[str] = []
        self.frame_dir: str | None = None
        self.base_dir: str = "."


# ---------------------------------------------------------------------------
# utilitas argumen
# ---------------------------------------------------------------------------
def _num(v, name, default=None):
    if v is None and default is not None:
        return float(default)
    if not is_number(v):
        raise RuntimeMotionError(f"{name} harus angka, bukan {type(v).__name__}")
    return float(v)


def _color(v, default="none"):
    if v is None:
        return default
    if isinstance(v, Gradient):
        return v
    return parse_color(v)


def _opts(d) -> dict:
    if d is None:
        return {}
    if isinstance(d, dict):
        return d
    raise RuntimeMotionError("opsi harus berupa objek { ... }")


def _element_meta(el: Element, opts: dict, extra: dict | None = None):
    el.attrs["opacity"] = float(opts.get("alpha", opts.get("opacity", 1.0)))
    el.attrs["scale"] = float(opts.get("skala", opts.get("scale", 1.0)))
    el.attrs["rotate"] = float(opts.get("putar", opts.get("rotate", 0.0)))
    if "cahaya" in opts or "glow" in opts:
        el.attrs["glow"] = float(opts.get("cahaya", opts.get("glow")))
        el.attrs["glowColor"] = _color(opts.get("warnaCahaya", opts.get("glowColor")), "#ffffff")
    if "kabur" in opts or "blur" in opts:
        el.attrs["blur"] = float(opts.get("kabur", opts.get("blur")))
    if "bayangan" in opts or "shadow" in opts:
        sh = opts.get("bayangan", opts.get("shadow"))
        if isinstance(sh, dict):
            el.attrs["shadow"] = {
                "dx": float(sh.get("x", 0)), "dy": float(sh.get("y", 8)),
                "blur": float(sh.get("blur", 12)),
                "color": _color(sh.get("warna", "#000000")),
                "alpha": float(sh.get("alpha", 0.45)),
            }
        else:
            el.attrs["shadow"] = {"dx": 0, "dy": 8, "blur": 14,
                                  "color": "#000000", "alpha": 0.45}
    if "animasi" in opts:
        # daftar keyframe awal: [{x:.., t:..}]
        pass
    return el


# ---------------------------------------------------------------------------
# pustaka
# ---------------------------------------------------------------------------
class Stdlib:
    def __init__(self, env: Env):
        self.env = env
        self.rng = _random.Random(7)
        self.funcs = self._build()

    # -- pembantu -------------------------------------------------------
    def need_scene(self) -> Scene:
        if self.env.scene is None:
            raise RuntimeMotionError("belum ada adegan; panggil adegan() lebih dulu")
        return self.env.scene

    def add(self, el: Element, parent=None) -> Element:
        scene = self.need_scene()
        if parent is not None:
            if not isinstance(parent, Element):
                raise RuntimeMotionError("induk elemen harus grup/adegan")
            parent.add_child(el)
        scene.add(el)
        scene.extend(el.end_time())
        return el

    # -- fungsi ---------------------------------------------------------
    def _build(self) -> dict:
        f = {}
        env = self.env

        # ------- output & waktu -------
        def tulis(*args):
            text = " ".join(fmt(a) for a in args)
            env.output.append(text)
            print(text)
            return None

        def cacah(*args):
            text = " ".join(fmt(a) for a in args)
            env.output.append(text)
            return None

        def adegan(lebar=1080, tinggi=1080, latar="#0b1020", fps=30, nama="scene"):
            sc = Scene(_num(lebar, "lebar"), _num(tinggi, "tinggi"), _color(latar, "#0b1020"),
                       int(_num(fps, "fps", 30)), str(nama))
            env.scenes.append(sc)
            env.scene = sc
            return sc

        def durasi(detik):
            sc = self.need_scene()
            sc.extend(sc.time + max(0.0, _num(detik, "detik")))
            return sc.duration

        def tunggu(detik):
            sc = self.need_scene()
            sc.advance(_num(detik, "detik"))
            return sc.time

        def sekarang():
            return self.need_scene().time

        def total():
            return self.need_scene().duration

        def awal():
            sc = self.need_scene()
            sc.time = 0.0
            return 0.0

        def pada(t):
            sc = self.need_scene()
            sc.time = max(0.0, _num(t, "waktu"))
            sc.extend(sc.time)
            return sc.time

        def selesai():
            sc = self.need_scene()
            sc.join()
            return sc.duration

        # ------- bentuk -------
        def lingkaran(cx=0, cy=0, r=50, opsi=None):
            o = _opts(opsi)
            el = Element("circle", {
                "cx": _num(cx, "cx"), "cy": _num(cy, "cy"), "r": _num(r, "r"),
                "fill": _color(o.get("isi", o.get("fill", o.get("warna"))), "#6ee7ff"),
                "stroke": _color(o.get("garis", o.get("stroke")), "none"),
                "strokeWidth": float(o.get("tebal", o.get("strokeWidth", 0))),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def kotak(x=0, y=0, w=100, h=100, opsi=None):
            o = _opts(opsi)
            el = Element("rect", {
                "x": _num(x, "x"), "y": _num(y, "y"),
                "w": _num(w, "w"), "h": _num(h, "h"),
                "rx": float(o.get("sudut", o.get("rx", 0))),
                "fill": _color(o.get("isi", o.get("fill", o.get("warna"))), "#6ee7ff"),
                "stroke": _color(o.get("garis", o.get("stroke")), "none"),
                "strokeWidth": float(o.get("tebal", o.get("strokeWidth", 0))),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def teks(x=0, y=0, isi="", opsi=None):
            o = _opts(opsi)
            el = Element("text", {
                "x": _num(x, "x"), "y": _num(y, "y"), "text": fmt(isi),
                "fill": _color(o.get("isi", o.get("warna", o.get("fill"))), "#e8f0ff"),
                "fontSize": float(o.get("ukuran", o.get("fontSize", 48))),
                "fontWeight": str(o.get("tebal", o.get("fontWeight", 700))),
                "fontFamily": str(o.get("font", o.get("fontFamily",
                                                    "'Inter','Segoe UI',system-ui,sans-serif"))),
                "anchor": str(o.get("anchor", o.get("rata", "middle"))),
                "letterSpacing": float(o.get("spasi", o.get("letterSpacing", 0))),
                "stroke": _color(o.get("garis"), "none"),
                "strokeWidth": float(o.get("tebalGaris", 0)),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def garis(x1=0, y1=0, x2=100, y2=100, opsi=None):
            o = _opts(opsi)
            el = Element("line", {
                "x1": _num(x1, "x1"), "y1": _num(y1, "y1"),
                "x2": _num(x2, "x2"), "y2": _num(y2, "y2"),
                "stroke": _color(o.get("warna", o.get("stroke")), "#38bdf8"),
                "strokeWidth": float(o.get("tebal", o.get("strokeWidth", 4))),
                "linecap": str(o.get("ujung", "round")),
                "dash": o.get("putus", None),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def jalur(d="", opsi=None):
            o = _opts(opsi)
            el = Element("path", {
                "d": str(d),
                "fill": _color(o.get("isi", o.get("fill")), "none"),
                "stroke": _color(o.get("garis", o.get("stroke")), "#38bdf8"),
                "strokeWidth": float(o.get("tebal", o.get("strokeWidth", 4))),
                "linecap": str(o.get("ujung", "round")),
                "linejoin": str(o.get("sambung", "round")),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def _points(raw):
            if not isinstance(raw, list):
                raise RuntimeMotionError("titik harus daftar, mis. [[0,0],[100,50]]")
            pts: list[tuple[float, float]] = []
            if raw and not isinstance(raw[0], list):
                if len(raw) % 2 != 0:
                    raise RuntimeMotionError("titik datar butuh jumlah genap")
                for i in range(0, len(raw), 2):
                    pts.append((float(raw[i]), float(raw[i + 1])))
            else:
                for p in raw:
                    if not isinstance(p, list) or len(p) < 2:
                        raise RuntimeMotionError("setiap titik harus [x, y]")
                    pts.append((float(p[0]), float(p[1])))
            return pts

        def poligon(titik, opsi=None):
            o = _opts(opsi)
            pts = _points(titik)
            el = Element("polygon", {
                "points": pts,
                "fill": _color(o.get("isi", o.get("fill")), "#6ee7ff"),
                "stroke": _color(o.get("garis", o.get("stroke")), "none"),
                "strokeWidth": float(o.get("tebal", o.get("strokeWidth", 0))),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def garis_ganda(titik, opsi=None):
            o = _opts(opsi)
            pts = _points(titik)
            el = Element("polyline", {
                "points": pts,
                "fill": "none",
                "stroke": _color(o.get("warna", o.get("stroke")), "#38bdf8"),
                "strokeWidth": float(o.get("tebal", 4)),
                "linecap": str(o.get("ujung", "round")),
                "linejoin": "round",
                "dash": o.get("putus", None),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def bintang(cx=0, cy=0, r=60, sudut=5, opsi=None):
            o = _opts(opsi)
            inner = float(o.get("dalam", 0.45)) * float(r)
            n = int(sudut)
            pts = []
            for i in range(n * 2):
                radius = float(r) if i % 2 == 0 else inner
                a = -math.pi / 2 + i * math.pi / n
                pts.append((float(cx) + radius * math.cos(a), float(cy) + radius * math.sin(a)))
            el = Element("polygon", {
                "points": pts,
                "fill": _color(o.get("isi", o.get("fill")), "#facc15"),
                "stroke": _color(o.get("garis"), "none"),
                "strokeWidth": float(o.get("tebal", 0)),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def hati(cx=0, cy=0, ukuran=80, opsi=None):
            o = _opts(opsi)
            s = float(ukuran) / 80.0
            d = (f"M {cx} {cy + 30 * s} "
                 f"C {cx - 70 * s} {cy - 20 * s}, {cx - 30 * s} {cy - 70 * s}, {cx} {cy - 30 * s} "
                 f"C {cx + 30 * s} {cy - 70 * s}, {cx + 70 * s} {cy - 20 * s}, {cx} {cy + 30 * s} Z")
            el = Element("path", {
                "d": d,
                "fill": _color(o.get("isi", o.get("fill")), "#ec4899"),
                "stroke": _color(o.get("garis"), "none"),
                "strokeWidth": float(o.get("tebal", 0)),
                "linecap": "round", "linejoin": "round",
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def gambar(src, x=0, y=0, w=None, h=None, opsi=None):
            o = _opts(opsi)
            width = _num(w, "w", 200) if w is not None else 200.0
            height = _num(h, "h", width) if h is not None else width
            href = str(src)
            if href.startswith("http") or href.startswith("data:"):
                pass
            else:
                path = href if os.path.isabs(href) else os.path.join(env.base_dir, href)
                if os.path.exists(path):
                    with open(path, "rb") as fh:
                        import base64
                        ext = os.path.splitext(path)[1].lower().lstrip(".") or "png"
                        mime = {"jpg": "jpeg", "svg": "svg+xml"}.get(ext, ext)
                        href = f"data:image/{mime};base64," + base64.b64encode(fh.read()).decode()
            el = Element("image", {
                "href": href, "x": _num(x, "x"), "y": _num(y, "y"),
                "w": width, "h": height, "fit": str(o.get("muat", "xMidYMid meet")),
                "radius": float(o.get("sudut", 0)),
            }, self.need_scene())
            return self.add(_element_meta(el, o))

        def grup(x=0, y=0, opsi=None):
            o = _opts(opsi)
            el = Element("group", {"x": _num(x, "x"), "y": _num(y, "y")}, self.need_scene())
            return self.add(_element_meta(el, o))

        # ------- efek & gradien -------
        def gradien_linear(warna, sudut=90):
            return make_linear_gradient(warna, sudut)

        def gradien_radial(warna, cx=0.5, cy=0.5, r=0.7):
            return make_radial_gradient(warna, cx, cy, r)

        def ease(nama):
            if nama not in EASINGS:
                raise RuntimeMotionError(
                    f"easing '{nama}' tidak ada. Pilihan: {', '.join(sorted(EASINGS))}")
            return nama

        def acak(a=1, b=None):
            if b is None:
                return self.rng.uniform(0, float(a))
            return self.rng.uniform(float(a), float(b))

        def acak_bulat(a, b=None):
            if b is None:
                return self.rng.randint(0, int(a))
            return self.rng.randint(int(a), int(b))

        def pilih(daftar):
            if not isinstance(daftar, list) or not daftar:
                raise RuntimeMotionError("pilih() butuh daftar tidak kosong")
            return daftar[self.rng.randrange(len(daftar))]

        def acak_benih(n):
            self.rng = _random.Random(int(n))
            return n

        def kelompok(daftar):
            return daftar

        def ulang(n, fn):
            if not is_number(n):
                raise RuntimeMotionError("ulang(n, fn) butuh jumlah angka")
            out = []
            for i in range(int(n)):
                if isinstance(fn, (MotionFunction,)) or callable(fn):
                    out.append(fn(float(i)))
            return out

        def setiap(daftar, fn):
            if not isinstance(daftar, list):
                raise RuntimeMotionError("setiap(daftar, fn) butuh daftar")
            return [fn(v, float(i)) for i, v in enumerate(daftar)]

        f.update({
            "tulis": tulis, "print": tulis, "cacah": cacah,
            "adegan": adegan, "durasi": durasi, "tunggu": tunggu,
            "sekarang": sekarang, "total": total, "awal": awal,
            "pada": pada, "selesai": selesai,
            "lingkaran": lingkaran, "kotak": kotak, "teks": teks,
            "garis": garis, "jalur": jalur, "poligon": poligon,
            "garis_ganda": garis_ganda, "bintang": bintang, "hati": hati,
            "gambar": gambar, "grup": grup,
            "gradien_linear": gradien_linear, "gradien_radial": gradien_radial,
            "ease": ease, "acak": acak, "acak_bulat": acak_bulat, "pilih": pilih,
            "acak_benih": acak_benih, "kelompok": kelompok, "ulang": ulang,
            "setiap": setiap,
            # alias bahasa Inggris supaya nyaman untuk pengguna TS/Rust
            "scene": adegan, "circle": lingkaran, "rect": kotak, "text": teks,
            "line": garis, "path": jalur, "polygon": poligon, "star": bintang,
            "heart": hati, "image": gambar, "group": grup,
            "linearGradient": gradien_linear, "radialGradient": gradien_radial,
            "random": acak, "wait": tunggu, "time": sekarang,
        })
        return f

    def lookup(self, name: str):
        return self.funcs.get(name)
