import asyncio
from playwright.async_api import async_playwright


async def main():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            "/root/.myosa/browser/xeon", headless=True,
            viewport={"width": 1280, "height": 720},
            args=["--disable-dev-shm-usage", "--no-sandbox"])
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto("https://xeontecnology.online/", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3000)

        await page.locator("#u-list-open").evaluate("e => e.click()")
        await page.wait_for_timeout(1500)
        await page.locator("#u-sheet-model").evaluate("e => e.click()")
        await page.wait_for_timeout(2000)

        info = await page.evaluate(
            """() => {
                const out = [];
                document.querySelectorAll('[class*=backdrop],[id*=backdrop]').forEach(e => {
                    const s = getComputedStyle(e);
                    if (s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0) {
                        out.push({id: e.id || '', cls: (e.className || '').toString().slice(0, 26),
                                  tutup: [...e.querySelectorAll('button,[class*=close],[id*=close]')]
                                    .map(x => ((x.id || '') + '/' + (x.className || '')).toString().slice(0, 30)).slice(0, 10)});
                    }
                });
                return JSON.stringify(out);
            }"""
        )
        print("BACKDROP AKTIF:", info)
        await ctx.close()

asyncio.run(main())
