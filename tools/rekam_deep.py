#!/usr/bin/env python3
"""Rekam penelusuran mendalam Cayle (2 menit): Explorer dalam + obrolan multi-turn.

Pemakaian:
    ./.venv-browser/bin/python tools/rekam_deep.py
Hasil: WebM di shots/, ringkasan percakapan di shots/obrolan-hasil.txt
"""
import asyncio
import os
import time

from playwright.async_api import async_playwright

PROFILE = "/root/.myosa/browser/xeon"
OUT_DIR = "/root/Myosa-Agent/shots"
URL = "https://xeontecnology.online/"

PESAN = [
    "Halo Cayle! Saya Myosa Agent. Dalam satu kalimat, apa kemampuan utamamu?",
    "Menarik. Lalu apa bedanya mode Chat dan mode Agent di aplikasi ini?",
    "Terakhir, beri satu tips singkat supaya pemakaian token lebih hemat.",
]


async def klik(page, selector, label, jeda=1.3):
    try:
        el = page.locator(selector).first
        if await el.count() == 0:
            print(f"  x {label}: tidak ada")
            return False
        await el.evaluate("e => { e.scrollIntoView({block:'center'}); e.click(); }")
        await page.wait_for_timeout(int(jeda * 1000))
        print(f"  v {label}")
        return True
    except Exception as e:
        print(f"  x {label}: {type(e).__name__}")
        return False


async def tutup_semua(page):
    """Tutup semua lapisan (backdrop) yang masih terbuka."""
    for _ in range(4):
        ada = await page.evaluate(
            """() => {
                const list = [...document.querySelectorAll('[class*=backdrop],[id*=backdrop]')]
                    .filter(e => { const s = getComputedStyle(e);
                                   return s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0; });
                return list.length;
            }"""
        )
        if not ada:
            return True
        for sel in ("#cult-close", "#u-sheet-close", ".u-sheet-close"):
            try:
                el = page.locator(sel).first
                if await el.count() > 0 and await el.is_visible():
                    await el.evaluate("e => e.click()")
                    await page.wait_for_timeout(800)
            except Exception:
                pass
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(500)
    return False


async def chat_text(page):
    try:
        return await page.locator(".u-chat-scroll").inner_text()
    except Exception:
        return ""


async def kirim(page, teks, label):
    """Isi kotak pesan, kirim, lalu tunggu balasan AI."""
    try:
        await tutup_semua(page)
        inp = page.locator("#u-ai-input")
        # pastikan sudah kembali ke tampilan chat
        if await inp.count() == 0:
            print("  ~ kotak pesan tidak ada, memulihkan tampilan chat")
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(700)
            for sel in ("#u-top-back", "#u-top-new"):
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        await el.evaluate("e => e.click()")
                        await page.wait_for_timeout(1600)
                        if await inp.count() > 0:
                            break
                except Exception:
                    pass
            await tutup_semua(page)
        await inp.wait_for(state="visible", timeout=15000)
        await inp.fill("")
        await inp.fill(teks)
        await page.wait_for_timeout(800)
        isi = await inp.input_value()
        if not isi.strip():
            print(f"  x {label}: kotak pesan tetap kosong")
            return None
        print(f"  > {label}: \"{teks[:55]}...\"")
        await klik(page, "#u-ai-send", "Kirim", 0.9)
        awal = await chat_text(page)
        for _ in range(24):
            await page.wait_for_timeout(1500)
            kini = await chat_text(page)
            if len(kini) > len(awal) + 25:
                for _ in range(4):
                    await page.wait_for_timeout(1000)
                    lebih = await chat_text(page)
                    if lebih == kini:
                        kini = lebih
                        break
                    kini = lebih
                return kini
        print(f"  ! {label}: balasan tak terdeteksi dalam batas waktu")
        return await chat_text(page)
    except Exception as e:
        print(f"  x {label}: {type(e).__name__}: {e}")
        return None


async def main():
    durasi = float(os.environ.get("DURASI", "120"))
    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()
    sisa = lambda: max(0.0, durasi - (time.time() - t0))
    log = []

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
        await page.wait_for_timeout(2800)
        await tutup_semua(page)
        if await page.locator(".u-drawer.open").count() > 0:
            await klik(page, "#u-drawer-close", "tutup sidebar", 1.0)

        print(f"[2] Explorer mendalam ({sisa():.0f}s)")
        await klik(page, "#u-top-explorer", "Explorer", 2.0)

        # ikon toolbar Explorer (hanya ada selama di mode Explorer)
        await klik(page, "#za-toggle-search", "ikon cari", 2.0)
        await tutup_semua(page)
        await klik(page, "#za-toggle-ssh", "ikon SSH", 2.2)
        await tutup_semua(page)
        await klik(page, "#za-toggle-term", "ikon terminal", 2.2)
        await tutup_semua(page)
        await klik(page, "#fs-refresh", "refresh daftar file", 1.5)
        await klik(page, "button.za-crumb:has-text('Workspace')", "breadcrumb Workspace", 1.5)
        await klik(page, "#za-fab-toggle", "tombol FAB", 1.8)
        await tutup_semua(page)

        # buka berkas, lalu tutup editornya
        await klik(page, "button.za-row-main:has-text('README.md')", "buka README.md", 2.6)
        isi_editor = await page.evaluate(
            "() => { const e=document.querySelector('#fs-editor, textarea, [contenteditable]');"
            " return e ? (e.value || e.innerText || '').slice(0, 80) : 'tidak-ada'; }"
        )
        print(f"  isi editor: {isi_editor!r}")
        await klik(page, "#fs-close-file", "tutup editor file", 1.6)
        await klik(page, "#u-top-back", "kembali ke chat", 2.0)

        print(f"[3] panel opsi & fitur ({sisa():.0f}s)")
        await klik(page, "#u-list-open", "Opsi Chat & Model", 1.8)
        # tiap sub-fitur butuh panel dibuka ulang (klik sub-fitur menutup panel)
        for sel, nama, jeda in (
            ("#u-sheet-skills", "Skill Agent", 2.0),
            ("#u-sheet-imggen", "Resolusi Gambar", 2.0),
            ("#u-toggle-websearch", "toggle Web Search", 1.8),
            ("#u-sheet-model", "Model AI Aktif", 2.0),
            ("#u-sheet-plan", "Paket AI", 2.0),
        ):
            await klik(page, "#u-list-open", "buka panel opsi", 1.4)
            await klik(page, sel, nama, jeda)
            await tutup_semua(page)
        await tutup_semua(page)

        print(f"[4] obrolan multi-turn dengan AI ({sisa():.0f}s)")
        tercapai = 0
        for i, t in enumerate(PESAN, 1):
            hasil = await kirim(page, t, f"pesan {i}")
            if hasil:
                tercapai = i
                log.append(f"--- PESAN {i} ---\nSaya: {t}\nAI: {hasil[-420:]}\n")
                print(f"  balasan {i} diterima")

        print(f"[5] penutup ({sisa():.0f}s)")
        pos = 0
        while sisa() > 4:
            await page.mouse.move(430, 330, steps=12)
            await page.mouse.wheel(0, 120 if pos % 2 == 0 else -120)
            pos += 1
            await page.wait_for_timeout(400)
            await page.mouse.move(930, 490, steps=12)
            await page.wait_for_timeout(400)
        await page.wait_for_timeout(int(min(3, sisa()) * 1000))

        path = await page.video.path()
        await ctx.close()
        print("VIDEO:", path)
        print(f"pesan berhasil: {tercapai}/{len(PESAN)}")
        open(os.path.join(OUT_DIR, "obrolan-hasil.txt"), "w").write("\n".join(log) or "(kosong)")


if __name__ == "__main__":
    asyncio.run(main())
