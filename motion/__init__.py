"""Motion Script — bahasa pemrograman animasi.

Sintaks memadukan Python (for/in, indentasi lembut), Rust (let mut, -> tipe),
TypeScript (const, template string), dan C/C++ (blok {}, // komentar).

Contoh singkat:

    adegan(1080, 1080, latar = "#0b1020")
    let bola = lingkaran(540, 540, 60, {isi: "#38bdf8", cahaya: 20})
    bola.muncul(0.4).pindah(540, 300, 1.0, "easeOutBack")

Jalankan:  python3 -m motion run skrip.motion
"""

from __future__ import annotations

__version__ = "1.1.0"

from .errors import (  # noqa: E402
    LexError, MotionError, ParseError, RenderError, RuntimeMotionError,
    TypeErrorMotion,
)
from .interpreter import Interpreter, run_file, run_source  # noqa: E402
from .parser import parse  # noqa: E402
from .render import render_animated, render_at, render_scene  # noqa: E402
from .scene import Element, Scene  # noqa: E402
from .values import EASINGS, fmt  # noqa: E402

__all__ = [
    "__version__", "Interpreter", "run_file", "run_source", "parse",
    "render_at", "render_animated", "render_scene", "Scene", "Element",
    "MotionError", "LexError", "ParseError", "RuntimeMotionError",
    "TypeErrorMotion", "RenderError", "EASINGS", "fmt",
]
