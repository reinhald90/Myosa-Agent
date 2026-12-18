import asyncio
from playwright.async_api import async_playwright

LANGKAH = [
    ("#u-drawer-toggle", "tombol Menu"),
    ("#u-profile-trigger", "profil myosa"),
    (".u-sess-item", "riwayat obrolan"),
    ("#u-drawer-close", "tutup sidebar"),
    ("#u-list-open", "opsi chat"),
    ("#u-sheet-close", "tutup panel opsi"),
]


async def main():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            "/root/.myosa/browser/xeon", headless=True,
            viewport={"width": 1280, "height": 720},
            args=["--disable-dev-shm-usage", "--no-sandbox"])
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto("https://xeontecnology.online/", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3000)

        async def lapor(tag):
            info = await page.evaluate(
                """() => {
                    const out = [];
                    document.querySelectorAll('[class*=backdrop]').forEach(e => {
                        const s = getComputedStyle(e);
                        if (s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0) {
                            out.push({id: e.id || '', cls: (e.className || '').toString().slice(0, 24),
                                      tombol: [...e.querySelectorAll('button,[class*=close]')]
                                        .map(x => ((x.id || '') + '/' + (x.className || '')).toString().slice(0, 26)).slice(0, 8)});
                        }
                    });
                    return JSON.stringify(out);
                }"""
            )
            print(f"  [{tag}] {info}")

        for sel, nama in LANGKAH:
            n = await page.locator(sel).count()
            if not n:
                print(f"  ! {nama}: tidak ada")
                continue
            await page.locator(sel).first.evaluate("e => e.click()")
            await page.wait_for_timeout(1500)
            print(f"  > {nama}")
            await lapor(nama)
        await ctx.close()

asyncio.run(main())
