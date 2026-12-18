"""Renderer SVG untuk Motion Script.

Menghasilkan:
- snapshot SVG pada detik tertentu (`render_at`)
- SVG beranimasi dengan CSS keyframes (`render_animated`)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .errors import RenderError
from .scene import Element, Gradient, Scene, color_parts, parse_color
from .values import is_number


# ---------------------------------------------------------------------------
# utilitas XML
# ---------------------------------------------------------------------------
def esc(s) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def num(v) -> str:
    if isinstance(v, bool):
        return "1" if v else "0"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return "0"
    if f != f or f in (float("inf"), float("-inf")):
        return "0"
    if abs(f - round(f)) < 1e-6:
        return str(int(round(f)))
    return f"{f:.3f}".rstrip("0").rstrip(".")


_uid = [0]


def uid(prefix="g") -> str:
    _uid[0] += 1
    return f"{prefix}{_uid[0]}"


# ---------------------------------------------------------------------------
# gradien
# ---------------------------------------------------------------------------
def collect_gradients(elements: list[Element]) -> list[Gradient]:
    grads: list[Gradient] = []

    def walk(el: Element):
        for key in ("fill", "stroke", "glowColor"):
            v = el.attrs.get(key)
            if isinstance(v, Gradient) and v not in grads:
                grads.append(v)
        for c in el.children:
            walk(c)

    for el in elements:
        walk(el)
    return grads


def gradient_def(g: Gradient, scene: Scene) -> str:
    stops = "".join(
        f'<stop offset="{num(off * 100)}%" stop-color="{esc(parse_color(c))}"/>'
        for off, c in g.stops
    )
    if g.kind == "linear":
        angle = (float(g.coords) if is_number(g.coords) else 90.0) % 360
        rad = math.radians(angle)
        x1 = 50 - 50 * math.sin(rad)
        y1 = 50 - 50 * math.cos(rad)
        x2 = 50 + 50 * math.sin(rad)
        y2 = 50 + 50 * math.cos(rad)
        return (f'<linearGradient id="{g.gid}" x1="{num(x1)}%" y1="{num(y1)}%" '
                f'x2="{num(x2)}%" y2="{num(y2)}%">{stops}</linearGradient>')
    cx, cy, r = g.coords
    return (f'<radialGradient id="{g.gid}" cx="{num(cx * 100)}%" cy="{num(cy * 100)}%" '
            f'r="{num(r * 100)}%">{stops}</radialGradient>')


def paint(v) -> str:
    if v is None:
        return "none"
    if isinstance(v, Gradient):
        return f"url(#{v.gid})"
    return esc(parse_color(v))


# ---------------------------------------------------------------------------
# transformasi & gaya
# ---------------------------------------------------------------------------
def transform_for(el: Element, t: float, extra: tuple[float, float] | None = None) -> str:
    parts = []
    ax, ay = anchor_of(el, t)
    if extra:
        ax, ay = extra
    ox = el.value_at("ox", t)
    oy = el.value_at("oy", t)
    if ox is not None and oy is not None:
        ax, ay = float(ox), float(oy)
    rot = el.value_at("rotate", t) or 0
    sc = el.value_at("scale", t)
    scale = 1.0 if sc is None else float(sc)
    if rot or scale != 1.0:
        parts.append(f"translate({num(ax)} {num(ay)})")
        if rot:
            parts.append(f"rotate({num(rot)})")
        if scale != 1.0:
            parts.append(f"scale({num(scale)})")
        parts.append(f"translate({num(-ax)} {num(-ay)})")
    return " ".join(parts)


def anchor_of(el: Element, t: float) -> tuple[float, float]:
    def g(prop, default=0.0):
        v = el.value_at(prop, t)
        return float(v) if is_number(v) else default

    if el.kind == "circle":
        return g("cx"), g("cy")
    if el.kind in ("rect", "image", "group"):
        x, y = g("x"), g("y")
        w, h = g("w", 0.0), g("h", 0.0)
        if el.kind == "group":
            return x, y
        return x + w / 2, y + h / 2
    if el.kind == "text":
        return g("x"), g("y")
    if el.kind == "line":
        return (g("x1") + g("x2")) / 2, (g("y1") + g("y2")) / 2
    if el.kind in ("polygon", "polyline"):
        pts = el.value_at("points", t) or []
        if pts:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            return sum(xs) / len(xs) + g("offsetX"), sum(ys) / len(ys) + g("offsetY")
        return 0.0, 0.0
    return g("x"), g("y")


def style_for(el: Element, t: float) -> tuple[str, str]:
    """Kembalikan (attrs_gabungan, defs_tambahan)."""
    defs = []
    opacity = el.value_at("opacity", t)
    attrs = []
    op = 1.0 if opacity is None else max(0.0, min(1.0, float(opacity)))
    if op < 0.999:
        attrs.append(f'opacity="{num(op)}"')
    blur = el.value_at("blur", t)
    glow = el.value_at("glow", t)
    shadow = el.value_at("shadow", t)
    filters = []
    if blur and float(blur) > 0.01:
        fid = uid("blur")
        defs.append(f'<filter id="{fid}" x="-50%" y="-50%" width="200%" height="200%">'
                    f'<feGaussianBlur stdDeviation="{num(blur)}"/></filter>')
        filters.append(f"url(#{fid})")
    if glow and float(glow) > 0.01:
        fid = uid("glow")
        gcol = el.value_at("glowColor", t) or "#ffffff"
        defs.append(
            f'<filter id="{fid}" x="-120%" y="-120%" width="340%" height="340%">'
            f'<feGaussianBlur stdDeviation="{num(float(glow) / 2)}" result="b"/>'
            f'<feMerge><feMergeNode in="b"/><feMergeNode in="b"/>'
            f'<feMergeNode in="SourceGraphic"/></feMerge></filter>')
        filters.append(f"url(#{fid})")
    if shadow and isinstance(shadow, dict):
        fid = uid("sh")
        c = color_parts(shadow.get("color", "#000000")) or (0, 0, 0, 1)
        a = float(shadow.get("alpha", 0.45))
        defs.append(
            f'<filter id="{fid}" x="-60%" y="-60%" width="240%" height="240%">'
            f'<feDropShadow dx="{num(shadow.get("dx", 0))}" dy="{num(shadow.get("dy", 8))}" '
            f'stdDeviation="{num(shadow.get("blur", 12))}" '
            f'flood-color="rgb({c[0]},{c[1]},{c[2]})" flood-opacity="{num(a)}"/></filter>')
        filters.append(f"url(#{fid})")
    if filters:
        attrs.append(f'filter="{" ".join(filters)}"')
    return " ".join(attrs), "".join(defs)


# ---------------------------------------------------------------------------
# elemen -> SVG
# ---------------------------------------------------------------------------
def render_element(el: Element, t: float, animated: bool = False, dur: float = 1.0) -> str:
    defs_all: list[str] = []
    body = _element_body(el, t, animated, dur, defs_all)
    if body is None:
        return ""
    tf = transform_for(el, t)
    style, deftxt = style_for(el, t)
    defs_all.append(deftxt)
    anim = _anim_attr(el, t, animated, dur)
    attrs = " ".join(x for x in (style, anim) if x)
    tfattr = f' transform="{tf}"' if tf else ""
    out = f'<g{(" " + attrs) if attrs else ""}{tfattr}>{body}</g>'
    return "".join(defs_all) + out


def _anim_attr(el: Element, t: float, animated: bool, dur: float) -> str:
    """Animasi CSS per-elemen (dipakai mode beranimasi penuh)."""
    return ""


def _element_body(el: Element, t: float, animated: bool, dur: float, defs: list[str]) -> str | None:
    k = el.kind
    def g(prop, default=0.0):
        v = el.value_at(prop, t)
        if v is None:
            return default
        if is_number(v):
            return float(v)
        return default

    if k == "circle":
        return (f'<circle cx="{num(g("cx"))}" cy="{num(g("cy"))}" r="{num(max(0.0, g("r")))}" '
                f'fill="{paint(el.value_at("fill", t))}" stroke="{paint(el.value_at("stroke", t))}" '
                f'stroke-width="{num(g("strokeWidth"))}"/>')
    if k == "rect":
        rx = g("rx")
        return (f'<rect x="{num(g("x"))}" y="{num(g("y"))}" width="{num(max(0.0, g("w")))}" '
                f'height="{num(max(0.0, g("h")))}"'
                + (f' rx="{num(rx)}"' if rx else "")
                + f' fill="{paint(el.value_at("fill", t))}" '
                  f'stroke="{paint(el.value_at("stroke", t))}" '
                  f'stroke-width="{num(g("strokeWidth"))}"/>')
    if k == "text":
        txt = el.value_at("text", t)
        txt = "" if txt is None else str(txt)
        reveal = el.value_at("reveal", t)
        if reveal is not None and float(reveal) < 0.999:
            n = int(round(len(txt) * max(0.0, min(1.0, float(reveal)))))
            txt = txt[:n]
        anchor_map = {"middle": "middle", "tengah": "middle", "start": "start",
                      "kiri": "start", "left": "start", "end": "end", "kanan": "end",
                      "right": "end"}
        anchor = anchor_map.get(str(el.value_at("anchor", t)), "middle")
        ls = g("letterSpacing")
        return (f'<text x="{num(g("x"))}" y="{num(g("y"))}" '
                f'fill="{paint(el.value_at("fill", t))}" '
                f'font-size="{num(g("fontSize", 48))}" '
                f'font-weight="{esc(el.value_at("fontWeight", t) or 700)}" '
                f'font-family="{esc(el.value_at("fontFamily", t) or "Inter,Segoe UI,sans-serif")}" '
                f'text-anchor="{anchor}"'
                + (f' letter-spacing="{num(ls)}"' if ls else "")
                + f' stroke="{paint(el.value_at("stroke", t))}" '
                  f'stroke-width="{num(g("strokeWidth"))}" '
                  f'dominant-baseline="middle">{esc(txt)}</text>')
    if k == "line":
        dash = el.value_at("dash", t)
        dashattr = ""
        if dash:
            vals = dash if isinstance(dash, list) else [dash]
            dashattr = ' stroke-dasharray="' + ",".join(num(x) for x in vals) + '"'
        return (f'<line x1="{num(g("x1"))}" y1="{num(g("y1"))}" x2="{num(g("x2"))}" '
                f'y2="{num(g("y2"))}" stroke="{paint(el.value_at("stroke", t))}" '
                f'stroke-width="{num(g("strokeWidth", 4))}" '
                f'stroke-linecap="{esc(el.value_at("linecap", t) or "round")}"{dashattr}/>')
    if k in ("polygon", "polyline"):
        pts = el.value_at("points", t) or []
        ptxt = " ".join(f"{num(p[0])},{num(p[1])}" for p in pts)
        if k == "polygon":
            return (f'<polygon points="{ptxt}" fill="{paint(el.value_at("fill", t))}" '
                    f'stroke="{paint(el.value_at("stroke", t))}" '
                    f'stroke-width="{num(g("strokeWidth"))}"/>')
        dash = el.value_at("dash", t)
        dashattr = ""
        if dash:
            vals = dash if isinstance(dash, list) else [dash]
            dashattr = ' stroke-dasharray="' + ",".join(num(x) for x in vals) + '"'
        return (f'<polyline points="{ptxt}" fill="none" '
                f'stroke="{paint(el.value_at("stroke", t))}" '
                f'stroke-width="{num(g("strokeWidth", 4))}" '
                f'stroke-linecap="{esc(el.value_at("linecap", t) or "round")}" '
                f'stroke-linejoin="round"{dashattr}/>')
    if k == "path":
        return (f'<path d="{esc(el.value_at("d", t) or "")}" '
                f'fill="{paint(el.value_at("fill", t))}" '
                f'stroke="{paint(el.value_at("stroke", t))}" '
                f'stroke-width="{num(g("strokeWidth", 4))}" '
                f'stroke-linecap="{esc(el.value_at("linecap", t) or "round")}" '
                f'stroke-linejoin="{esc(el.value_at("linejoin", t) or "round")}"/>')
    if k == "image":
        radius = g("radius")
        clip = ""
        if radius > 0:
            cid = uid("clip")
            defs.append(
                f'<clipPath id="{cid}"><rect x="{num(g("x"))}" y="{num(g("y"))}" '
                f'width="{num(g("w", 200))}" height="{num(g("h", 200))}" rx="{num(radius)}"/></clipPath>')
            clip = f' clip-path="url(#{cid})"'
        return (f'<image x="{num(g("x"))}" y="{num(g("y"))}" width="{num(g("w", 200))}" '
                f'height="{num(g("h", 200))}" '
                f'preserveAspectRatio="{esc(el.value_at("fit", t) or "xMidYMid meet")}" '
                f'href="{esc(el.value_at("href", t) or "")}"{clip}/>')
    if k == "group":
        inner = "".join(render_element(c, t, animated, dur) for c in el.children)
        return f'<g transform="translate({num(g("x"))} {num(g("y"))})">{inner}</g>'
    return None


# ---------------------------------------------------------------------------
# render scene
# ---------------------------------------------------------------------------
def render_at(scene: Scene, t: float, defs_extra: list[str] | None = None) -> str:
    grads = collect_gradients(scene.elements)
    if isinstance(scene.bg, Gradient) and scene.bg not in grads:
        grads.insert(0, scene.bg)
    defs: list[str] = [gradient_def(g, scene) for g in grads]
    body_parts = []
    for el in scene.elements:
        sub_defs: list[str] = []
        piece = render_element(el, t, False, 1.0)
        if piece:
            body_parts.append(piece)
    # filter & clip ada di dalam string hasil (sebelum <g>), jadi taruh di defs
    body = "".join(body_parts)
    # pisahkan elemen <filter>/<clipPath> hasil render ke dalam <defs>
    # cara sederhana: biarkan inline (SVG mengizinkan def di mana saja)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{num(scene.width)}" height="{num(scene.height)}" '
        f'viewBox="0 0 {num(scene.width)} {num(scene.height)}">'
        f'<defs>{"".join(defs)}</defs>'
        f'<rect x="0" y="0" width="{num(scene.width)}" height="{num(scene.height)}" '
        f'fill="{paint(scene.bg)}"/>'
        f'{body}</svg>'
    )


def render_scene(scene: Scene, t: float | None = None) -> str:
    return render_at(scene, scene.duration if t is None else float(t))


# ---------------------------------------------------------------------------
# SVG beranimasi (CSS keyframes, main otomatis di browser)
# ---------------------------------------------------------------------------
def _kf_selector(key: str) -> list[str]:
    return key.split(",")


def render_animated(scene: Scene, loop: bool = True) -> str:
    """SVG dengan animasi CSS; bisa dibuka di browser dan langsung bergerak."""
    duration = max(0.001, scene.duration)
    grads = collect_gradients(scene.elements)
    css: list[str] = []
    defs: list[str] = [gradient_def(g, scene) for g in grads]
    pieces: list[str] = []

    def walk(el: Element, parent_tf: str, depth: int = 0):
        label = f"e{len(pieces)}"
        inner_defs: list[str] = []
        import copy as _copy
        base_el = _copy.copy(el)
        base_el.attrs = dict(el.attrs)
        base_el.kf = {}
        base_el.children = el.children
        body = _element_body(base_el, 0.0, True, duration, inner_defs)
        defs.extend(inner_defs)
        style, sdefs = style_for(base_el, 0.0)
        defs.append(sdefs)
        if body is None:
            return
        if el.children:
            # anak punya keyframe sendiri: render lewat jalur beranimasi
            child_svgs = [render_element(c, 0.0, False, duration) for c in el.children]
            body = body.replace("</g>", "".join(child_svgs) + "</g>") if body.endswith("</g>") else body
        base_tf = transform_for(base_el, 0.0)
        if base_tf:
            body = f'<g transform="{base_tf}">{body}</g>'
        # animasi properti (untuk text/reveal dsb. perlu render ulang per frame:
        # kita pakai pendekatan transform + opacity + warna via CSS var)
        decls = _css_decls(el, duration, loop, label)
        if decls:
            css.append(decls)
            cls = f' class="{label}_cls"'
        else:
            cls = ""
        pieces.append(f'<g{cls}{(" " + style) if style else ""}>{body}</g>')

    for el in scene.elements:
        walk(el, "", 0)

    style_block = f"<style>{''.join(css)}</style>" if css else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{num(scene.width)}" height="{num(scene.height)}" '
        f'viewBox="0 0 {num(scene.width)} {num(scene.height)}">'
        f'{style_block}<defs>{"".join(defs)}</defs>'
        f'<rect x="0" y="0" width="{num(scene.width)}" height="{num(scene.height)}" '
        f'fill="{paint(scene.bg)}"/>{"".join(pieces)}</svg>'
    )


def _css_decls(el: Element, duration: float, loop: bool, label: str) -> str:
    """Bangun @keyframes CSS untuk properti yang dianimasikan."""
    animatable = {
        "opacity": "opacity",
        "rotate": None, "scale": None, "x": None, "y": None,
    }
    keys = [k for k in el.kf if k in ("opacity", "rotate", "scale", "x", "y", "fill", "glow")]
    if not keys:
        return ""
    keyframes: dict[str, list[tuple[float, str]]] = {}
    for key in keys:
        frames = sorted(el.kf[key], key=lambda f: f.t)
        seq = []
        # nilai awal
        start_val = el.attrs.get(key, 0 if key != "opacity" else 1)
        seq.append((0.0, start_val))
        for f in frames:
            seq.append((f.t, f.value))
        keyframes[key] = [(t, v) for t, v in seq]
    total = max(duration, 1e-6)
    blocks: list[str] = []
    # transform: x,y,rotate,scale digabung
    tf_keys = [k for k in ("x", "y", "rotate", "scale") if k in keyframes]
    step = 0.02
    times = sorted({0.0, total} | {t for k in keyframes for t, _ in keyframes[k]})
    sampled = []
    n_steps = max(2, int(total / step))
    for i in range(n_steps + 1):
        sampled.append(total * i / n_steps)
    times = sorted(set(times) | set(sampled))
    if tf_keys:
        ax, ay = anchor_of(el, 0.0)
        rows = []
        for t in times:
            pct = (t / total) * 100
            x = float(el.value_at("x", t) or 0)
            y = float(el.value_at("y", t) or 0)
            rot = float(el.value_at("rotate", t) or 0)
            sc = float(el.value_at("scale", t) or 1)
            rows.append(
                f"{pct:.3f}%{{transform:translate({x:.2f}px,{y:.2f}px) "
                f"rotate({rot:.2f}deg) scale({sc:.3f});}}"
            )
        blocks.append(f"@keyframes {label}_tf{{{''.join(rows)}}}")
    if "opacity" in keyframes:
        rows = []
        for t in times:
            pct = (t / total) * 100
            op = float(el.value_at("opacity", t) or 0)
            rows.append(f"{pct:.3f}%{{opacity:{max(0.0, min(1.0, op)):.3f};}}")
        blocks.append(f"@keyframes {label}_op{{{''.join(rows)}}}")
    anims = []
    it = "infinite" if loop else "1"
    if tf_keys:
        anims.append(f"{label}_tf {total:.3f}s linear {it} both")
    if "opacity" in keyframes:
        anims.append(f"{label}_op {total:.3f}s linear {it} both")
    if not anims:
        return ""
    css = "".join(blocks)
    sel = f".{label}_cls"
    css += f"{sel}{{animation:{', '.join(anims)};transform-origin:0 0;}}"
    return css


def animate_only_opacity(el: Element) -> bool:
    return True


# ---------------------------------------------------------------------------
# berkas
# ---------------------------------------------------------------------------
def save_svg(text: str, path: str) -> str:
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as exc:
        raise RenderError(f"gagal menulis SVG ke {path}: {exc}") from None
    return path
