"""Modul pustaka Motion Script yang bisa diimpor skrip.

Modul bawaan ditulis dalam Python tetapi tampil sebagai objek Motion:
- `math`  : fungsi matematika
- `warna` : utilitas warna
- `waktu` : bantuan timing
"""

from __future__ import annotations

import math

from .errors import RuntimeMotionError
from .scene import color_parts, lerp_color, parse_color


class Module:
    def __init__(self, name: str, members: dict):
        self.name = name
        self.members = members

    def get(self, key: str):
        if key in self.members:
            v = self.members[key]
            return v() if callable(v) and getattr(v, "_lazy", False) else v
        raise KeyError(key)

    def __repr__(self):
        return f"<modul {self.name}>"


def _math_module() -> Module:
    names = [
        "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "hypot",
        "floor", "ceil", "log", "log2", "log10", "exp", "fabs", "radians",
        "degrees", "pow", "sign",
    ]
    members = {n: getattr(math, n) for n in names if hasattr(math, n)}
    members.update({
        "pi": math.pi, "e": math.e, "tau": math.tau, "inf": float("inf"),
        "bulat": lambda x: float(round(float(x))),
        "round": lambda x: float(round(float(x))),
        "lantai": lambda x: float(math.floor(float(x))),
        "langit": lambda x: float(math.ceil(float(x))),
        "akar": lambda x: math.sqrt(float(x)),
        "pangkat": lambda a, b: float(a) ** float(b),
        "derajat": lambda r: math.degrees(float(r)),
        "radian": lambda d: math.radians(float(d)),
        "jarak": lambda x1, y1, x2, y2: math.hypot(float(x2) - float(x1), float(y2) - float(y1)),
        "batas": lambda v, lo, hi: max(float(lo), min(float(hi), float(v))),
    })
    return Module("math", members)


def _color_module() -> Module:
    def campur(a, b, t=0.5):
        return lerp_color(parse_color(a), parse_color(b), float(t))

    def terang(a, t=0.2):
        return lerp_color(parse_color(a), "#ffffff", float(t))

    def gelap(a, t=0.2):
        return lerp_color(parse_color(a), "#000000", float(t))

    def alpha(a, v=0.5):
        parts = color_parts(parse_color(a))
        if not parts:
            raise RuntimeMotionError(f"warna '{a}' tidak bisa diberi alpha")
        r, g, b, _ = parts
        return f"rgba({r},{g},{b},{float(v):.3f})"

    def hsl(h, s=0.7, l=0.5):
        import colorsys
        r, g, b = colorsys.hls_to_rgb((float(h) % 360) / 360.0, float(l), float(s))
        return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"

    def rgb(r, g, b):
        return f"#{int(r):02x}{int(g):02x}{int(b):02x}"

    def pecah(a):
        p = color_parts(parse_color(a))
        if not p:
            raise RuntimeMotionError(f"warna '{a}' tidak bisa dipecah")
        return [float(p[0]), float(p[1]), float(p[2]), float(p[3])]

    return Module("warna", {
        "campur": campur, "mix": campur, "terang": terang, "lighten": terang,
        "gelap": gelap, "darken": gelap, "alpha": alpha, "hsl": hsl, "rgb": rgb,
        "pecah": pecah, "parse": lambda a: parse_color(a),
    })


def _time_module() -> Module:
    return Module("waktu", {
        "detik": lambda ms: float(ms) / 1000.0,
        "ms": lambda detik: float(detik) * 1000.0,
        "fps": lambda detik, fps=30: float(detik) * float(fps),
        "stagger": lambda i, jarak=0.08: float(i) * float(jarak),
    })


MODULES = {
    "math": _math_module,
    "matematika": _math_module,
    "warna": _color_module,
    "color": _color_module,
    "waktu": _time_module,
    "time": _time_module,
}


def load_module(name: str, interp):
    factory = MODULES.get(name)
    if factory is None:
        raise RuntimeMotionError(
            f"modul '{name}' tidak ada. Tersedia: {', '.join(sorted(MODULES))}")
    return factory()
