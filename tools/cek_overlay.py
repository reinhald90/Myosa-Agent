import asyncio
from playwright.async_api import async_playwright

AKSI = ["#u-list-open"]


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
            r = await page.evaluate(
                """() => {
                    const out = [];
                    document.querySelectorAll('[class*=backdrop],[class*=overlay]').forEach(e => {
                        const s = getComputedStyle(e);
                        if (s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0) {
                            out.push({id: e.id || '', cls: (e.className || '').toString().slice(0, 30),
                                      display: s.display, z: s.zIndex});
                        }
                    });
                    return JSON.stringify(out);
                }"""
            )
            print(tag, r)

        await lapor("AWAL:")
        for sel in AKSI:
            await page.locator(sel).evaluate("e => e.click()")
            await page.wait_for_timeout(1800)
            await lapor(f"SETELAH {sel}:")
            # cari tombol tutup di dalam backdrop
            info = await page.evaluate(
                """() => {
                    const bd = [...document.querySelectorAll('[class*=backdrop]')]
                        .filter(e => getComputedStyle(e).display !== 'none');
                    return JSON.stringify(bd.map(b => ({
                        id: b.id,
                        tombol: [...b.querySelectorAll('button')]
                            .map(x => (x.id || '') + '|' + (x.innerText || '').trim().slice(0, 14)),
                        adaEscape: !!b.querySelector('[id*=close],[class*=close]')
                    })));
                }"""
            )
            print("   detail:", info)
        await ctx.close()

asyncio.run(main())
