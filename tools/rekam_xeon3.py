#!/usr/bin/env python3
"""Rekam penelusuran Cayle 60 detik: SEMUA tombol diklik + chat nyata ke AI.

Pemakaian:
    ./.venv-browser/bin/python tools/rekam_xeon3.py
"""
import asyncio
import os
import time

from playwright.async_api import async_playwright

PROFILE = "/root/.myosa/browser/xeon"
OUT_DIR = "/root/Myosa-Agent/shots"
URL = "https://xeontecnology.online/"
PESAN = "Halo Cayle! Saya Myosa Agent sedang menguji tombol dan obrolan. Balas satu kalimat singkat ya."


async def klik(page, selector, label, jeda=1.4):
    try:
        el = page.locator(selector).first
        if await el.count() == 0:
            print(f"  x {label}: elemen tidak ada")
            return False
        await el.evaluate("e => { e.scrollIntoView({block:'center'}); e.click(); }")
        await page.wait_for_timeout(int(jeda * 1000))
        print(f"  v klik {label}")
        return True
    except Exception as e:
        print(f"  x {label}: {type(e).__name__}")
        return False


async def chat_text(page):
    try:
        return await page.locator(".u-chat-scroll").inner_text()
    except Exception:
        return ""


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

        print("[1] buka aplikasi")
        await page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3000)
        if await page.locator(".u-drawer.open").count() > 0:
            await klik(page, "#u-drawer-close", "tutup sidebar", 1.0)
        await page.wait_for_timeout(1200)

        print(f"[2] Explorer + isinya ({sisa():.0f}s)")
        await klik(page, "#u-top-explorer", "Explorer", 2.0)
        await klik(page, "button:has-text('Workspace')", "Workspace", 1.2)
        await klik(page, "#za-toggle-search", "ikon cari di Explorer", 1.2)
        await klik(page, "#za-toggle-term", "ikon terminal", 1.2)
        await klik(page, "#fs-refresh", "refresh daftar file", 1.2)
        await klik(page, "#u-top-back", "kembali ke chat", 1.8)

        print(f"[3] Chat Baru & opsi model ({sisa():.0f}s)")
        await klik(page, "#u-top-new", "Chat Baru", 1.6)
        await klik(page, "#u-list-open", "Opsi Chat & Model", 2.0)
        # panel ini TIDAK tertutup oleh Escape: tutup lewat tombol X-nya
        await klik(page, "#u-sheet-model", "Model AI Aktif", 1.6)
        await klik(page, "#cult-close", "tutup panel model", 1.4)
        await klik(page, "#u-sheet-close", "tutup panel opsi", 1.4)
        tetap = await page.evaluate(
            "() => { const b=document.querySelector('#u-sheet-backdrop');"
            " return b ? getComputedStyle(b).display : 'tidak-ada'; }"
        )
        print(f"  panel setelah ditutup: {tetap}")

        print(f"[4] sidebar: profil & riwayat ({sisa():.0f}s)")
        await klik(page, "#u-drawer-toggle", "tombol Menu", 1.4)
        await klik(page, "#u-profile-trigger", "menu profil myosa", 1.8)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(900)
        await klik(page, ".u-sess-item", "riwayat obrolan", 1.6)
        await klik(page, "#u-drawer-close", "tutup sidebar", 1.2)

        print(f"[5] ketik & kirim pesan ke AI ({sisa():.0f}s)")
        before = await chat_text(page)
        ok_chat = False
        jawab = ""
        try:
            inp = page.locator("#u-ai-input")
            await inp.fill("")
            await inp.fill(PESAN)
            await page.wait_for_timeout(900)
            terketik = await inp.input_value()
            print(f"  terketik: {terketik[:60]}...")
            await klik(page, "#u-ai-send", "tombol Kirim", 0.8)
            for i in range(22):
                await page.wait_for_timeout(1800)
                now = await chat_text(page)
                if PESAN[:40] in now and len(now) > len(before) + 20:
                    ok_chat = True
                    jawab = now
                    # tunggu balasan AI masuk
                    for _ in range(6):
                        await page.wait_for_timeout(1500)
                        jawab = await chat_text(page)
                        if "GPT-" in jawab or "detik" in jawab:
                            break
                    break
            print("  chat terkirim:", ok_chat)
            if jawab:
                print("  isi terakhir:", jawab[-320:].replace("\n", " | "))
        except Exception as e:
            print(f"  x chat: {type(e).__name__}: {e}")

        print(f"[6] penutup ({sisa():.0f}s)")
        pos = 0
        while sisa() > 4:
            await page.mouse.move(420, 320, steps=15)
            await page.mouse.wheel(0, 130 if pos % 2 == 0 else -130)
            pos += 1
            await page.wait_for_timeout(430)
            await page.mouse.move(940, 500, steps=15)
            await page.wait_for_timeout(430)
        await page.wait_for_timeout(int(min(3, sisa()) * 1000))

        path = await page.video.path()
        await ctx.close()
        print("VIDEO:", path)
        open("/root/Myosa-Agent/shots/chat-hasil.txt", "w").write(jawab or "(kosong)")


if __name__ == "__main__":
    asyncio.run(main())
