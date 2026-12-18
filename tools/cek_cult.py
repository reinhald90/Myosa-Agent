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

        await page.locator("#u-top-explorer").evaluate("e => e.click()")
        await page.wait_for_timeout(1800)

        for sel in ["#za-toggle-search", "#za-toggle-term"]:
            cek = await page.locator(sel).count()
            print(f"{sel} ada: {cek}")
            if cek:
                await page.locator(sel).evaluate("e => e.click()")
                await page.wait_for_timeout(1600)
            info = await page.evaluate(
                """() => {
                    const out = [];
                    document.querySelectorAll('[class*=backdrop]').forEach(e => {
                        const s = getComputedStyle(e);
                        if (s.display !== 'none' && s.visibility !== 'hidden') {
                            out.push({id: e.id || '', cls: (e.className || '').toString().slice(0, 26),
                                      tombol: [...e.querySelectorAll('button,[id*=close]')]
                                        .map(x => (x.id || x.className || '?').toString().slice(0, 22)).slice(0, 10)});
                        }
                    });
                    return JSON.stringify(out);
                }"""
            )
            print("   backdrop aktif:", info)
        await ctx.close()

asyncio.run(main())
