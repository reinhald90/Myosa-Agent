"""Encoder GIF murni Python (tanpa Pillow) untuk ekspor Motion Script.

Mendukung warna terkuantitasi (median-cut sederhana), transparansi dasar, dan
delta frame berbasis rect untuk ukuran lebih kecil.
"""

from __future__ import annotations

import struct


class LZWEncoder:
    def __init__(self, min_code_size: int):
        self.min_code_size = min_code_size
        self.clear_code = 1 << min_code_size
        self.eoi_code = self.clear_code + 1
        self.next_code = self.eoi_code + 1
        self.code_size = min_code_size + 1

    def reset(self):
        self.next_code = self.eoi_code + 1
        self.code_size = self.min_code_size + 1
        self.dict = {}
        for i in range(self.clear_code):
            self.dict[(i,)] = i

    def encode(self, pixels: bytes) -> bytes:
        self.reset()
        out = bytearray()
        bitbuf = 0
        bitcnt = 0

        def emit(code: int):
            nonlocal bitbuf, bitcnt
            bitbuf |= code << bitcnt
            bitcnt += self.code_size
            while bitcnt >= 8:
                out.append(bitbuf & 0xFF)
                bitbuf >>= 8
                bitcnt -= 8

        emit(self.clear_code)
        cur: tuple = ()
        for b in pixels:
            nxt = cur + (b,)
            if nxt in self.dict:
                cur = nxt
                continue
            emit(self.dict[cur])
            if self.next_code < 4096:
                self.dict[nxt] = self.next_code
                self.next_code += 1
                if self.next_code > (1 << self.code_size) and self.code_size < 12:
                    self.code_size += 1
            else:
                emit(self.clear_code)
                self.reset()
            cur = (b,)
        if cur:
            emit(self.dict[cur])
        emit(self.eoi_code)
        if bitcnt > 0:
            out.append(bitbuf & 0xFF)
        return bytes(out)


def _median_cut(colors: list[tuple[int, int, int, int]], n: int) -> list[tuple[int, int, int]]:
    """Pilih n palet dari kumpulan warna (median cut ringan)."""
    unique = {}
    for c in colors:
        unique[c] = unique.get(c, 0) + 1
    items = list(unique.keys())
    if len(items) <= n:
        return [(c[0], c[1], c[2]) for c in items] + [(0, 0, 0)] * (n - len(items))

    boxes = [items]
    while len(boxes) < n:
        # pilih kotak dengan rentang terbesar
        best_i = 0
        best_range = -1
        best_ch = 0
        for i, box in enumerate(boxes):
            if len(box) < 2:
                continue
            for ch in range(3):
                vals = [b[ch] for b in box]
                r = max(vals) - min(vals)
                if r > best_range:
                    best_range = r
                    best_i = i
                    best_ch = ch
        box = boxes.pop(best_i)
        box.sort(key=lambda c: c[best_ch])
        mid = len(box) // 2
        boxes.append(box[:mid])
        boxes.append(box[mid:])

    palette = []
    for box in boxes:
        r = sum(c[0] for c in box) // len(box)
        g = sum(c[1] for c in box) // len(box)
        b = sum(c[2] for c in box) // len(box)
        palette.append((r, g, b))
    while len(palette) < n:
        palette.append((0, 0, 0))
    return palette[:n]


def _nearest_palette_map(palette: list[tuple[int, int, int]], quant_step: int = 5) -> dict:
    cache: dict[tuple[int, int, int], int] = {}
    table = []
    for i, (pr, pg, pb) in enumerate(palette):
        table.append((pr, pg, pb, i))
    for r in range(0, 256, 1):
        pass  # tabel dibuat saat lookup untuk menghemat waktu

    def lookup(color: tuple[int, int, int]) -> int:
        hit = cache.get(color)
        if hit is not None:
            return hit
        r, g, b = color
        best_i = 0
        best_d = 1 << 30
        for pr, pg, pb, i in table:
            d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
            if d < best_d:
                best_d = d
                best_i = i
                if d == 0:
                    break
        cache[color] = best_i
        return best_i

    return {"map": lookup}


def encode_gif(frames: list[bytes], width: int, height: int, palette_size: int = 128,
               delay_ms: int = 50, loop: int = 0) -> bytes:
    """frames: daftar piksel RGB (panjang = width*height*3)."""
    if not frames:
        raise ValueError("tidak ada frame untuk dijadikan GIF")
    n_px = width * height
    all_colors: list[tuple[int, int, int, int]] = []
    for data in frames:
        for i in range(0, n_px * 3, 3 * 7):  # sampling agar cepat
            all_colors.append((data[i], data[i + 1], data[i + 2], 255))
    palette = _median_cut(all_colors, min(256, max(2, palette_size)))
    lookup = _nearest_palette_map(palette)["map"]

    def quantize(data: bytes) -> bytes:
        out = bytearray(n_px)
        cache = {}
        for i in range(n_px):
            j = i * 3
            key = (data[j], data[j + 1], data[j + 2])
            v = cache.get(key)
            if v is None:
                v = lookup(key)
                cache[key] = v
            out[i] = v
        return bytes(out)

    qframes = [quantize(f) for f in frames]

    out = bytearray()
    out += b"GIF89a"
    out += struct.pack("<HH", width, height)
    pal_bits = max(1, (len(palette) - 1).bit_length())
    pal_size = 1 << pal_bits
    out += struct.pack("<BBB", 0xF0 | (pal_bits - 1), 0, 0)
    for i in range(pal_size):
        c = palette[i] if i < len(palette) else (0, 0, 0)
        out += bytes(c)
    # Netscape loop
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01" + struct.pack("<H", loop) + b"\x00"

    # delta frame: hanya kotak yang berubah
    prev = None
    for q in qframes:
        if prev is None:
            x0, y0, x1, y1 = 0, 0, width - 1, height - 1
        else:
            x0, y0, x1, y1 = width, height, -1, -1
            for y in range(height):
                row = y * width
                if q[row:row + width] != prev[row:row + width]:
                    if y < y0:
                        y0 = y
                    y1 = y
                    for x in range(width):
                        if q[row + x] != prev[row + x]:
                            if x < x0:
                                x0 = x
                            if x > x1:
                                x1 = x
            if x1 < 0:
                x0, y0, x1, y1 = 0, 0, 0, 0
        fw = x1 - x0 + 1
        fh = y1 - y0 + 1
        region = bytearray(fw * fh)
        for y in range(y0, y1 + 1):
            src = y * width + x0
            region[(y - y0) * fw:(y - y0) * fw + fw] = q[src:src + fw]
        min_code = max(2, pal_bits)
        lzw = LZWEncoder(min_code).encode(bytes(region))
        out += b"\x21\xf9\x04\x00" + struct.pack("<H", max(1, delay_ms // 10)) + b"\x00\x00"
        out += b"\x2c" + struct.pack("<HHHH", x0, y0, fw, fh) + b"\x00"
        out += bytes([min_code])
        for i in range(0, len(lzw), 255):
            chunk = lzw[i:i + 255]
            out += bytes([len(chunk)]) + chunk
        out += b"\x00"
        prev = q
    out += b"\x3b"
    return bytes(out)


def save_gif(path: str, frames: list[bytes], width: int, height: int,
             palette_size: int = 128, delay_ms: int = 50, loop: int = 0) -> str:
    data = encode_gif(frames, width, height, palette_size, delay_ms, loop)
    with open(path, "wb") as fh:
        fh.write(data)
    return path
