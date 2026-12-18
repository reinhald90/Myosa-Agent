"""Pencocokan pola (pattern matching) dan enum untuk Motion Script v1.1.

Modul ini berdiri sendiri: ia hanya bergantung pada `ast_nodes` dan `values`
sehingga mudah diuji tanpa menjalankan interpreter penuh.
"""

from __future__ import annotations

from . import ast_nodes as A
from .errors import RuntimeMotionError, TypeErrorMotion

WILDCARD = "_"


class EnumValue:
    """Satu nilai varian enum: `Warna.Merah` atau `Bentuk.Segi(3)`."""

    __slots__ = ("enum", "variant", "fields", "data")

    def __init__(self, enum: str, variant: str, fields: list[str], data: list):
        self.enum = enum
        self.variant = variant
        self.fields = fields
        self.data = data

    @property
    def hash(self):
        return (self.enum, self.variant, tuple(self.data))

    def __eq__(self, other):
        if not isinstance(other, EnumValue):
            return NotImplemented
        return self.hash == other.hash

    def __hash__(self):
        return hash(self.hash)

    def __repr__(self):
        return f"<{self.enum}.{self.variant}>"


class VariantBuilder:
    """Varian enum yang punya field: `Bentuk.Segi(4)`."""

    __slots__ = ("enum", "variant", "fields")

    def __init__(self, enum: str, variant: str, fields: list[str]):
        self.enum = enum
        self.variant = variant
        self.fields = fields

    def __call__(self, *args, **kwargs):
        data: list = []
        for i, fname in enumerate(self.fields):
            if fname in kwargs:
                data.append(kwargs[fname])
            elif i < len(args):
                data.append(args[i])
            else:
                data.append(None)
        if len(args) > len(self.fields):
            raise RuntimeMotionError(
                f"{self.enum}.{self.variant} hanya punya {len(self.fields)} field, "
                f"tetapi diberi {len(args)} argumen")
        return EnumValue(self.enum, self.variant, list(self.fields), data)

    def __repr__(self):
        return f"<{self.enum}.{self.variant}/({' ,'.join(self.fields)})>"


class EnumType:
    """Tipe enum: menghasilkan EnumValue saat variannya diakses."""

    __slots__ = ("name", "variants")

    def __init__(self, name: str, variants: dict[str, tuple[list[str], object]]):
        self.name = name
        self.variants = variants

    def get(self, variant: str):
        if variant not in self.variants:
            tersedia = ", ".join(self.variants) or "(kosong)"
            raise RuntimeMotionError(
                f"enum {self.name} tidak punya varian '{variant}' (tersedia: {tersedia})")
        fields, _value = self.variants[variant]
        if fields:
            return VariantBuilder(self.name, variant, list(fields))
        return EnumValue(self.name, variant, [], [])

    def __repr__(self):
        return f"<enum {self.name}>"


# ---------------------------------------------------------------------------
# Klasifikasi tipe untuk pola tipe
# ---------------------------------------------------------------------------
def classify(value) -> str:
    """Nama tipe ramah-bahasa untuk sebuah nilai."""
    if value is None:
        return "kosong"
    if isinstance(value, bool):
        return "logika"
    if isinstance(value, (int, float)):
        return "angka"
    if isinstance(value, str):
        return "teks"
    if isinstance(value, list):
        return "daftar"
    if isinstance(value, dict):
        return "objek"
    if isinstance(value, EnumValue):
        return "enum"
    if callable(value) or hasattr(value, "__call__"):
        return "fungsi"
    return "objek"


def _num(value):
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _same(a, b) -> bool:
    """Perbandingan literal yang aman untuk bool vs angka."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return na == nb
    return a == b


# ---------------------------------------------------------------------------
# Inti: coba cocokkan pola dengan nilai
# ---------------------------------------------------------------------------
def match_pattern(pat: A.Node, value, binds: dict) -> bool:
    """Kembalikan True bila `value` cocok dengan `pat`.

    Nama yang terikat ditulis ke `binds`. Binding bersifat sementara: pemanggil
    sebaiknya memberi dict baru tiap percobaan agar tidak bocor antar-cabang.
    """
    # -- wildcard ---------------------------------------------------------
    if isinstance(pat, A.PatWild):
        return True

    # -- binding nama -----------------------------------------------------
    if isinstance(pat, A.PatBind):
        if pat.name == WILDCARD:
            return True
        binds[pat.name] = value
        return True

    # -- literal ----------------------------------------------------------
    if isinstance(pat, A.PatLiteral):
        return _same(pat.value, value)

    # -- tipe -------------------------------------------------------------
    if isinstance(pat, A.PatType):
        want = pat.type_name
        if want == "enum":
            return isinstance(value, EnumValue)
        if want == "objek" and isinstance(value, EnumValue):
            return False
        return classify(value) == want

    # -- rentang inklusif -------------------------------------------------
    if isinstance(pat, A.PatRange):
        n = _num(value)
        if n is None:
            return False
        lo = _num(getattr(pat.start, "value", pat.start))
        hi = _num(getattr(pat.end, "value", pat.end))
        if lo is None or hi is None:
            return False
        if lo > hi:
            lo, hi = hi, lo
        return lo <= n <= hi

    # -- atau -------------------------------------------------------------
    if isinstance(pat, A.PatOr):
        for option in pat.options:
            trial: dict = {}
            if match_pattern(option, value, trial):
                binds.update(trial)
                return True
        return False

    # -- enum -------------------------------------------------------------
    if isinstance(pat, A.PatEnum):
        if not isinstance(value, EnumValue):
            return False
        if value.enum != pat.enum_name or value.variant != pat.variant:
            return False
        return _match_sequence(pat.patterns, value.data, binds)

    # -- daftar -----------------------------------------------------------
    if isinstance(pat, A.PatList):
        if not isinstance(value, (list, str)):
            return False
        seq = list(value)
        return _match_list(pat, seq, binds)

    # -- objek ------------------------------------------------------------
    if isinstance(pat, A.PatObject):
        if isinstance(value, EnumValue):
            return False
        if not isinstance(value, dict):
            return False
        for key, sub in zip(pat.keys, pat.patterns):
            if key not in value:
                return False
            trial: dict = {}
            if not match_pattern(sub, value[key], trial):
                return False
            binds.update(trial)
        if pat.rest and pat.rest != WILDCARD:
            sisa = {k: v for k, v in value.items() if k not in pat.keys}
            binds[pat.rest] = sisa
        return True

    raise TypeErrorMotion(f"pola {type(pat).__name__} belum didukung runtime")


def _match_sequence(pats: list[A.Node], values: list, binds: dict) -> bool:
    if len(pats) != len(values):
        return False
    for sub, val in zip(pats, values):
        trial: dict = {}
        if not match_pattern(sub, val, trial):
            return False
        binds.update(trial)
    return True


def _match_list(pat: A.PatList, seq: list, binds: dict) -> bool:
    n_items = len(pat.items)
    has_rest = pat.rest is not None

    if not has_rest:
        if len(seq) != n_items:
            return False
        for sub, val in zip(pat.items, seq):
            trial: dict = {}
            if not match_pattern(sub, val, trial):
                return False
            binds.update(trial)
        return True

    if pat.rest_mid and n_items >= 2:
        # bentuk [awal, ..tengah, akhir]
        head_count = 1
        tail_count = n_items - 1
        if len(seq) < head_count + tail_count:
            return False
        head = seq[:head_count]
        tail = seq[len(seq) - tail_count:]
        middle = seq[head_count:len(seq) - tail_count]
        pairs = list(zip(pat.items[:head_count], head)) + \
            list(zip(pat.items[head_count:], tail))
        for sub, val in pairs:
            trial: dict = {}
            if not match_pattern(sub, val, trial):
                return False
            binds.update(trial)
        if isinstance(pat.rest, A.PatBind):
            binds[pat.rest.name] = middle
        elif isinstance(pat.rest, A.PatList):
            if not _match_list(pat.rest, middle, binds):
                return False
        return True

    # bentuk [a, b, ..sisa]
    if len(seq) < n_items:
        return False
    for sub, val in zip(pat.items, seq[:n_items]):
        trial: dict = {}
        if not match_pattern(sub, val, trial):
            return False
        binds.update(trial)
    sisa = seq[n_items:]
    if isinstance(pat.rest, A.PatBind):
        binds[pat.rest.name] = sisa
    elif isinstance(pat.rest, A.PatList):
        if not _match_list(pat.rest, sisa, binds):
            return False
    return True


def exhaustive_warning(arms) -> str | None:
    """Beri peringatan bila match tidak punya cabang wildcard/binding penuh."""
    for arm in arms:
        pat = arm.pattern
        if isinstance(pat, (A.PatWild, A.PatBind)) and arm.guard is None:
            return None
    return "match tanpa cabang wildcard '_' bisa gagal cocok saat runtime"
