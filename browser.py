#!/usr/bin/env python3
"""
browser.py - kendali Chromium untuk Myosa Agent (v3).

Kemampuan:
  * sesi persisten  - login, cookie, localStorage tersimpan antar perintah
  * multi-tab       - buka banyak tab dalam satu proses, ringkas semua sekaligus
  * kendali form    - isi kolom, pilih opsi, klik, tekan tombol, tunggu elemen
  * alur gabungan   - "act": buka + isi + klik + tangkap layar dalam satu langkah
  * profil terpisah - --profile kerja, --profile pribadi, dst.

Baru di v3:
  * pdf        - cetak halaman jadi PDF asli (teks tetap bisa dicari)
  * dl         - unduh berkas/gambar langsung dengan retry (tanpa browser)
  * crawl      - ikuti tautan sedalam N level, dengan batas & filter
  * watch      - pantau halaman, laporkan bagian yang BERUBAH
  * eval-file  - jalankan JS dari berkas (bebas masalah quoting shell)
  * shot --selector  - tangkap hanya satu elemen
  * --retry / --header / --user-agent / --mobile / --headed / --save-html

Contoh:
    python browser.py open  https://example.com
    python browser.py text  https://example.com
    python browser.py shot  https://example.com hasil.png --full-page
    python browser.py shot  https://example.com kartu.png --selector "article"
    python browser.py js    https://example.com "document.title"
    python browser.py eval-file https://example.com skrip.js
    python browser.py links https://example.com --filter "/komik/"
    python browser.py pdf   https://example.com laporan.pdf --print-background
    python browser.py dl    https://situs/gambar.webp --referer https://situs/
    python browser.py act   https://situs/login --fill "input[name=username]=budi" \
        --fill "input[name=password]=rahasia" --click "button[type=submit]" --text
    python browser.py crawl https://situs/ --depth 2 --limit 50 --same-origin
    python browser.py watch https://situs/update/ --name update-komik
    python browser.py tabs  https://a.com https://b.com
    python browser.py session show
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36"
)
BASE_DIR = pathlib.Path("/root/Myosa-Agent")
SHOTS_DIR = BASE_DIR / "shots"
OUT_DIR = BASE_DIR / "out"
PROFILE_DIR = pathlib.Path.home() / ".myosa" / "browser"
WATCH_DIR = OUT_DIR / "watch"

TEXT_MAX = 8000
DL_MAX_BYTE = 250 * 1024 * 1024  # batas aman unduhan


# ---------------------------------------------------------------------------
# konteks & argumen global
# ---------------------------------------------------------------------------
def profile_path(name: str) -> pathlib.Path:
    """Folder profil persisten untuk sebuah nama sesi."""
    safe = "".join(c for c in (name or "default") if c.isalnum() or c in "-_") or "default"
    p = PROFILE_DIR / safe
    p.mkdir(parents=True, exist_ok=True)
    return p


def header_kustom(args) -> dict:
    """Gabungkan --header 'Nama: nilai' berulang jadi dict."""
    h = {}
    for item in getattr(args, "header", None) or []:
        if ":" not in item:
            raise SystemExit(f"--header salah: {item!r} (pakai 'Nama: nilai')")
        k, v = item.split(":", 1)
        h[k.strip()] = v.strip()
        if k.strip().lower() == "referer":
            h["Referer"] = v.strip()
    return h


def open_context(pw, args):
    """Buka konteks persisten: cookie & localStorage ikut tersimpan di disk."""
    kwargs = dict(
        headless=not getattr(args, "headed", False),
        viewport={"width": getattr(args, "width", 1440),
                  "height": getattr(args, "height", 900)},
        user_agent=getattr(args, "user_agent", None) or DEFAULT_UA,
        locale="id-ID",
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )

    perangkat = getattr(args, "mobile", None)
    if perangkat:
        dev = pw.devices.get(perangkat)
        if not dev:
            mirip = [d for d in pw.devices if perangkat.lower() in d.lower()][:5]
            raise SystemExit(f"perangkat '{perangkat}' tidak dikenal. "
                             f"Mirip: {', '.join(mirip) or '-'}")
        kwargs.update({k: v for k, v in dev.items()
                       if k in ("viewport", "user_agent", "device_scale_factor",
                                "is_mobile", "has_touch")})

    hdr = header_kustom(args)
    if hdr:
        kwargs["extra_http_headers"] = hdr

    ctx = pw.chromium.launch_persistent_context(
        str(profile_path(getattr(args, "profile", "default"))), **kwargs)
    ctx.set_default_timeout(getattr(args, "timeout", 30000))
    return ctx


def first_page(ctx):
    return ctx.pages[0] if ctx.pages else ctx.new_page()


def page_info(page, resp=None) -> dict:
    """Ringkasan keadaan sebuah halaman."""
    try:
        judul = page.title()
    except Exception:  # noqa: BLE001
        judul = None
    try:
        teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
    except Exception:  # noqa: BLE001
        teks = ""
    try:
        links = page.evaluate("document.querySelectorAll('a[href]').length")
    except Exception:  # noqa: BLE001
        links = 0
    try:
        forms = page.evaluate("document.forms.length")
    except Exception:  # noqa: BLE001
        forms = 0
    return {
        "url_final": page.url,
        "status": resp.status if resp is not None else None,
        "judul": judul,
        "viewport": f"{page.viewport_size['width']}x{page.viewport_size['height']}"
        if page.viewport_size else None,
        "lang": page.evaluate("document.documentElement.lang || null"),
        "jumlah_link": links,
        "jumlah_form": forms,
        "panjang_teks": len(teks),
    }


def page_text(page, maks: int = TEXT_MAX) -> str:
    teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
    teks = "\n".join(b.strip() for b in teks.splitlines() if b.strip())
    if maks and len(teks) > maks:
        teks = teks[:maks] + "\n... [dipotong]"
    return teks


def simpan_shot(page, keluar: str, full_page: bool = False,
                selector: str | None = None) -> pathlib.Path:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    p = pathlib.Path(keluar)
    if not p.is_absolute():
        p = SHOTS_DIR / p
    if p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        p = p.with_suffix(".png")
    if selector:
        page.locator(selector).first.screenshot(path=str(p), timeout=20000)
    else:
        page.screenshot(path=str(p), full_page=full_page)
    return p


def cetak(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def tunggu(args, page, log: list[str] | None = None) -> None:
    """Tunggu jaringan tenang dan/atau tidur, sesuai flag global."""
    log = log if log is not None else []
    if getattr(args, "wait_idle", False):
        try:
            page.wait_for_load_state("networkidle", timeout=args.timeout)
            log.append("jaringan tenang")
        except Exception:  # noqa: BLE001
            log.append("jaringan tidak tenang (dilewati)")
    if getattr(args, "sleep", 0):
        time.sleep(args.sleep)
        log.append(f"tidur {args.sleep}s")


def klik_cookie(page, log: list[str]) -> None:
    for sel in ("button:has-text('Accept')", "button:has-text('Setuju')",
                "button:has-text('I agree')", "button:has-text('Terima')",
                "[aria-label='Accept all']"):
        try:
            page.click(sel, timeout=2000)
            log.append(f"klik cookie: {sel}")
            return
        except Exception:  # noqa: BLE001
            continue


# ---------------------------------------------------------------------------
# util: retry & parse
# ---------------------------------------------------------------------------
def dengan_ulang(fungsi, cuba: int = 3, jeda: float = 1.5):
    """Panggil fungsi; ulangi kalau gagal. Kembalikan (hasil, jumlah_coba)."""
    cuba = max(1, cuba)
    galat = None
    for i in range(cuba):
        try:
            return fungsi(), i + 1
        except Exception as exc:  # noqa: BLE001
            galat = exc
            if i < cuba - 1:
                time.sleep(jeda * (i + 1))
    raise galat  # type: ignore[misc]


def _pisah_pasangan(s: str) -> tuple[str, str]:
    """
    Pisahkan 'SELECTOR=NILAI' dengan aman.

    v2 memakai split('=', 1) sehingga 'input[name=username]=X' rusak jadi
    selector 'input[name'. Di sini pemisah pertama yang berada DI LUAR
    [..] / (..) / tanda kutip yang dipakai. Bisa juga pakai '::' eksplisit.
    """
    if "::" in s:
        sel, nilai = s.split("::", 1)
        if sel.strip():
            return sel.strip(), nilai
    depth = 0
    kutip = None
    for i, ch in enumerate(s):
        if kutip:
            if ch == kutip:
                kutip = None
        elif ch in "\"'":
            kutip = ch
        elif ch in "[(":
            depth += 1
        elif ch in "])":
            depth = max(0, depth - 1)
        elif ch == "=" and depth == 0:
            sel = s[:i].strip()
            if not sel:
                break
            return sel, s[i + 1:]
    raise SystemExit(
        f"format salah: {s!r}\n"
        "  pakai SELECTOR=NILAI, atau SELECTOR::NILAI kalau selektor/nilai "
        "mengandung '='.\n"
        "  contoh: --fill \"input[name=username]=budi\"\n"
        "  contoh: --fill \"input[value='a=b']::teks\"")


# ---------------------------------------------------------------------------
# perintah dasar
# ---------------------------------------------------------------------------
def cmd_open(args) -> int:
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            resp, cuba = dengan_ulang(
                lambda: page.goto(args.url, wait_until=args.wait, timeout=args.timeout),
                args.retry)
            info = page_info(page, resp)
            info["url_diminta"] = args.url
            info["profil"] = args.profile
            if cuba > 1:
                info["percobaan"] = cuba
            cetak(info)
        finally:
            ctx.close()
    return 0


def cmd_text(args) -> int:
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            tunggu(args, page)
            print(f"# {page.title()}\n# {page.url}\n")
            print(page_text(page, args.max_chars))
        finally:
            ctx.close()
    return 0


def cmd_shot(args) -> int:
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            resp = page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            tunggu(args, page)
            p = simpan_shot(page, args.out, args.full_page, args.selector)
            cetak({
                "file": str(p),
                "ukuran_byte": p.stat().st_size,
                "full_page": args.full_page,
                "selector": args.selector,
                "status": resp.status if resp else None,
                "judul": page.title(),
            })
        finally:
            ctx.close()
    return 0


def cmd_js(args) -> int:
    """Jalankan ekspresi JS. Kalau --file diberi, baca skrip dari berkas."""
    ekspresi = args.expression
    if args.file:
        f = pathlib.Path(args.file)
        if not f.is_file():
            raise SystemExit(f"berkas skrip tidak ada: {f}")
        ekspresi = f.read_text(encoding="utf-8")
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            tunggu(args, page)
            cetak(page.evaluate(ekspresi))
        finally:
            ctx.close()
    return 0


def cmd_links(args) -> int:
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            tunggu(args, page)
            items = page.evaluate(
                """([n, pola]) => {
                    let arr = Array.from(document.querySelectorAll('a[href]'));
                    if (pola) {
                        try {
                            const re = new RegExp(pola);
                            arr = arr.filter(a => re.test(a.href) || re.test(a.innerText || ''));
                        } catch (e) { /* pola salah: abaikan filter */ }
                    }
                    const dilihat = new Set();
                    const keluar = [];
                    for (const a of arr) {
                        if (dilihat.has(a.href)) continue;
                        dilihat.add(a.href);
                        keluar.push({teks: (a.innerText || '').trim().slice(0, 80),
                                     href: a.href});
                        if (keluar.length >= n) break;
                    }
                    return keluar;
                }""",
                [args.limit, args.filter],
            )
            cetak({"url": page.url, "jumlah": len(items), "tautan": items})
        finally:
            ctx.close()
    return 0


# ---------------------------------------------------------------------------
# pdf: cetak halaman jadi PDF asli
# ---------------------------------------------------------------------------
def cmd_pdf(args) -> int:
    """Cetak halaman jadi PDF lewat mesin cetak Chrome (teks bisa dicari)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    keluar = pathlib.Path(args.out)
    if not keluar.is_absolute():
        keluar = OUT_DIR / keluar
    if keluar.suffix.lower() != ".pdf":
        keluar = keluar.with_suffix(".pdf")
    keluar.parent.mkdir(parents=True, exist_ok=True)

    opsi = {
        "path": str(keluar),
        "format": args.format,
        "print_background": args.print_background,
        "landscape": args.landscape,
        "margin": {"top": args.margin, "bottom": args.margin,
                   "left": args.margin, "right": args.margin},
    }
    if args.scale:
        opsi["scale"] = args.scale

    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            resp = page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            tunggu(args, page)
            if args.selector:
                page.locator(args.selector).first.scroll_into_view_if_needed()
                page.wait_for_timeout(800)
            page.emulate_media(media="print")
            page.pdf(**opsi)
            cetak({
                "file": str(keluar),
                "ukuran_byte": keluar.stat().st_size,
                "halaman_web": page.url,
                "status": resp.status if resp else None,
                "format": args.format,
                "latar_dicetak": args.print_background,
            })
        finally:
            ctx.close()
    return 0


# ---------------------------------------------------------------------------
# dl: unduh berkas tanpa browser
# ---------------------------------------------------------------------------
def _nama_aman(url: str) -> str:
    nama = url.split("?")[0].rstrip("/").split("/")[-1] or "unduhan"
    nama = re.sub(r"[^A-Za-z0-9._-]", "_", nama)
    return nama[:120] or "unduhan"


def _unduh_satu(url: str, tujuan: pathlib.Path, referer: str | None,
                ua: str, cuba: int) -> dict:
    def sekali():
        h = {"User-Agent": ua}
        if referer:
            h["Referer"] = referer
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=60) as r:
            panjang = int(r.headers.get("Content-Length") or 0)
            if panjang > DL_MAX_BYTE:
                raise SystemExit(f"berkas terlalu besar: {panjang/1048576:.1f} MB")
            data = r.read(DL_MAX_BYTE + 1)
            if len(data) > DL_MAX_BYTE:
                raise SystemExit("berkas melebihi batas 250 MB")
            tujuan.write_bytes(data)
            return {"status": r.status, "tipe": r.headers.get("Content-Type"),
                    "ukuran_byte": len(data)}

    return dengan_ulang(sekali, cuba)[0]


def cmd_dl(args) -> int:
    """Unduh satu atau banyak URL. --from-file berisi satu URL per baris."""
    ua = args.user_agent or DEFAULT_UA
    daftar = list(args.url or [])
    if args.from_file:
        f = pathlib.Path(args.from_file)
        if not f.is_file():
            raise SystemExit(f"berkas daftar tidak ada: {f}")
        daftar += [b.strip() for b in f.read_text(encoding="utf-8").splitlines()
                   if b.strip() and not b.strip().startswith("#")]
    if not daftar:
        raise SystemExit("tidak ada URL (pakai URL... atau --from-file)")

    folder = pathlib.Path(args.dir)
    if not folder.is_absolute():
        folder = OUT_DIR / folder
    folder.mkdir(parents=True, exist_ok=True)

    hasil = []
    for i, url in enumerate(daftar, 1):
        nama = args.name if (args.name and len(daftar) == 1) else _nama_aman(url)
        tujuan = folder / nama
        if tujuan.exists() and not args.overwrite:
            hasil.append({"url": url, "file": str(tujuan), "dilewati": "sudah ada"})
            continue
        try:
            info = _unduh_satu(url, tujuan, args.referer, ua, args.retry)
            info.update({"url": url, "file": str(tujuan)})
            hasil.append(info)
            print(f"[{i}/{len(daftar)}] ok {nama} "
                  f"({info['ukuran_byte']/1024:.0f} KB)", flush=True)
        except Exception as exc:  # noqa: BLE001
            hasil.append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
            print(f"[{i}/{len(daftar)}] GAGAL {url}: {type(exc).__name__}",
                  file=sys.stderr, flush=True)
        if args.jeda:
            time.sleep(args.jeda)

    sukses = sum(1 for h in hasil if "error" not in h and "dilewati" not in h)
    cetak({"folder": str(folder), "diminta": len(daftar), "sukses": sukses,
           "gagal": sum(1 for h in hasil if "error" in h), "berkas": hasil})
    return 0 if sukses or all("dilewati" in h for h in hasil) else 1


# ---------------------------------------------------------------------------
# multi-tab
# ---------------------------------------------------------------------------
def cmd_tabs(args) -> int:
    """Buka beberapa URL sebagai tab terpisah dalam satu sesi, ringkas semuanya."""
    hasil = []
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page0 = first_page(ctx)
            halaman = [page0] + [ctx.new_page() for _ in args.urls[1:]]
            for page, url in zip(halaman, args.urls):
                item = {"url_diminta": url}
                try:
                    resp = page.goto(url, wait_until=args.wait, timeout=args.timeout)
                    item.update(page_info(page, resp))
                except Exception as exc:  # noqa: BLE001
                    item["error"] = f"{type(exc).__name__}: {exc}"
                hasil.append(item)
            cetak({"jumlah_tab": len(hasil), "profil": args.profile, "tab": hasil})
        finally:
            ctx.close()
    return 0


# ---------------------------------------------------------------------------
# kendali form & alur gabungan
# ---------------------------------------------------------------------------
def _parse_isi(pasangan: list[str]) -> list[tuple[str, str]]:
    """Ubah ['#q=python', 'input[name=user]=budi'] jadi list pasangan."""
    return [_pisah_pasangan(s) for s in pasangan or []]


def cmd_act(args) -> int:
    """Alur gabungan: buka → isi → pilih → klik → tunggu → baca/tangkap."""
    log: list[str] = []
    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            resp = page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            log.append(f"buka {args.url}")

            if args.cookie_accept:
                klik_cookie(page, log)

            for sel, nilai in _parse_isi(args.fill):
                try:
                    page.fill(sel, nilai, timeout=args.timeout)
                except Exception:
                    # isi paksa lewat JS (mis. kolom read-only / komponen custom)
                    page.evaluate(
                        """([s, v]) => {
                            const el = document.querySelector(s);
                            if (!el) throw new Error('tidak ada: ' + s);
                            const d = Object.getOwnPropertyDescriptor(
                                HTMLInputElement.prototype, 'value');
                            (d ? d.set : Object.getOwnPropertyDescriptor(
                                HTMLTextAreaElement.prototype, 'value').set).call(el, v);
                            el.dispatchEvent(new Event('input', {bubbles: true}));
                            el.dispatchEvent(new Event('change', {bubbles: true}));
                        }""", [sel, nilai])
                    log.append(f"isi {sel} (paksa JS)")
                else:
                    log.append(f"isi {sel}")

            for sel, nilai in _parse_isi(args.select):
                page.select_option(sel, nilai, timeout=args.timeout)
                log.append(f"pilih {sel} = {nilai}")

            for sel in args.click or []:
                page.click(sel, timeout=args.timeout)
                log.append(f"klik {sel}")

            for kunci in args.press or []:
                page.keyboard.press(kunci)
                log.append(f"tekan {kunci}")

            for sel in args.wait_selector or []:
                page.wait_for_selector(sel, timeout=args.timeout)
                log.append(f"tunggu {sel}")

            tunggu(args, page, log)

            hasil = {"profil": args.profile, "langkah": log, "halaman": page_info(page, resp)}

            if args.eval:
                hasil["hasil_js"] = page.evaluate(args.eval)
            if args.shot:
                p = simpan_shot(page, args.shot, args.full_page)
                hasil["screenshot"] = {"file": str(p), "ukuran_byte": p.stat().st_size}
            cetak(hasil)
            if args.text:
                print("\n" + "-" * 60 + "\n")
                print(page_text(page, args.max_chars))
        finally:
            ctx.close()
    return 0


# ---------------------------------------------------------------------------
# crawl: ikuti tautan sedalam N level
# ---------------------------------------------------------------------------
def cmd_crawl(args) -> int:
    """Kunjungi halaman & tautannya sampai kedalaman tertentu. Baca-saja."""
    semua: list[dict] = []
    dilihat: set[str] = set()
    antre: list[tuple[str, int]] = [(args.url, 0)]
    awal = args.url

    def normal(u: str) -> str:
        return u.split("#")[0].rstrip("/")

    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            while antre and len(semua) < args.limit:
                url, dalam = antre.pop(0)
                kunci = normal(url)
                if kunci in dilihat:
                    continue
                dilihat.add(kunci)
                item = {"url": url, "kedalaman": dalam}
                try:
                    resp = page.goto(url, wait_until=args.wait, timeout=args.timeout)
                    tunggu(args, page)
                    item.update({"status": resp.status if resp else None,
                                 "judul": page.title(), "url_final": page.url})
                    if dalam < args.depth:
                        kandidat = page.evaluate(
                            "(pola) => Array.from(document.querySelectorAll('a[href]'))"
                            ".map(a => a.href)", args.filter)
                        for k in kandidat:
                            if len(antre) + len(semua) >= args.limit * 4:
                                break
                            if args.same_origin:
                                from urllib.parse import urlparse
                                if urlparse(k).netloc != urlparse(awal).netloc:
                                    continue
                            if normal(k) not in dilihat:
                                antre.append((k, dalam + 1))
                    if args.text:
                        item["teks"] = page_text(page, args.max_chars)
                except Exception as exc:  # noqa: BLE001
                    item["error"] = f"{type(exc).__name__}: {exc}"
                semua.append(item)
                print(f"[{len(semua)}/{args.limit}] d{dalam} "
                      f"{item.get('status', '-')} {url[:90]}", flush=True)
        finally:
            ctx.close()

    cetak({"awal": awal, "kedalaman": args.depth, "dikunjungi": len(semua),
           "halaman": semua})
    return 0


# ---------------------------------------------------------------------------
# watch: pantau perubahan halaman
# ---------------------------------------------------------------------------
def _sidik_halaman(page, selector: str | None) -> tuple[list[str], str]:
    if selector:
        try:
            teks = page.locator(selector).first.inner_text(timeout=15000)
        except Exception:
            teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
    else:
        teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
    baris = [b.strip() for b in teks.splitlines() if b.strip()]
    return baris, hashlib.sha256("\n".join(baris).encode()).hexdigest()[:16]


def cmd_watch(args) -> int:
    """Pantau satu halaman: simpan cuplikan, bandingkan dengan kunjungan lalu."""
    WATCH_DIR.mkdir(parents=True, exist_ok=True)
    catatan = WATCH_DIR / f"{args.name}.json"
    lama = {}
    if catatan.is_file():
        try:
            lama = json.loads(catatan.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            lama = {}

    with sync_playwright() as pw:
        ctx = open_context(pw, args)
        try:
            page = first_page(ctx)
            resp = page.goto(args.url, wait_until=args.wait, timeout=args.timeout)
            tunggu(args, page)
            baris, sidik = _sidik_halaman(page, args.selector)
            judul = page.title()
            for _ in range(args.scroll):
                page.mouse.wheel(0, 4000)
                page.wait_for_timeout(700)
            if args.scroll:
                baris, sidik = _sidik_halaman(page, args.selector)
            status = resp.status if resp else None
        finally:
            ctx.close()

    hasil = {"nama": args.name, "url": args.url, "status": status, "judul": judul,
             "sidik": sidik, "jumlah_baris": len(baris),
             "waktu": time.strftime("%Y-%m-%d %H:%M:%S")}

    if not lama:
        catatan.write_text(json.dumps({"sidik": sidik, "baris": baris,
                                       "waktu": hasil["waktu"], "url": args.url},
                                      ensure_ascii=False), encoding="utf-8")
        hasil.update({"pertama_kali": True,
                      "catatan": str(catatan),
                      "pesan": "cuplikan awal disimpan; jalankan lagi nanti untuk "
                               "melihat perubahan"})
        cetak(hasil)
        return 0

    if lama.get("sidik") == sidik:
        hasil.update({"berubah": False, "sejak": lama.get("waktu")})
        cetak(hasil)
        return 0

    # hitung bagian yang berubah
    set_lama = set(lama.get("baris") or [])
    set_baru = set(baris)
    tambah = [b for b in baris if b not in set_lama][:args.max_changes]
    hilang = [b for b in (lama.get("baris") or []) if b not in set_baru][:args.max_changes]
    hasil.update({"berubah": True, "sejak": lama.get("waktu"),
                  "baru": tambah, "hilang": hilang,
                  "jumlah_baru": len([b for b in baris if b not in set_lama]),
                  "jumlah_hilang": len([b for b in (lama.get("baris") or [])
                                        if b not in set_baru])})
    catatan.write_text(json.dumps({"sidik": sidik, "baris": baris,
                                   "waktu": hasil["waktu"], "url": args.url},
                                  ensure_ascii=False), encoding="utf-8")
    cetak(hasil)
    return 0


# ---------------------------------------------------------------------------
# sesi: lihat, ekspor, impor, hapus
# ---------------------------------------------------------------------------
def _ukuran_folder(p: pathlib.Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def cmd_session(args) -> int:
    PROF = profile_path(args.profile)
    if args.aksi == "show":
        with sync_playwright() as pw:
            ctx = open_context(pw, args)
            try:
                cookies = ctx.cookies()
                asal = sorted({c.get("domain", "") for c in cookies})
                cetak({
                    "profil": args.profile,
                    "folder": str(PROF),
                    "ukuran_disk_byte": _ukuran_folder(PROF),
                    "jumlah_cookie": len(cookies),
                    "domain": asal[:25],
                    "tab_terbuka": [pg.url for pg in ctx.pages],
                })
            finally:
                ctx.close()
        return 0

    if args.aksi == "export":
        if not args.file:
            raise SystemExit("session export butuh nama berkas")
        tujuan = pathlib.Path(args.file)
        if not tujuan.is_absolute():
            tujuan = OUT_DIR / tujuan
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            ctx = open_context(pw, args)
            try:
                ctx.storage_state(path=str(tujuan))
                cetak({"diekspor_ke": str(tujuan),
                       "ukuran_byte": tujuan.stat().st_size,
                       "jumlah_cookie": len(ctx.cookies())})
            finally:
                ctx.close()
        return 0

    if args.aksi == "import":
        if not args.file:
            raise SystemExit("session import butuh berkas state JSON")
        sumber = pathlib.Path(args.file)
        if not sumber.is_file():
            raise SystemExit(f"berkas tidak ada: {sumber}")
        data = json.loads(sumber.read_text(encoding="utf-8"))
        cookie = data.get("cookies", [])
        asal = data.get("origins", [])
        print(f"berkas berisi {len(cookie)} cookie dan {len(asal)} origin; "
              f"memuat ke profil '{args.profile}'...")
        with sync_playwright() as pw:
            # launch_persistent_context tidak menerima storage_state,
            # jadi cookie dan localStorage disuntikkan satu per satu.
            ctx = open_context(pw, args)
            try:
                if cookie:
                    bersih = []
                    sah = {"name", "value", "domain", "path", "expires",
                           "httpOnly", "secure", "sameSite"}
                    for c in cookie:
                        item = {k: v for k, v in c.items() if k in sah}
                        if item.get("sameSite") not in ("Strict", "Lax", "None"):
                            item["sameSite"] = "Lax"
                        bersih.append(item)
                    ctx.add_cookies(bersih)

                dipulihkan = 0
                for o in asal:
                    url = o.get("origin")
                    pasangan = o.get("localStorage") or []
                    if not url or not pasangan:
                        continue
                    page = ctx.new_page()
                    try:
                        page.goto(url, timeout=args.timeout)
                        page.evaluate(
                            "(items) => { for (const it of items) "
                            "localStorage.setItem(it.name, it.value); }",
                            pasangan,
                        )
                        dipulihkan += len(pasangan)
                    except Exception as exc:  # noqa: BLE001
                        print(f"  lewati {url}: {type(exc).__name__}", file=sys.stderr)
                    finally:
                        page.close()

                cetak({
                    "dimuat_ke": str(PROF),
                    "jumlah_cookie": len(ctx.cookies()),
                    "kunci_lokal_dipulihkan": dipulihkan,
                })
            finally:
                ctx.close()
        return 0

    if args.aksi == "clear":
        import shutil
        if not args.yes:
            raise SystemExit("tambahkan --yes untuk benar-benar menghapus sesi "
                             f"(folder {PROF})")
        shutil.rmtree(PROF, ignore_errors=True)
        cetak({"dihapus": str(PROF), "ada_sekarang": PROF.exists()})
        return 0

    raise SystemExit(f"aksi tidak dikenal: {args.aksi}")


# ---------------------------------------------------------------------------
# argparse
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Chromium headless untuk Myosa Agent v3 "
                    "(sesi persisten, multi-tab, form, pdf, unduh, crawl, watch)")

    g = p.add_argument_group("opsi global")
    g.add_argument("--profile", default="default",
                   help="nama profil sesi (default: default)")
    g.add_argument("--width", type=int, default=1440, help="lebar viewport")
    g.add_argument("--height", type=int, default=900, help="tinggi viewport")
    g.add_argument("--timeout", type=int, default=30000, help="timeout ms")
    g.add_argument("--retry", type=int, default=2, help="jumlah percobaan ulang (default 2)")
    g.add_argument("--user-agent", default=None, help="ganti User-Agent")
    g.add_argument("--header", action="append", metavar="'Nama: nilai'",
                   help="header HTTP tambahan (boleh berulang)")
    g.add_argument("--mobile", default=None, metavar="PERANGKAT",
                   help="emulasi perangkat, mis. 'iPhone 13' / 'Pixel 5'")
    g.add_argument("--headed", action="store_true",
                   help="tampilkan jendela browser (perlu X server)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def navigasi(sp):
        sp.add_argument("url", help="URL http/https")
        sp.add_argument("--wait", default="domcontentloaded",
                        choices=["commit", "domcontentloaded", "load", "networkidle"])

    def tunggu_opsi(sp):
        sp.add_argument("--wait-idle", action="store_true", help="tunggu jaringan tenang")
        sp.add_argument("--sleep", type=float, default=0.0, help="tidur sekian detik")

    s = sub.add_parser("open", help="buka URL, tampilkan info ringkas")
    navigasi(s)
    s.set_defaults(func=cmd_open)

    s = sub.add_parser("text", help="cetak teks halaman")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("--max-chars", type=int, default=TEXT_MAX)
    s.set_defaults(func=cmd_text)

    s = sub.add_parser("shot", help="screenshot halaman (atau satu elemen)")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("out", nargs="?", default="shot.png")
    s.add_argument("--full-page", action="store_true")
    s.add_argument("--selector", default=None, metavar="SEL",
                   help="tangkah hanya elemen ini")
    s.set_defaults(func=cmd_shot)

    s = sub.add_parser("js", help="jalankan ekspresi JS di halaman")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("expression", nargs="?", default=None)
    s.add_argument("--file", default=None, metavar="SKRIP.js",
                   help="baca skrip JS dari berkas (bebas masalah quoting)")
    s.set_defaults(func=cmd_js)

    s = sub.add_parser("eval-file", help="jalankan skrip JS dari berkas di halaman")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("skrip", help="berkas JS")
    s.set_defaults(func=lambda a: cmd_js(argparse.Namespace(**{**vars(a),
                                                              "file": a.skrip,
                                                              "expression": None})))

    s = sub.add_parser("links", help="daftar tautan di halaman")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--filter", default=None, metavar="POLA",
                   help="regex untuk menyaring tautan")
    s.set_defaults(func=cmd_links)

    s = sub.add_parser("pdf", help="cetak halaman jadi PDF asli")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("out", nargs="?", default="halaman.pdf")
    s.add_argument("--format", default="A4",
                   choices=["A4", "A3", "A5", "Letter", "Legal", "Tabloid"])
    s.add_argument("--print-background", action="store_true", default=True,
                   help="cetak warna latar (default aktif)")
    s.add_argument("--no-background", dest="print_background", action="store_false")
    s.add_argument("--landscape", action="store_true")
    s.add_argument("--margin", default="10mm")
    s.add_argument("--scale", type=float, default=1.0)
    s.add_argument("--selector", default=None, help="gulir ke elemen ini dulu")
    s.set_defaults(func=cmd_pdf)

    s = sub.add_parser("dl", help="unduh berkas/gambar tanpa browser")
    s.add_argument("url", nargs="*", help="satu atau lebih URL")
    s.add_argument("--from-file", default=None, metavar="DAFTAR.txt",
                   help="berkas berisi satu URL per baris")
    s.add_argument("--dir", default="unduhan", help="folder tujuan (bawaan: out/unduhan)")
    s.add_argument("--name", default=None, help="nama berkas (hanya bila 1 URL)")
    s.add_argument("--referer", default=None, help="header Referer")
    s.add_argument("--jeda", type=float, default=0.3, help="jeda antar unduhan (detik)")
    s.add_argument("--overwrite", action="store_true", help="timpa berkas yang ada")
    s.set_defaults(func=cmd_dl)

    s = sub.add_parser("tabs", help="buka beberapa URL sebagai tab terpisah")
    s.add_argument("urls", nargs="+", help="dua URL atau lebih")
    s.add_argument("--wait", default="domcontentloaded",
                   choices=["commit", "domcontentloaded", "load", "networkidle"])
    s.set_defaults(func=cmd_tabs)

    s = sub.add_parser("act", help="alur gabungan: buka + isi + klik + tangkap")
    navigasi(s)
    s.add_argument("--fill", action="append", metavar="SEL=NILAI",
                   help="isi kolom (boleh berulang); pakai SEL::NILAI bila ada '='")
    s.add_argument("--select", action="append", metavar="SEL=NILAI",
                   help="pilih opsi <select>")
    s.add_argument("--click", action="append", metavar="SEL",
                   help="klik elemen (boleh berulang)")
    s.add_argument("--press", action="append", metavar="TOMBOL",
                   help="tekan tombol keyboard, mis. Enter")
    s.add_argument("--wait-selector", action="append", metavar="SEL",
                   help="tunggu elemen muncul")
    tunggu_opsi(s)
    s.add_argument("--cookie-accept", action="store_true",
                   help="coba klik tombol terima cookie")
    s.add_argument("--eval", metavar="JS", help="jalankan JS setelah semua langkah")
    s.add_argument("--shot", metavar="FILE", help="simpan tangkapan layar")
    s.add_argument("--full-page", action="store_true")
    s.add_argument("--text", action="store_true", help="cetak teks halaman akhir")
    s.add_argument("--max-chars", type=int, default=TEXT_MAX)
    s.set_defaults(func=cmd_act)

    s = sub.add_parser("crawl", help="ikuti tautan sedalam N level (baca-saja)")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("--depth", type=int, default=1, help="kedalaman maksimum")
    s.add_argument("--limit", type=int, default=20, help="maksimum halaman")
    s.add_argument("--filter", default=None, metavar="POLA",
                   help="regex penyaring tautan")
    s.add_argument("--same-origin", action="store_true",
                   help="hanya domain yang sama")
    s.add_argument("--text", action="store_true", help="sertakan teks tiap halaman")
    s.add_argument("--max-chars", type=int, default=2000)
    s.set_defaults(func=cmd_crawl)

    s = sub.add_parser("watch", help="pantau perubahan halaman")
    navigasi(s)
    tunggu_opsi(s)
    s.add_argument("--name", required=True, help="nama catatan pemantauan")
    s.add_argument("--selector", default=None, help="pantau hanya elemen ini")
    s.add_argument("--scroll", type=int, default=0,
                   help="gulir sekian kali sebelum membaca (untuk lazy-load)")
    s.add_argument("--max-changes", type=int, default=20)
    s.set_defaults(func=cmd_watch)

    s = sub.add_parser("session", help="kelola sesi: show/export/import/clear")
    s.add_argument("aksi", choices=["show", "export", "import", "clear"])
    s.add_argument("file", nargs="?", help="berkas JSON untuk export/import")
    s.add_argument("--yes", action="store_true", help="konfirmasi untuk clear")
    s.set_defaults(func=cmd_session)

    return p


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("dibatalkan", file=sys.stderr)
        return 130
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
