"""API objek Motion: metode untuk elemen (animasi), daftar, teks, adegan."""

from __future__ import annotations

import math

from .errors import RuntimeMotionError, TypeErrorMotion
from .scene import Element, Scene, parse_color
from .values import BoundMethod, EASINGS, MotionFunction, fmt, is_number, truthy


def _advance_time(obj: Element, last_end: float):
    """Perbarui durasi adegan tanpa memajukan jam global.

    Animasi bersifat berurutan PER ELEMEN (lewat rantai waktu elemen) dan
    paralel antar elemen. Untuk jeda global pakai tunggu(detik).
    """
    obj.scene.extend(max(last_end, obj.scene.time))
    return obj


def _anim_props(obj: Element, props, dur=1.0, ease="linear", delay=0.0):
    if isinstance(props, dict):
        for key, val in props.items():
            key = map_pos(obj, ALIAS_PROP.get(key, key))
            obj.animate(key, val, float(dur), ease, float(delay))
        return obj
    raise TypeErrorMotion("animasi pertama harus objek {x: .., y: ..}")


def pos_props(obj: Element) -> tuple[str, str]:
    """Nama properti posisi yang tepat untuk tiap bentuk."""
    if obj.kind == "circle":
        return "cx", "cy"
    if obj.kind == "line":
        return "x1", "y1"
    return "x", "y"


def map_pos(obj: Element, key: str) -> str:
    """Terjemahkan alias posisi global (x/y) ke properti bentuk yang benar."""
    if key == "x":
        return pos_props(obj)[0]
    if key == "y":
        return pos_props(obj)[1]
    return key


ALIAS_PROP = {
    "posisi": "pos", "rotasi": "rotate", "skala": "scale", "transparan": "opacity",
    "ukuran": "size", "warna": "fill", "isi": "fill", "garis": "stroke",
    "tebal": "strokeWidth", "sudut": "rx", "putar": "rotate",
}


# ---------------------------------------------------------------------------
# Metode elemen
# ---------------------------------------------------------------------------
def e_animasi(obj: Element, props=None, dur=1.0, ease="linear", delay=0.0):
    if not isinstance(props, dict):
        raise TypeErrorMotion("animasi(objek, durasi, ease) — argumen pertama harus objek")
    mapped = {map_pos(obj, ALIAS_PROP.get(k, k)): v for k, v in props.items()}
    obj.animate_many(mapped, float(dur), str(ease), float(delay))
    return _advance_time(obj, obj.end_time())


def e_gerak(obj: Element, x=None, y=None, dur=1.0, ease="easeOut"):
    px, py = pos_props(obj)
    props = {}
    if x is not None:
        props[px] = float(x)
    if y is not None:
        props[py] = float(y)
    if props:
        obj.animate_many(props, float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_pindah(obj: Element, x=0, y=0, dur=1.0, ease="easeInOut"):
    px, py = pos_props(obj)
    obj.animate_many({px: float(x), py: float(y)}, float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_pudar(obj: Element, alpha=0.0, dur=1.0, ease="linear"):
    obj.animate("opacity", float(alpha), float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_muncul(obj: Element, dur=0.5, ease="easeOut"):
    obj.animate("opacity", 1.0, float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_hilang(obj: Element, dur=0.5, ease="easeIn"):
    obj.animate("opacity", 0.0, float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_besar(obj: Element, scale=1.0, dur=0.5, ease="easeOutBack"):
    obj.animate("scale", float(scale), float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_putar(obj: Element, deg=360, dur=1.0, ease="linear"):
    obj.animate("rotate", float(deg), float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_warna(obj: Element, prop="fill", warna=None, dur=0.5, ease="linear"):
    if warna is None:
        warna, prop = prop, "fill"
    key = ALIAS_PROP.get(str(prop), str(prop))
    obj.animate(key, parse_color(warna), float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_geser(obj: Element, dx=0, dy=0, dur=1.0, ease="easeInOut"):
    px, py = pos_props(obj)
    obj.animate(px, float(obj.base(px, 0) or 0) + float(dx), float(dur), str(ease))
    obj.animate(py, float(obj.base(py, 0) or 0) + float(dy), float(dur), str(ease))
    return _advance_time(obj, obj.end_time())


def e_tambah(obj: Element, child=None):
    if child is None or not isinstance(child, Element):
        raise TypeErrorMotion("tambah(elemen) butuh elemen")
    obj.add_child(child)
    if child.parent is None:
        child.parent = obj
    obj.scene.extend(child.end_time())
    return child


def e_hapus(obj: Element):
    scene = obj.scene
    if obj in scene.elements:
        scene.elements.remove(obj)
    if obj.parent is not None and obj in obj.parent.children:
        obj.parent.children.remove(obj)
    return None


def e_titik(obj: Element):
    px, py = pos_props(obj)
    return [float(obj.current(px) or 0), float(obj.current(py) or 0)]


def e_salin(obj: Element):
    import copy
    cloned = copy.deepcopy(obj)
    cloned.scene = obj.scene
    return cloned


def e_kunci(obj: Element, prop=None, nilai=None):
    if prop is None:
        raise TypeErrorMotion("kunci(properti, nilai)")
    obj.kf.pop(ALIAS_PROP.get(str(prop), str(prop)), None)
    obj.attrs[ALIAS_PROP.get(str(prop), str(prop))] = nilai
    return obj


def e_pantul(obj: Element, dur=0.6, kali=3, tinggi=40):
    """Efek memantul: naik-turun dengan easing bounce."""
    _, py = pos_props(obj)
    base_y = float(obj.base(py, 0) or 0)
    for i in range(int(kali)):
        obj.animate(py, base_y - float(tinggi), float(dur) / 2, "easeOut")
        obj.animate(py, base_y, float(dur) / 2, "easeOutBounce")
    return _advance_time(obj, obj.end_time())


def e_denyut(obj: Element, dur=0.8, kali=3, skala=1.15):
    base = float(obj.base("scale", 1.0) or 1.0)
    for _ in range(int(kali)):
        obj.animate("scale", base * float(skala), float(dur) / 2, "easeOut")
        obj.animate("scale", base, float(dur) / 2, "easeIn")
    return _advance_time(obj, obj.end_time())


def e_getir(obj: Element, jarak=6, dur=0.4):
    px, _ = pos_props(obj)
    base_x = float(obj.base(px, 0) or 0)
    steps = 8
    for i in range(steps):
        off = float(jarak) * (1 if i % 2 == 0 else -1) * (1 - i / steps)
        obj.animate(px, base_x + off, float(dur) / steps, "linear")
    obj.animate(px, base_x, float(dur) / steps, "linear")
    return _advance_time(obj, obj.end_time())


def e_cahaya(obj: Element, radius=18, warna="#a5f3fc", dur=1.0):
    obj.attrs["glow"] = float(radius)
    obj.attrs["glowColor"] = parse_color(warna)
    if dur:
        obj.animate("glow", float(radius) * 1.6, float(dur) / 2, "easeInOut")
        obj.animate("glow", float(radius), float(dur) / 2, "easeInOut")
    return _advance_time(obj, obj.end_time())


def e_tulis_ulang(obj: Element, teks=None, cps=30, gerak=0.04):
    """Efek mesin tik: teks muncul huruf per huruf."""
    full = fmt(obj.base("text", "")) if teks is None else fmt(teks)
    obj.attrs["text"] = full
    obj.animate("reveal", 0.0, 0.0)
    if not full:
        return obj
    dur = max(0.2, len(full) / max(1.0, float(cps)))
    obj.animate("reveal", 1.0, float(dur), "linear")
    # biarkan kursor berkedip
    if gerak:
        obj.attrs["caret"] = True
    return _advance_time(obj, obj.end_time())


def e_tunda(obj: Element, detik=0.5):
    """Tunda elemen ini saja (efek stagger), tanpa memajukan jam adegan."""
    obj.meta["delay"] = float(obj.meta.get("delay", 0.0)) + max(0.0, float(detik))
    return obj


def e_pusat(obj: Element):
    return [float(obj.base("x", 0) or 0), float(obj.base("y", 0) or 0)]


ELEMENT_METHODS = {
    "animasi": e_animasi, "animate": e_animasi,
    "gerak": e_gerak, "pindah": e_pindah, "geser": e_geser,
    "pudar": e_pudar, "muncul": e_muncul, "hilang": e_hilang,
    "besar": e_besar, "putar": e_putar, "warna": e_warna,
    "tambah": e_tambah, "hapus": e_hapus, "salin": e_salin,
    "titik": e_titik, "kunci": e_kunci, "pantul": e_pantul,
    "denyut": e_denyut, "getir": e_getir, "cahaya": e_cahaya,
    "tulis_ulang": e_tulis_ulang, "tunda": e_tunda, "pusat": e_pusat,
    # alias
    "move": e_gerak, "fade": e_pudar, "show": e_muncul, "hide": e_hilang,
    "scale": e_besar, "rotate": e_putar, "remove": e_hapus, "clone": e_salin,
}

ELEMENT_PROPS = {
    "x", "y", "cx", "cy", "r", "w", "h", "rx", "opacity", "scale", "rotate",
    "fill", "stroke", "strokeWidth", "text", "fontSize", "fontWeight", "anchor",
    "x1", "y1", "x2", "y2", "points", "d", "href", "glow", "blur", "sudut",
}

ELEMENT_ALIAS = {
    "isi": "fill", "garis": "stroke", "tebal": "strokeWidth", "putar": "rotate",
    "transparan": "opacity", "skala": "scale", "ukuran": "fontSize",
}


# ---------------------------------------------------------------------------
# Metode daftar & teks
# ---------------------------------------------------------------------------
def l_tambah(lst: list, item=None):
    if item is None:
        raise TypeErrorMotion("tambah(nilai) butuh satu nilai")
    lst.append(item)
    return lst


def l_buang(lst: list, item=None):
    if item in lst:
        lst.remove(item)
    return lst


def l_urut(lst: list, kunci=None):
    if kunci is None:
        try:
            lst.sort()
        except TypeError:
            lst.sort(key=lambda x: fmt(x))
    else:
        lst.sort(key=kunci)
    return lst


def l_balik(lst: list):
    lst.reverse()
    return lst


def l_potong(lst: list, a=0, b=None):
    if b is None:
        return lst[int(a):]
    return lst[int(a):int(b)]


def l_gabung(lst: list, pemisah=""):
    return str(pemisah).join(fmt(x) for x in lst)


def l_jumlah(lst: list):
    total = 0.0
    for x in lst:
        if not is_number(x):
            raise TypeErrorMotion("jumlah() hanya untuk daftar angka")
        total += float(x)
    return total


def l_rata(lst: list):
    if not lst:
        return 0.0
    return l_jumlah(lst) / len(lst)


def l_maks(lst: list):
    if not lst:
        raise RuntimeMotionError("maks() butuh daftar tidak kosong")
    return max(lst, key=lambda x: float(x) if is_number(x) else 0)


def l_min(lst: list):
    if not lst:
        raise RuntimeMotionError("min() butuh daftar tidak kosong")
    return min(lst, key=lambda x: float(x) if is_number(x) else 0)


def l_urut_naik(lst: list):
    return l_urut(list(lst))


def l_punya(lst: list, item=None):
    return item in lst


def l_indeks(lst: list, item=None):
    try:
        return float(lst.index(item))
    except ValueError:
        return -1.0


def l_peta(lst: list, fn=None):
    return [fn(x, float(i)) for i, x in enumerate(lst)]


def l_saring(lst: list, fn=None):
    return [x for i, x in enumerate(lst) if truthy(fn(x, float(i)))]


def l_setiap(lst: list, fn=None):
    for i, x in enumerate(lst):
        fn(x, float(i))
    return None


def l_ulang(lst: list, n=1):
    return lst * int(n)


def l_ambil(lst: list, i=0):
    try:
        return lst[int(i)]
    except IndexError:
        raise RuntimeMotionError(f"indeks {int(i)} di luar daftar (panjang {len(lst)})") from None


def l_taruh(lst: list, i=0, nilai=None):
    idx = int(i)
    if idx < 0:
        idx += len(lst)
    while len(lst) <= idx:
        lst.append(None)
    lst[idx] = nilai
    return lst


def l_salin_daftar(lst: list):
    return list(lst)


LIST_METHODS = {
    "tambah": l_tambah, "push": l_tambah, "buang": l_buang, "urut": l_urut,
    "sort": l_urut, "balik": l_balik, "reverse": l_balik, "potong": l_potong,
    "slice": l_potong, "gabung": l_gabung, "join": l_gabung, "jumlah": l_jumlah,
    "sum": l_jumlah, "rata": l_rata, "maks": l_maks, "min": l_min,
    "punya": l_punya, "includes": l_punya, "indeks": l_indeks, "indexOf": l_indeks,
    "peta": l_peta, "map": l_peta, "saring": l_saring, "filter": l_saring,
    "setiap": l_setiap, "forEach": l_setiap, "ulang": l_ulang,
    "ambil": l_ambil, "get": l_ambil, "taruh": l_taruh, "set": l_taruh,
    "salin": l_salin_daftar, "copy": l_salin_daftar,
}

TEXT_METHODS = {
    "besar": lambda s: s.upper(),
    "kecil": lambda s: s.lower(),
    "upper": lambda s: s.upper(),
    "lower": lambda s: s.lower(),
    "potong": lambda s, a=0, b=None: s[int(a):] if b is None else s[int(a):int(b)],
    "ganti": lambda s, a="", b="": s.replace(str(a), str(b)),
    "replace": lambda s, a="", b="": s.replace(str(a), str(b)),
    "pisah": lambda s, sep=" ": s.split(str(sep)),
    "split": lambda s, sep=" ": s.split(str(sep)),
    "rapikan": lambda s: s.strip(),
    "trim": lambda s: s.strip(),
    "punya": lambda s, sub="": str(sub) in s,
    "awal": lambda s, p="": s.startswith(str(p)),
    "akhir": lambda s, p="": s.endswith(str(p)),
    "ulang": lambda s, n=1: s * int(n),
    "kapital": lambda s: s[:1].upper() + s[1:],
    "hitung": lambda s: float(len(s)),
}


def get_member(obj, name: str):
    """Ambil properti/metode dari nilai apa pun."""
    # --- EnumValue / EnumType (v1.1) ---
    from .patterns import EnumType, EnumValue

    if isinstance(obj, EnumType):
        return obj.get(name)
    if isinstance(obj, EnumValue):
        if name in ("variant", "varian"):
            return obj.variant
        if name in ("enum", "tipe"):
            return obj.enum
        if name in ("data", "nilai_isi"):
            return list(obj.data)
        if name in ("fields", "field"):
            return list(obj.fields)
        if obj.fields and name in obj.fields:
            return obj.data[obj.fields.index(name)]
        raise RuntimeMotionError(
            f"{obj.enum}.{obj.variant} tidak punya properti '{name}'")

    # --- Scene ---
    if isinstance(obj, Scene):
        table = {
            "lebar": lambda: obj.width, "width": lambda: obj.width,
            "tinggi": lambda: obj.height, "height": lambda: obj.height,
            "durasi": lambda: obj.duration, "duration": lambda: obj.duration,
            "waktu": lambda: obj.time, "time": lambda: obj.time,
            "latar": lambda: obj.bg, "bg": lambda: obj.bg,
            "elemen": lambda: obj.elements, "elements": lambda: obj.elements,
            "nama": lambda: obj.name,
        }
        if name in table:
            return table[name]()

    # --- Element ---
    if isinstance(obj, Element):
        if name in ELEMENT_METHODS:
            return BoundMethod(obj, ELEMENT_METHODS[name], name)
        if name == "anak":
            return obj.children
        if name == "id":
            return obj.id
        if name == "jenis":
            return obj.kind
        key = ELEMENT_ALIAS.get(name, name)
        if key in obj.attrs:
            return obj.attrs[key]
        frames = obj.kf.get(key)
        if frames:
            return obj.value_at(key, obj.scene.time)
        if key in ELEMENT_PROPS:
            return obj.base(key)
        raise RuntimeMotionError(f"elemen {obj.kind} tidak punya properti '{name}'")

    # --- daftar ---
    if isinstance(obj, list):
        if name in LIST_METHODS:
            return BoundMethod(obj, LIST_METHODS[name], name)
        if name in ("panjang", "length", "len"):
            return float(len(obj))
        if name in ("kosong", "isEmpty"):
            return len(obj) == 0
        raise RuntimeMotionError(f"daftar tidak punya properti '{name}'")

    # --- teks ---
    if isinstance(obj, str):
        if name in TEXT_METHODS:
            return BoundMethod(obj, TEXT_METHODS[name], name)
        if name in ("panjang", "length", "len"):
            return float(len(obj))
        raise RuntimeMotionError(f"teks tidak punya properti '{name}'")

    # --- modul bawaan ---
    from .modules import Module
    from .values import Instance

    if isinstance(obj, Module):
        try:
            return obj.get(name)
        except KeyError:
            raise RuntimeMotionError(
                f"modul '{obj.name}' tidak punya '{name}'. Isi: {', '.join(sorted(obj.members))}") from None

    if isinstance(obj, Instance):
        if name in obj.methods:
            return BoundMethod(obj, obj.methods[name], name)
        if name in obj.fields:
            return obj.fields[name]
        raise RuntimeMotionError(f"{obj.type_name} tidak punya field '{name}'")

    # --- objek kamus ---
    if isinstance(obj, dict):
        if name in obj:
            return obj[name]
        if name in ("kunci", "keys"):
            return BoundMethod(obj, lambda d: list(d.keys()), name)
        if name in ("nilai", "values"):
            return BoundMethod(obj, lambda d: list(d.values()), name)
        if name in ("punya", "has"):
            return BoundMethod(obj, lambda d, k: k in d, name)
        if name in ("panjang", "length"):
            return float(len(obj))
        return None

    raise TypeErrorMotion(f"tidak bisa membaca '{name}' dari tipe {type(obj).__name__}")
