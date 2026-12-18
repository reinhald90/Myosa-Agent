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

        async def dump(tag):
            r = await page.evaluate(
                """() => ({
                    url: location.href,
                    tombol: [...document.querySelectorAll('button')]
                        .filter(b => { const r = b.getBoundingClientRect(); return r.width > 4; })
                        .map(b => (b.id || '∅') + '|' + (b.innerText || '').trim().slice(0, 18))
                        .slice(0, 22),
                    adaInput: !!document.querySelector('#u-ai-input')
                })"""
            )
            print(tag, r)

        await dump("AWAL")
        await page.locator("#u-top-explorer").evaluate("e => e.click()")
        await page.wait_for_timeout(1800)
        await dump("EXPLORER")

        # klik README.md
        row = page.locator("button.za-row-main").first
        if await row.count():
            await row.evaluate("e => e.click()")
            await page.wait_for_timeout(2500)
            await dump("SETELAH README")
        await page.screenshot(path="/root/Myosa-Agent/shots/readme-klik.png")

        # coba kembali
        for sel in ["#u-top-back", ".za-crumb", "#za-back", "[class*=crumb]"]:
            n = await page.locator(sel).count()
            print(f"  {sel}: {n}")
        await ctx.close()

asyncio.run(main())
