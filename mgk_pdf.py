#!/usr/bin/env python3
"""
mgk_pdf.py - unduh satu chapter MGKOMIK lalu rakit jadi PDF.

Pakai:
    python mgk_pdf.py <slug-komik> <slug-chapter> [--out nama.pdf]

Contoh:
    python mgk_pdf.py it-starts-with-a-kingpin-account chapter-01 --out kingpin-01.pdf

Situs menyajikan daftar gambar langsung di HTML chapter (statis), jadi tidak
perlu browser. Gambar disimpan sementara, diubah ke JPEG (img2pdf tidak
menerima webp), lalu dirakit jadi satu PDF.
"""
from __future__ import annotations

import argparse
import io
import pathlib
import re
import sys
import time
import urllib.request

import img2pdf
from PIL import Image

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36")
BASE = "https://one.mgkomik.to"
IMG_RE = re.compile(r'https://static\.downloader-app\.eu\.org/WP-manga/data/[^"\'\s\\]+\.(?:webp|jpg|jpeg|png)', re.I)


def ambil_html(url: str, timeout: int = 45) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Referer": BASE + "/",
                                               "Accept-Language": "id-ID,id;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def daftar_gambar(html: str) -> list[str]:
    """Ambil URL gambar unik, urut sesuai nomor file di belakangnya."""
    urls = []
    for u in IMG_RE.findall(html):
        if u not in urls:
            urls.append(u)

    def nomor(u: str) -> int:
        m = re.search(r'/(\d+)\.\w+$', u)
        return int(m.group(1)) if m else 10**6

    return sorted(urls, key=nomor)


def unduh(url: str, cuba: int = 3) -> bytes:
    for i in range(cuba):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Referer": BASE + "/"})
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            if i == cuba - 1:
                raise
            time.sleep(1.5 * (i + 1))
    raise RuntimeError("tak terjangkau")


def ke_jpeg(data: bytes) -> bytes:
    """WebP/PNG -> JPEG RGB (img2pdf hanya mau format yang didukung PDF)."""
    im = Image.open(io.BytesIO(data))
    if im.mode in ("RGBA", "LA", "P"):
        latar = Image.new("RGB", im.size, (255, 255, 255))
        im = im.convert("RGBA")
        latar.paste(im, mask=im.split()[-1])
        im = latar
    else:
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88, optimize=True)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug_komik")
    ap.add_argument("slug_chapter")
    ap.add_argument("--out", default=None)
    ap.add_argument("--maks", type=int, default=0, help="batasi jumlah gambar (0 = semua)")
    a = ap.parse_args()

    url = f"{BASE}/komik/{a.slug_komik}/{a.slug_chapter}/"
    print(f"[1/4] buka {url}", flush=True)
    html = ambil_html(url)
    gambar = daftar_gambar(html)
    if a.maks:
        gambar = gambar[:a.maks]
    if not gambar:
        print("GAGAL: tidak ada URL gambar di halaman.", file=sys.stderr)
        return 2
    print(f"[2/4] {len(gambar)} gambar ditemukan", flush=True)

    keluar = pathlib.Path(a.out or f"{a.slug_komik}-{a.slug_chapter}.pdf")
    if not keluar.is_absolute():
        keluar = pathlib.Path("/root/Myosa-Agent/out") / keluar
    keluar.parent.mkdir(parents=True, exist_ok=True)

    jpegs: list[bytes] = []
    gagal = 0
    for i, u in enumerate(gambar, 1):
        try:
            jpegs.append(ke_jpeg(unduh(u)))
        except Exception as e:  # noqa: BLE001
            gagal += 1
            print(f"   ! gambar {i} gagal: {type(e).__name__}", flush=True)
        if i % 10 == 0 or i == len(gambar):
            print(f"[3/4] {i}/{len(gambar)} terunduh", flush=True)
        time.sleep(0.12)

    if not jpegs:
        print("GAGAL: semua gambar gagal diunduh.", file=sys.stderr)
        return 3

    with open(keluar, "wb") as f:
        f.write(img2pdf.convert(jpegs))
    print(f"[4/4] PDF jadi: {keluar} ({keluar.stat().st_size/1048576:.2f} MB, "
          f"{len(jpegs)} halaman, {gagal} gagal)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
