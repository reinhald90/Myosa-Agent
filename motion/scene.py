"""Model adegan (scene) untuk Motion Script: elemen, keyframe, easing."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .errors import RuntimeMotionError
from .values import EASINGS, clamp01, easing

_uid = [0]


def next_id(prefix: str = "e") -> str:
    _uid[0] += 1
    return f"{prefix}{_uid[0]}"


# ---------------------------------------------------------------------------
# Warna
# ---------------------------------------------------------------------------
NAMED_COLORS = {
    "merah": "#ef4444", "biru": "#3b82f6", "hijau": "#22c55e", "kuning": "#facc15",
    "ungu": "#a855f7", "oranye": "#f97316", "pink": "#ec4899", "cyan": "#22d3ee",
    "putih": "#ffffff", "hitam": "#000000", "abu": "#9ca3af", "emas": "#f5c542",
    "navy": "#0f172a", "teal": "#14b8a6", "indigo": "#6366f1", "lime": "#a3e635",
    "red": "#ef4444", "blue": "#3b82f6", "green": "#22c55e", "yellow": "#facc15",
    "purple": "#a855f7", "orange": "#f97316", "white": "#ffffff", "black": "#000000",
    "gray": "#9ca3af", "grey": "#9ca3af", "gold": "#f5c542", "transparent": "none",
    "none": "none",
}


def parse_color(c) -> str:
    if c is None:
        return "none"
    if isinstance(c, (list, tuple)):
        # [r, g, b] atau [r, g, b, a]
        vals = list(c)
        if len(vals) >= 3:
            r, g, b = (int(clamp01(float(v) / (1 if v <= 1 else 255)) * 255) if v <= 1 else int(v) for v in vals[:3])
            if len(vals) == 4:
                a = float(vals[3])
                return f"rgba({r},{g},{b},{a:.3f})"
            return f"#{r:02x}{g:02x}{b:02x}"
        raise RuntimeMotionError("warna berupa daftar butuh 3 atau 4 angka")
    s = str(c).strip()
    if s.lower() in NAMED_COLORS:
        return NAMED_COLORS[s.lower()]
    return s


def color_parts(c: str) -> tuple[int, int, int, float] | None:
    """Ubah '#rrggbb' atau 'rgba(...)' menjadi (r,g,b,a)."""
    if not isinstance(c, str):
        return None
    s = c.strip()
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) == 6:
            try:
                return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0
            except ValueError:
                return None
        if len(h) == 8:
            try:
                return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16) / 255
            except ValueError:
                return None
    if s.startswith("rgb"):
        inner = s[s.find("(") + 1:s.find(")")]
        nums = [x.strip() for x in inner.split(",")]
        try:
            r, g, b = (int(float(x)) for x in nums[:3])
            a = float(nums[3]) if len(nums) > 3 else 1.0
            return r, g, b, a
        except ValueError:
            return None
    return None


def lerp_color(a: str, b: str, t: float) -> str:
    pa, pb = color_parts(a), color_parts(b)
    if not pa or not pb:
        return b if t >= 1 else a
    r = round(pa[0] + (pb[0] - pa[0]) * t)
    g = round(pa[1] + (pb[1] - pa[1]) * t)
    bl = round(pa[2] + (pb[2] - pa[2]) * t)
    al = pa[3] + (pb[3] - pa[3]) * t
    if abs(al - 1.0) < 1e-6:
        return f"#{r:02x}{g:02x}{bl:02x}"
    return f"rgba({r},{g},{bl},{al:.3f})"


# ---------------------------------------------------------------------------
# Gradien
# ---------------------------------------------------------------------------
class Gradient:
    __slots__ = ("kind", "coords", "stops", "gid", "angle")

    def __init__(self, kind: str, coords, stops):
        self.kind = kind
        self.coords = coords
        self.stops = stops
        self.gid = next_id("grad")
        self.angle = None

    def __repr__(self):
        return f"<gradien {self.kind}>"


def make_linear_gradient(colors, angle=90):
    if not isinstance(colors, list) or not colors:
        raise RuntimeMotionError("gradien butuh daftar warna")
    cols = [parse_color(c) if not isinstance(c, Gradient) else c for c in colors]
    stops = []
    n = max(1, len(cols) - 1)
    for i, c in enumerate(cols):
        stops.append((i / n if n else 0.0, c))
    return Gradient("linear", angle, stops)


def make_radial_gradient(colors, cx=0.5, cy=0.5, r=0.7):
    if not isinstance(colors, list) or not colors:
        raise RuntimeMotionError("gradien butuh daftar warna")
    cols = [parse_color(c) for c in colors]
    stops = []
    n = max(1, len(cols) - 1)
    for i, c in enumerate(cols):
        stops.append((i / n if n else 0.0, c))
    return Gradient("radial", (cx, cy, r), stops)


# ---------------------------------------------------------------------------
# Keyframe
# ---------------------------------------------------------------------------
@dataclass
class KeyFrame:
    t: float
    value: object
    ease: str = "linear"


class Element:
    """Satu benda di kanvas (lingkaran, teks, gambar, grup, ...)."""

    def __init__(self, kind: str, attrs: dict, scene: "Scene", parent: "Element | None" = None):
        self.kind = kind
        self.attrs = dict(attrs)
        self.scene = scene
        self.parent = parent
        self.id = next_id(kind)
        self.kf: dict[str, list[KeyFrame]] = {}
        self.children: list[Element] = []
        self.meta: dict = {}

    # -- dasar ----------------------------------------------------------
    def base(self, prop, default=None):
        return self.attrs.get(prop, default)

    def value_at(self, prop, t: float):
        frames = self.kf.get(prop)
        if not frames:
            return self.attrs.get(prop)
        if t <= frames[0].t:
            return frames[0].value
        prev = frames[0]
        for fr in frames[1:]:
            if t <= fr.t:
                span = fr.t - prev.t
                if span <= 1e-9:
                    return fr.value
                p = (t - prev.t) / span
                fn = EASINGS.get(fr.ease or "linear", EASINGS["linear"])
                return _interp(prev.value, fr.value, fn(clamp01(p)))
            prev = fr
        return frames[-1].value

    def current(self, prop):
        return self.value_at(prop, self.scene.time)

    def animate(self, prop: str, target, dur: float, ease: str = "linear", delay: float = 0.0):
        if isinstance(ease, str):
            key = ease
            if key not in EASINGS:
                # coba nama mudah: "out", "in", "inout"
                alias = {"out": "easeOut", "in": "easeIn", "inout": "easeInOut",
                         "ease-out": "easeOut", "ease-in": "easeIn",
                         "ease-in-out": "easeInOut", "bounce": "easeOutBounce",
                         "elastic": "easeOutElastic", "back": "easeOutBack"}
                key = alias.get(key.lower(), "ease")
            ease_name = key
        else:
            ease_name = "linear"
        if dur is None or dur < 0:
            raise RuntimeMotionError(f"durasi animasi tidak boleh negatif: {dur}")
        chain = float(self.meta.get("chain", 0.0))
        base = self.scene.time if self.scene.time > chain else chain
        start = base + max(0.0, float(delay)) + float(self.meta.get("delay", 0.0))
        cur = self.value_at(prop, start)
        frames = self.kf.setdefault(prop, [])
        frames[:] = [f for f in frames if f.t <= start + 1e-9]
        if not frames or frames[-1].t < start - 1e-9:
            frames.append(KeyFrame(start, cur))
        if dur == 0:
            frames[-1].value = target
            frames[-1].ease = ease_name
        else:
            frames.append(KeyFrame(start + float(dur), target, ease_name))
            self.scene.extend(start + float(dur))
        self.scene.extend(start)
        self.meta["chain"] = start + float(dur)
        return self

    def add_child(self, el: "Element"):
        self.children.append(el)
        return el

    def animate_many(self, props: dict, dur: float, ease: str = "linear", delay: float = 0.0):
        """Animasikan beberapa properti pada waktu mulai yang SAMA (paralel)."""
        if isinstance(ease, str):
            from .values import EASINGS as _E
            alias = {"out": "easeOut", "in": "easeIn", "inout": "easeInOut",
                     "bounce": "easeOutBounce", "elastic": "easeOutElastic",
                     "back": "easeOutBack"}
            ease_name = ease if ease in _E else alias.get(ease.lower(), "ease")
        else:
            ease_name = "linear"
        chain = float(self.meta.get("chain", 0.0))
        base = self.scene.time if self.scene.time > chain else chain
        start = base + max(0.0, float(delay)) + float(self.meta.get("delay", 0.0))
        dur = max(0.0, float(dur))
        end = start + dur
        for prop, target in props.items():
            cur = self.value_at(prop, start)
            frames = self.kf.setdefault(prop, [])
            frames[:] = [f for f in frames if f.t <= start + 1e-9]
            if not frames or frames[-1].t < start - 1e-9:
                frames.append(KeyFrame(start, cur))
            if dur == 0:
                frames[-1].value = target
                frames[-1].ease = ease_name
            else:
                frames.append(KeyFrame(end, target, ease_name))
        self.meta["chain"] = end
        self.scene.extend(end)
        return self

    def end_time(self) -> float:
        end = 0.0
        for frames in self.kf.values():
            if frames:
                end = max(end, frames[-1].t)
        for c in self.children:
            end = max(end, c.end_time())
        return end

    def __repr__(self):
        return f"<{self.kind}#{self.id}>"


def _interp(a, b, t: float):
    if isinstance(a, bool) or isinstance(b, bool):
        return b if t >= 0.5 else a
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * t
    if isinstance(a, str) and isinstance(b, str):
        pa, pb = color_parts(a), color_parts(b)
        if pa and pb:
            return lerp_color(a, b, t)
        return b if t >= 0.5 else a
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b):
        return [_interp(x, y, t) for x, y in zip(a, b)]
    return b if t >= 0.5 else a


class Scene:
    """Kanvas tunggal: menampung elemen dan waktu berjalan."""

    def __init__(self, width: float = 1080, height: float = 1080, bg="#0b1020", fps: int = 30, name="scene"):
        self.width = float(width)
        self.height = float(height)
        self.bg = bg if isinstance(bg, Gradient) else parse_color(bg)
        self.fps = int(fps) if fps else 30
        self.name = name
        self.elements: list[Element] = []
        self.time = 0.0
        self.duration = 0.0
        self._time_stack: list[float] = []
        self.meta: dict = {}

    # -- waktu ----------------------------------------------------------
    def extend(self, t: float):
        if t > self.duration:
            self.duration = t

    def advance(self, seconds: float):
        self.time += max(0.0, float(seconds))
        self.extend(self.time)

    def add(self, el: Element) -> Element:
        self.elements.append(el)
        return el

    def join(self):
        for el in self.elements:
            self.extend(el.end_time())
        return self.duration

    # -- efek -----------------------------------------------------------
    def pop(self, el: Element, dur=0.5, ease="easeOutBack"):
        el.animate("opacity", 1, dur * 0.6, "easeOut")
        el.animate("scale", 1, dur, ease)
        return el

    def __repr__(self):
        return f"<Scene {self.name} {int(self.width)}x{int(self.height)} {len(self.elements)} elemen>"
