#!/usr/bin/env python3
"""
myosa_browser_ui.py - UI web lokal untuk browser.py (Myosa Browser).

Kenapa ada:
    browser.py dipakai lewat terminal. Skrip ini memberi antarmuka grafis
    (lewat browser) supaya bisa dipakai tanpa hafal perintah: buka URL,
    lihat screenshot, baca teks, simpan PDF, dan pantau perubahan halaman.

Keamanan:
    * Hanya bind ke 127.0.0.1 (tidak bisa diakses dari internet).
    * Butuh token: diacak saat start, dicetak di terminal, dan disimpan di
      ~/.myosa/ui_token. Akses lewat http://127.0.0.1:8765/?token=...
    * Sesi memakai profil Playwright yang sama dengan browser.py
      (~/.myosa/browser/<profil>), jadi login yang sudah ada tetap terpakai.

Jalankan:
    .venv-browser/bin/python myosa_browser_ui.py
    .venv-browser/bin/python myosa_browser_ui.py --port 9000 --profile default
"""
from __future__ import annotations

import argparse
import html
import json
import mimetypes
import pathlib
import re
import secrets
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

BASE_DIR = pathlib.Path(__file__).resolve().parent
SHOTS_DIR = BASE_DIR / "shots"
OUT_DIR = BASE_DIR / "out"
UI_DIR = BASE_DIR / "ui"
PROFILE_DIR = pathlib.Path.home() / ".myosa" / "browser"
TOKEN_FILE = pathlib.Path.home() / ".myosa" / "ui_token"

DEFAULT_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36")

# hanya satu aksi browser berat pada satu waktu (Chromium tidak suka paralel)
KUNCI = threading.Lock()


# ---------------------------------------------------------------------------
# inti: jalankan aksi browser
# ---------------------------------------------------------------------------
def profile_path(name: str) -> pathlib.Path:
    safe = "".join(c for c in (name or "default") if c.isalnum() or c in "-_") or "default"
    p = PROFILE_DIR / safe
    p.mkdir(parents=True, exist_ok=True)
    return p


def buka_konteks(pw, profil: str, lebar: int = 1440, tinggi: int = 900,
                 mobile: str | None = None):
    kwargs = dict(
        headless=True,
        viewport={"width": lebar, "height": tinggi},
        user_agent=DEFAULT_UA,
        locale="id-ID",
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    if mobile:
        dev = pw.devices.get(mobile)
        if dev:
            kwargs.update({k: v for k, v in dev.items()
                           if k in ("viewport", "user_agent", "device_scale_factor",
                                    "is_mobile", "has_touch")})
    ctx = pw.chromium.launch_persistent_context(str(profile_path(profil)), **kwargs)
    ctx.set_default_timeout(45000)
    return ctx


def info_halaman(page, resp=None) -> dict:
    try:
        judul = page.title()
    except Exception:  # noqa: BLE001
        judul = ""
    try:
        teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
    except Exception:  # noqa: BLE001
        teks = ""
    return {
        "url": page.url,
        "status": resp.status if resp is not None else None,
        "judul": judul,
        "panjang_teks": len(teks),
        "jumlah_link": page.evaluate("document.querySelectorAll('a[href]').length"),
    }


def _muat(page, url: str, tunggu_jaringan: bool = True):
    resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
    if tunggu_jaringan:
        try:
            page.wait_for_load_state("networkidle", timeout=12000)
        except Exception:  # noqa: BLE001
            pass
    page.wait_for_timeout(600)
    return resp


def aksi_open(profil: str, url: str, mobile: str | None = None,
              viewport: tuple[int, int] = (1440, 900)) -> dict:
    with KUNCI, sync_playwright() as pw:
        ctx = buka_konteks(pw, profil, viewport[0], viewport[1], mobile)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            resp = _muat(page, url)
            info = info_halaman(page, resp)
            SHOTS_DIR.mkdir(parents=True, exist_ok=True)
            nama = f"ui-{int(time.time())}.png"
            page.screenshot(path=str(SHOTS_DIR / nama))
            info["shot"] = f"/shots/{nama}"
            teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
            info["teks"] = "\n".join(b.strip() for b in teks.splitlines() if b.strip())[:12000]
            info["tautan"] = page.evaluate(
                """() => Array.from(document.querySelectorAll('a[href]'))
                     .slice(0, 80)
                     .map(a => ({t: (a.innerText || '').trim().slice(0, 70), h: a.href}))""")
            info["ikon"] = page.evaluate(
                """() => { const l = document.querySelector('link[rel~="icon"]');
                           return l ? l.href : null; }""")
            return info
        finally:
            ctx.close()


def aksi_shot(profil: str, url: str, lebar: int, tinggi: int,
              full: bool, mobile: str | None) -> dict:
    with KUNCI, sync_playwright() as pw:
        ctx = buka_konteks(pw, profil, lebar, tinggi, mobile)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            resp = _muat(page, url)
            SHOTS_DIR.mkdir(parents=True, exist_ok=True)
            nama = f"ui-{int(time.time())}.png"
            page.screenshot(path=str(SHOTS_DIR / nama), full_page=full)
            info = info_halaman(page, resp)
            info.update({"shot": f"/shots/{nama}", "full_page": full})
            return info
        finally:
            ctx.close()


def aksi_pdf(profil: str, url: str) -> dict:
    with KUNCI, sync_playwright() as pw:
        ctx = buka_konteks(pw, profil)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            resp = _muat(page, url)
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            judul = re.sub(r"[^A-Za-z0-9._-]+", "-", (page.title() or "halaman"))[:60]
            nama = f"{judul or 'halaman'}-{int(time.time())}.pdf"
            tujuan = OUT_DIR / nama
            page.emulate_media(media="print")
            page.pdf(path=str(tujuan), format="A4", print_background=True,
                     margin={"top": "10mm", "bottom": "10mm",
                             "left": "10mm", "right": "10mm"})
            info = info_halaman(page, resp)
            info.update({"file": str(tujuan), "unduh": f"/out/{nama}",
                         "ukuran_byte": tujuan.stat().st_size})
            return info
        finally:
            ctx.close()


def aksi_watch(profil: str, url: str, nama: str) -> dict:
    """Bandingkan teks halaman dengan kunjungan sebelumnya."""
    folder = OUT_DIR / "watch"
    folder.mkdir(parents=True, exist_ok=True)
    catatan = folder / (re.sub(r"[^A-Za-z0-9_-]+", "-", nama or "pantau") + ".json")
    lama = {}
    if catatan.is_file():
        try:
            lama = json.loads(catatan.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            lama = {}

    with KUNCI, sync_playwright() as pw:
        ctx = buka_konteks(pw, profil)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            resp = _muat(page, url)
            teks = page.evaluate("document.body ? document.body.innerText : ''") or ""
            info = info_halaman(page, resp)
        finally:
            ctx.close()

    import hashlib
    baris = [b.strip() for b in teks.splitlines() if b.strip()]
    sidik = hashlib.sha256("\n".join(baris).encode()).hexdigest()[:16]
    hasil = dict(info)
    hasil["nama"] = nama

    if not lama:
        catatan.write_text(json.dumps({"sidik": sidik, "baris": baris,
                                       "waktu": time.strftime("%Y-%m-%d %H:%M:%S")},
                                      ensure_ascii=False), encoding="utf-8")
        hasil.update({"pertama_kali": True,
                      "pesan": "Cuplikan awal disimpan. Cek lagi nanti untuk melihat "
                               "bagian yang berubah."})
        return hasil

    if lama.get("sidik") == sidik:
        hasil.update({"berubah": False, "pesan": "Belum ada perubahan."})
        return hasil

    lama_set = set(lama.get("baris") or [])
    baru_set = set(baris)
    hasil.update({
        "berubah": True,
        "baru": [b for b in baris if b not in lama_set][:25],
        "hilang": [b for b in (lama.get("baris") or []) if b not in baru_set][:25],
        "pesan": "Ada perubahan dibanding kunjungan sebelumnya.",
    })
    catatan.write_text(json.dumps({"sidik": sidik, "baris": baris,
                                   "waktu": time.strftime("%Y-%m-%d %H:%M:%S")},
                                  ensure_ascii=False), encoding="utf-8")
    return hasil


def aksi_profiles(profil: str) -> dict:
    folder = profile_path(profil)
    ukuran = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
    daftar = [p.name for p in PROFILE_DIR.iterdir() if p.is_dir()] if PROFILE_DIR.is_dir() else []
    return {"profil": profil, "folder": str(folder),
            "ukuran_disk_mb": round(ukuran / 1048576, 2), "semua_profil": daftar}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def token_aktif() -> str:
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    if TOKEN_FILE.is_file():
        t = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if t:
            return t
    t = secrets.token_urlsafe(18)
    TOKEN_FILE.write_text(t, encoding="utf-8")
    TOKEN_FILE.chmod(0o600)
    return t


class Handler(BaseHTTPRequestHandler):
    server_version = "MyosaBrowserUI/1.0"
    token: str = ""
    profil: str = "default"

    # ---- util ----
    def log_message(self, fmt, *a):  # ringkas, jangan banjiri terminal
        if "/api/" in str(a[0] if a else ""):
            sys.stderr.write(f"[ui] {a[0]}\n")

    def _token_ok(self, q: dict) -> bool:
        kirim = q.get("token", [""])[0] if isinstance(q.get("token"), list) else q.get("token", "")
        if not kirim:
            kirim = self.headers.get("X-Token", "")
        return secrets.compare_digest(str(kirim), self.token)

    def _kirim(self, kode: int, body: bytes, tipe: str, nama: str | None = None):
        self.send_response(kode)
        self.send_header("Content-Type", tipe)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if nama:
            self.send_header("Content-Disposition", f'attachment; filename="{nama}"')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, kode: int, obj):
        self._kirim(kode, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                    "application/json; charset=utf-8")

    def _file(self, path: pathlib.Path, nama: str | None = None):
        if not path.is_file():
            self._json(404, {"error": "berkas tidak ada"})
            return
        tipe = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self._kirim(200, path.read_bytes(), tipe, nama)

    # ---- GET ----
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        jalur = u.path

        if jalur == "/":
            idx = UI_DIR / "index.html"
            if not idx.is_file():
                self._json(500, {"error": "ui/index.html tidak ditemukan"})
                return
            if not self._token_ok(q):
                self._kirim(403, b"<h1>403</h1><p>Token salah atau tidak ada. "
                                 b"Buka dengan ?token=...</p>",
                            "text/html; charset=utf-8")
                return
            self._kirim(200, idx.read_bytes(), "text/html; charset=utf-8")
            return

        if jalur.startswith("/static/"):
            p = (UI_DIR / jalur[len("/static/"):]).resolve()
            if UI_DIR.resolve() not in p.parents and p.is_file() is False:
                self._json(403, {"error": "akses ditolak"})
                return
            self._file(p)
            return

        if jalur.startswith("/shots/"):
            p = (SHOTS_DIR / jalur[len("/shots/"):]).resolve()
            if SHOTS_DIR.resolve() not in p.parents:
                self._json(403, {"error": "akses ditolak"})
                return
            self._file(p)
            return

        if jalur.startswith("/out/"):
            p = (OUT_DIR / jalur[len("/out/"):]).resolve()
            if OUT_DIR.resolve() not in p.parents:
                self._json(403, {"error": "akses ditolak"})
                return
            self._file(p, nama=p.name)
            return

        if jalur == "/api/history":
            if not self._token_ok(q):
                self._json(403, {"error": "token salah"})
                return
            daftar = []
            if SHOTS_DIR.is_dir():
                for f in sorted(SHOTS_DIR.glob("ui-*.png"),
                                key=lambda x: x.stat().st_mtime, reverse=True)[:24]:
                    daftar.append({"nama": f.name, "url": f"/shots/{f.name}",
                                   "ukuran_byte": f.stat().st_size,
                                   "waktu": time.strftime("%Y-%m-%d %H:%M:%S",
                                                          time.localtime(f.stat().st_mtime))})
            self._json(200, {"jumlah": len(daftar), "riwayat": daftar})
            return

        if jalur == "/api/profiles":
            if not self._token_ok(q):
                self._json(403, {"error": "token salah"})
                return
            self._json(200, aksi_profiles(self.profil))
            return

        self._json(404, {"error": "tidak ada", "path": jalur})

    # ---- POST ----
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if not self._token_ok(q):
            self._json(403, {"error": "token salah"})
            return
        panjang = int(self.headers.get("Content-Length") or 0)
        if panjang > 2_000_000:
            self._json(413, {"error": "permintaan terlalu besar"})
            return
        try:
            data = json.loads(self.rfile.read(panjang) or b"{}")
        except Exception:  # noqa: BLE001
            self._json(400, {"error": "JSON tidak sah"})
            return

        url = (data.get("url") or "").strip()
        profil = (data.get("profil") or self.profil).strip()
        mobile = data.get("mobile") or None

        if data.get("aksi") != "profiles" and data.get("aksi") != "history":
            if not url.lower().startswith(("http://", "https://")):
                self._json(400, {"error": "URL harus diawali http:// atau https://"})
                return

        try:
            if u.path == "/api/open":
                self._json(200, aksi_open(profil, url, mobile,
                                          (int(data.get("lebar") or 1440),
                                           int(data.get("tinggi") or 900))))
            elif u.path == "/api/shot":
                self._json(200, aksi_shot(profil, url,
                                          int(data.get("lebar") or 1440),
                                          int(data.get("tinggi") or 900),
                                          bool(data.get("full")), mobile))
            elif u.path == "/api/pdf":
                self._json(200, aksi_pdf(profil, url))
            elif u.path == "/api/watch":
                self._json(200, aksi_watch(profil, url, data.get("nama") or "pantau"))
            else:
                self._json(404, {"error": "endpoint tidak ada"})
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"error": f"{type(exc).__name__}: {exc}"})


def main() -> int:
    ap = argparse.ArgumentParser(description="UI web lokal untuk Myosa Browser")
    ap.add_argument("--host", default="127.0.0.1", help="alamat bind (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--profile", default="default", help="profil sesi Playwright")
    a = ap.parse_args()

    if a.host not in ("127.0.0.1", "localhost"):
        print("PERINGATAN: UI ini tidak punya kata sandi pengguna selain token. "
              "Hanya bind ke 127.0.0.1 kecuali kamu paham risikonya.", file=sys.stderr)

    UI_DIR.mkdir(parents=True, exist_ok=True)
    Handler.token = token_aktif()
    Handler.profil = a.profile

    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    url = f"http://{a.host}:{a.port}/?token={Handler.token}"
    print("=" * 66)
    print("  MYOSA BROWSER UI aktif")
    print(f"  Buka:  {url}")
    print(f"  Profil sesi: {a.profile}")
    print("  Hentikan: Ctrl+C")
    print("=" * 66, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nberhenti.")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
