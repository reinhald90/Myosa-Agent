#!/usr/bin/env python3
"""Rekam penelusuran situs Cayle/Xeon selama ~60 detik lalu simpan sebagai WebM.

Pemakaian:
    ./.venv-browser/bin/python tools/rekam_xeon.py [durasi_detik] [url]

Hasil: /root/Myosa-Agent/shots/rekam-xeon.webm
"""
import asyncio
import os
import sys
import time

from playwright.async_api import async_playwright

BASE = "https://xeontecnology.online/"
PROFILE = "/root/.myosa/browser/xeon"
OUT_DIR = "/root/Myosa-Agent/shots"


async def klik_tenang(page, selector, label, jeda=2.0):
    """Klik elemen lewat JS bila terhalang overlay; abaikan kalau tidak ketemu."""
    try:
        el = page.locator(selector).first
        if await el.count() == 0:
            print(f"  - lewati {label}: elemen tidak ada")
            return False
        try:
            await el.scroll_into_view_if_needed(timeout=2000)
            await el.click(timeout=2500)
        except Exception:
            # fallback: klik langsung di DOM (elemen mungkin di balik drawer/overlay)
            await el.evaluate("e => e.click()")
        print(f"  ✓ klik {label}")
        await page.wait_for_timeout(int(jeda * 1000))
        return True
    except Exception as e:
        print(f"  - gagal {label}: {type(e).__name__}")
        return False


async def gulir(page, px, jeda=1.2):
    """Gulir halus sebesar px piksel."""
    try:
        await page.mouse.move(640, 400)
        await page.mouse.wheel(0, px)
        await page.wait_for_timeout(int(jeda * 1000))
    except Exception as e:
        print(f"  - gagal gulir: {type(e).__name__}")


async def main():
    durasi = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    url = sys.argv[2] if len(sys.argv) > 2 else BASE

    os.makedirs(OUT_DIR, exist_ok=True)
    mulai = time.time()
    sisa = lambda: max(0.0, durasi - (time.time() - mulai))

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE,
            headless=True,
            viewport={"width": 1280, "height": 720},
            record_video_dir=OUT_DIR,
            record_video_size={"width": 1280, "height": 720},
            args=["--disable-dev-shm-usage", "--no-sandbox"],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        print(f"[1/8] buka {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(4000)

        print(f"[2/8] tangkapan awal ({sisa():.0f}s tersisa)")
        await page.wait_for_timeout(3500)

        # 3: buka drawer menu lalu Explorer
        print(f"[3/8] Explorer ({sisa():.0f}s tersisa)")
        await klik_tenang(page, "#u-drawer-toggle", "tombol Menu", 2.0)
        await klik_tenang(page, "button:has-text('Explorer')", "Explorer", 3.5)
        await gulir(page, 300, 1.5)
        await gulir(page, -300, 1.5)

        # 4: buka Chat Baru
        print(f"[4/8] Chat Baru ({sisa():.0f}s tersisa)")
        await klik_tenang(page, "#u-new-chat", "Chat Baru", 3.0)

        # 5: buka daftar obrolan lama
        print(f"[5/8] daftar obrolan ({sisa():.0f}s tersisa)")
        await klik_tenang(page, "#u-drawer-toggle", "tombol Menu", 1.5)
        await klik_tenang(page, ".u-sess-item", "obrolan lama", 3.0)

        # 6: buka menu profil lalu tutup
        print(f"[6/8] menu profil ({sisa():.0f}s tersisa)")
        await klik_tenang(page, "#u-profile-trigger", "profil", 3.0)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(1200)

        # 7: isi kotak pesan (tanpa kirim) + gulir halaman
        print(f"[7/8] inspeksi kotak pesan ({sisa():.0f}s tersisa)")
        try:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(800)
            box = page.locator("#u-ai-input").first
            if await box.count() == 0:
                box = page.locator("textarea, [contenteditable='true']").first
            if await box.count() > 0:
                try:
                    await box.click(timeout=3000)
                    await box.type("Demo penelusuran oleh Myosa Agent", delay=35)
                except Exception:
                    await box.evaluate(
                        "e => { e.focus(); e.value='Demo penelusuran oleh Myosa Agent';"
                        " e.dispatchEvent(new Event('input',{bubbles:true})); }"
                    )
                print("  ✓ menulis contoh teks di kotak pesan")
                await page.wait_for_timeout(2500)
                await box.evaluate("e => { e.value=''; e.dispatchEvent(new Event('input',{bubbles:true})); }")
                print("  ✓ teks contoh dihapus (tidak dikirim)")
                await page.wait_for_timeout(1200)
            else:
                print("  - kotak pesan tidak ditemukan")
        except Exception as e:
            print(f"  - gagal kotak pesan: {type(e).__name__}")

        # 8: sisakan durasi dengan gerakan mouse halus
        print(f"[8/8] penutup ({sisa():.0f}s tersisa)")
        while sisa() > 6:
            await page.mouse.move(300, 300, steps=20)
            await page.mouse.move(900, 500, steps=20)
            await page.wait_for_timeout(600)
        await page.wait_for_timeout(int(min(5, sisa()) * 1000))

        print("menutup konteks & menyimpan video...")
        path = await page.video.path()
        await ctx.close()
        print("VIDEO:", path)


if __name__ == "__main__":
    asyncio.run(main())
