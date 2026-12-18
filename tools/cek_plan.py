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

        async def lapor(tag):
            r = await page.evaluate(
                """() => {
                    const out = [];
                    document.querySelectorAll('[id*=backdrop],[class*=backdrop],[class*=sheet],[class*=modal]').forEach(e => {
                        const s = getComputedStyle(e);
                        if (s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0) {
                            out.push({id: e.id || '', cls: (e.className || '').toString().slice(0, 26),
                                      tombol: [...e.querySelectorAll('button')]
                                        .map(b => (b.id || '') + '|' + (b.innerText || '').trim().slice(0, 12)).slice(0, 8)});
                        }
                    });
                    return JSON.stringify(out);
                }"""
            )
            print(tag, r)

        await page.locator("#u-list-open").evaluate("e => e.click()")
        await page.wait_for_timeout(1500)
        await lapor("PANEL:")
        await page.locator("#u-sheet-plan").evaluate("e => e.click()")
        await page.wait_for_timeout(2500)
        await lapor("SETELAH PAKET AI:")

        # coba semua kandidat penutup
        for sel in ["#cult-close", "#u-sheet-close", "[class*=close]", "#plan-close"]:
            n = await page.locator(sel).count()
            print(f"  kandidat {sel}: {n}")
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(1200)
        await lapor("SETELAH ESC:")
        await ctx.close()

asyncio.run(main())
