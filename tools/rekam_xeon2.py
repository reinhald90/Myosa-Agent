#!/usr/bin/env python3
"""Rekam penelusuran Cayle dengan SEMUA tombol diklik + chat nyata ke AI.

Durasi ~60 detik, viewport 1280x720, hasil WebM (dikonversi terpisah ke MP4).

Pemakaian:
    ./.venv-browser/bin/python tools/rekam_xeon2.py [durasi]
"""
import asyncio
import os
import time

from playwright.async_api import async_playwright

PROFILE = "/root/.myosa/browser/xeon"
OUT_DIR = "/root/Myosa-Agent/shots"
URL = "https://xeontecnology.online/"


async def info(page, label):
    """Ambil ringkasan keadaan halaman setelah sebuah aksi (bukti tombol bekerja)."""
    try:
        st = await page.evaluate(
            """() => {
                const d = document.querySelector('.u-drawer');
                const open = d ? d.classList.contains('open') : false;
                const dw = d ? Math.round(d.getBoundingClientRect().width) : 0;
                const vis = [...document.querySelectorAll('button')].filter(b => {
                    const r = b.getBoundingClientRect();
                    return r.width > 5 && r.height > 5 && r.right > 0 && r.left < innerWidth;
                }).length;
                const panels = [...document.querySelectorAll('[class*=panel],[class*=sheet],[class*=modal]')]
                    .filter(e => { const r = e.getBoundingClientRect();
                                   return r.width > 100 && r.height > 60 && getComputedStyle(e).display !== 'none'; })
                    .map(e => (e.className||'').toString().slice(0, 28));
                return {drawer_open: open, drawer_w: dw, tombol_terlihat: vis, panel: panels.slice(0, 4),
                        scrollTop: Math.round((document.querySelector('.u-chat-scroll')||{scrollTop:0}).scrollTop)};
            }"""
        )
        print(f"  [{label}] {st}")
    except Exception as e:
        print(f"  [{label}] gagal baca state: {type(e).__name__}")


async def klik(page, selector, label, jeda=1.6):
    """Klik tombol lewat JS agar tidak terhalang overlay; catat hasilnya."""
    try:
        el = page.locator(selector).first
        if await el.count() == 0:
            print(f"  ✗ {label}: elemen tidak ada")
            return False
        await el.evaluate("e => e.click()")
        await page.wait_for_timeout(int(jeda * 1000))
        print(f"  ✓ klik {label}")
        return True
    except Exception as e:
        print(f"  ✗ {label}: {type(e).__name__}")
        return False


async def tutup_drawer(page):
    """Tutup sidebar supaya tidak menutupi layar saat direkam."""
    try:
        d = page.locator(".u-drawer.open")
        if await d.count() > 0:
            await page.locator("#u-drawer-close").evaluate("e => e.click()")
            await page.wait_for_timeout(900)
            print("  ✓ drawer ditutup")
    except Exception as e:
        print(f"  - tutup drawer: {type(e).__name__}")


async def main():
    durasi = float(os.environ.get("DURASI", "60"))
    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()
    sisa = lambda: max(0.0, durasi - (time.time() - t0))

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE, headless=True,
            viewport={"width": 1280, "height": 720},
            record_video_dir=OUT_DIR,
            record_video_size={"width": 1280, "height": 720},
            args=["--disable-dev-shm-usage", "--no-sandbox"],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        print(f"[1] buka {URL}")
        await page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3500)
        await tutup_drawer(page)
        await info(page, "awal")

        print(f"[2] tombol Explorer di header ({sisa():.0f}s sisa)")
        await klik(page, "#u-top-explorer", "Explorer header", 2.2)
        await info(page, "explorer")
        await page.mouse.move(640, 360)
        await page.mouse.wheel(0, 350)
        await page.wait_for_timeout(1500)
        await page.mouse.wheel(0, -350)
        await page.wait_for_timeout(1200)

        print(f"[3] tombol Chat Baru di header ({sisa():.0f}s sisa)")
        await klik(page, "#u-top-new", "Chat Baru header", 2.0)
        await info(page, "chat-baru")

        print(f"[4] tombol Opsi Chat/Model ({sisa():.0f}s sisa)")
        await klik(page, "#u-list-open", "Opsi Chat & Model", 2.5)
        await info(page, "opsi-buka")
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(1200)

        print(f"[5] sidebar: buka menu lalu profil ({sisa():.0f}s sisa)")
        await klik(page, "#u-drawer-toggle", "Menu sidebar", 1.6)
        await info(page, "sidebar-buka")
        await klik(page, "#u-profile-trigger", "profil myosa", 2.0)
        await info(page, "profil")
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(1000)
        await klik(page, ".u-sess-item", "obrolan tersimpan", 2.0)
        await tutup_drawer(page)
        await info(page, "obrolan")

        print(f"[6] tulis & kirim pesan ke AI ({sisa():.0f}s sisa)")
        before = await page.locator(".u-chat-scroll").inner_text() if await page.locator(".u-chat-scroll").count() else ""
        try:
            inp = page.locator("#u-ai-input")
            await inp.click(timeout=6000)
            await inp.type("Halo Cayle! Saya Myosa Agent. Tolong balas satu kalimat singkat.", delay=28)
            await page.wait_for_timeout(1200)
            await klik(page, "#u-ai-send", "Kirim pesan", 1.0)
            print("  ... menunggu balasan AI")
            for _ in range(25):
                await page.wait_for_timeout(2000)
                now = await page.locator(".u-chat-scroll").inner_text()
                if len(now) > len(before) + 40 and "Myosa Agent" in now:
                    break
            after = await page.locator(".u-chat-scroll").inner_text()
            print("  === isi percakapan ===")
            print("  " + after[-600:].replace("\n", " | ")[:600])
        except Exception as e:
            print(f"  ✗ gagal chat: {type(e).__name__}: {e}")

        print(f"[7] penutup ({sisa():.0f}s sisa)")
        while sisa() > 6:
            await page.mouse.move(400, 300, steps=18)
            await page.mouse.wheel(0, 120)
            await page.wait_for_timeout(500)
            await page.mouse.wheel(0, -120)
            await page.mouse.move(950, 520, steps=18)
            await page.wait_for_timeout(500)
        await page.wait_for_timeout(int(min(4, sisa()) * 1000))

        print("menutup & menyimpan video...")
        path = await page.video.path()
        await ctx.close()
        print("VIDEO:", path)


if __name__ == "__main__":
    asyncio.run(main())
