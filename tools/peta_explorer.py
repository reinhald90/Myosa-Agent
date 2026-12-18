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
        await page.wait_for_timeout(3500)

        await page.locator("#u-top-explorer").evaluate("e => e.click()")
        await page.wait_for_timeout(2000)

        isi = await page.evaluate(
            """() => {
                const out = {tombol: [], item: [], panel: []};
                document.querySelectorAll('button').forEach(b => {
                    const r = b.getBoundingClientRect();
                    if (r.width < 4) return;
                    const t = (b.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 26);
                    out.tombol.push({id: b.id || '', cls: (b.className || '').toString().slice(0, 26),
                                     txt: t, xy: [Math.round(r.x), Math.round(r.y)]});
                });
                document.querySelectorAll('[class*=file],[class*=tree],[class*=node],li').forEach(e => {
                    const t = (e.innerText || '').trim().replace(/\\s+/g, ' ');
                    if (t && t.length < 60 && e.querySelector('*') === null || (t && t.length < 45)) {
                        out.item.push({tag: e.tagName, cls: (e.className || '').toString().slice(0, 26),
                                       txt: t.slice(0, 45)});
                    }
                });
                return JSON.stringify({tombol: out.tombol.slice(0, 26), item: out.item.slice(0, 26)});
            }"""
        )
        print("EXPLORER:", isi)
        await page.screenshot(path="/root/Myosa-Agent/shots/expl-dalam.png")
        await ctx.close()

asyncio.run(main())
