"""Nilai & utilitas runtime Motion Script."""

from __future__ import annotations

import math


class MotionFunction:
    """Fungsi yang ditulis di Motion Script (punya closure)."""

    __slots__ = ("decl", "closure", "name", "__name__")

    def __init__(self, decl, closure, name=None):
        self.decl = decl
        self.closure = closure
        self.name = name or getattr(decl, "name", "anonim")

    def __repr__(self) -> str:
        return f"<fn {self.name}>"


class BoundMethod:
    """Metode yang sudah terikat ke objek (mis. `s.lingkaran`)."""

    __slots__ = ("obj", "fn", "name")

    def __init__(self, obj, fn, name):
        self.obj = obj
        self.fn = fn
        self.name = name

    def __call__(self, *args, **kwargs):
        return self.fn(self.obj, *args, **kwargs)

    def __repr__(self) -> str:
        return f"<metode {self.name}>"


class Instance:
    """Instance dari struct Motion Script."""

    __slots__ = ("type_name", "fields", "methods")

    def __init__(self, type_name: str, fields: dict | None = None):
        self.type_name = type_name
        self.fields = dict(fields or {})
        self.methods: dict = {}

    def __repr__(self) -> str:
        body = ", ".join(f"{k}: {fmt(v)}" for k, v in self.fields.items())
        return f"{self.type_name} {{ {body} }}"


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def truthy(v) -> bool:
    if v is None or v is False:
        return False
    if v is True:
        return True
    if is_number(v):
        return v != 0
    if isinstance(v, str):
        return len(v) > 0
    if isinstance(v, (list, dict)):
        return len(v) > 0
    return True


def fmt(v) -> str:
    """Format nilai jadi teks untuk output program."""
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if is_number(v):
        f = float(v)
        if f == int(f) and abs(f) < 1e15:
            return str(int(f))
        return repr(round(f, 10)).rstrip("0").rstrip(".") if "." in repr(f) else repr(f)
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return "[" + ", ".join(quote_if_str(x) for x in v) + "]"
    if isinstance(v, Instance):
        return repr(v)
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {quote_if_str(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (MotionFunction, BoundMethod)):
        return repr(v)
    return str(v)


def quote_if_str(v) -> str:
    if isinstance(v, str):
        return '"' + v + '"'
    return fmt(v)


def type_name(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if is_number(v):
        return "num"
    if isinstance(v, str):
        return "teks"
    if isinstance(v, list):
        return "daftar"
    if isinstance(v, dict):
        return "objek"
    if isinstance(v, Instance):
        return v.type_name
    if isinstance(v, MotionFunction) or isinstance(v, BoundMethod):
        return "fungsi"
    return type(v).__name__


def clamp01(x: float) -> float:
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


# ---------------------------------------------------------------------------
# Easing: kurva akselerasi untuk animasi
# ---------------------------------------------------------------------------
def _back_in(t: float) -> float:
    c = 1.70158
    return c * t * t * t - c * t * t


def _back_out(t: float) -> float:
    c = 1.70158
    t -= 1
    return 1 + c * t * t * t + c * t * t


def _elastic_out(t: float) -> float:
    if t == 0 or t == 1:
        return t
    c = (2 * math.pi) / 3
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * c) + 1


def _bounce_out(t: float) -> float:
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    if t < 2 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def _spring(t: float) -> float:
    # getaran meredam: cukup untuk kesan "hidup"
    return 1 - math.exp(-6 * t) * math.cos(9 * t)


EASINGS = {
    "linear": lambda t: t,
    "ease": lambda t: 3 * t * t - 2 * t * t * t,
    "easeIn": lambda t: t * t * t,
    "easeOut": lambda t: 1 - (1 - t) ** 3,
    "easeInOut": lambda t: 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2,
    "easeInQuad": lambda t: t * t,
    "easeOutQuad": lambda t: 1 - (1 - t) ** 2,
    "easeInOutQuad": lambda t: 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2,
    "easeInCubic": lambda t: t ** 3,
    "easeOutCubic": lambda t: 1 - (1 - t) ** 3,
    "easeInQuart": lambda t: t ** 4,
    "easeOutQuart": lambda t: 1 - (1 - t) ** 4,
    "easeInExpo": lambda t: 0 if t == 0 else 2 ** (10 * t - 10),
    "easeOutExpo": lambda t: 1 if t == 1 else 1 - 2 ** (-10 * t),
    "easeInOutExpo": lambda t: (
        0 if t == 0 else 1 if t == 1 else
        (2 ** (20 * t - 10) / 2 if t < 0.5 else (2 - 2 ** (-20 * t + 10)) / 2)
    ),
    "easeOutBack": _back_out,
    "easeInBack": _back_in,
    "easeOutElastic": _elastic_out,
    "easeOutBounce": _bounce_out,
    "spring": _spring,
    "smooth": lambda t: t * t * (3 - 2 * t),
    "step": lambda t: 0.0 if t < 1.0 else 1.0,
    "masuk": lambda t: 1 - (1 - t) ** 3,
    "keluar": lambda t: t ** 3,
    "memantul": _bounce_out,
    "kenyal": _elastic_out,
}


def easing(name: str):
    fn = EASINGS.get(name)
    if fn is None:
        raise KeyError(name)
    return fn
