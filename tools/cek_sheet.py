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
        await page.wait_for_timeout(2000)
        info = await page.evaluate(
            """() => {
                const b = document.querySelector('#u-sheet-backdrop');
                const out = {
                    backdrop: b ? {cls: b.className,
                                   display: getComputedStyle(b).display,
                                   z: getComputedStyle(b).zIndex} : null
                };
                out.isi = [...document.querySelectorAll('#u-sheet-backdrop button, #u-sheet-backdrop [id]')]
                    .map(e => e.tagName + '#' + (e.id || '') + '|' + (e.innerText || '').trim().slice(0, 18))
                    .slice(0, 25);
                return JSON.stringify(out);
            }"""
        )
        print("PANEL:", info)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(1200)
        st = await page.evaluate(
            """() => {
                const b = document.querySelector('#u-sheet-backdrop');
                return JSON.stringify({after_esc: b ? getComputedStyle(b).display : 'none-elem'});
            }"""
        )
        print("SETELAH ESC:", st)
        await ctx.close()

asyncio.run(main())
