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

        async def dump(tag):
            ids = await page.evaluate(
                """()=>[...document.querySelectorAll('button')].map(b=>{
                    const r=b.getBoundingClientRect();
                    return (b.id||'∅')+'|'+(b.innerText||'').trim().slice(0,18)+'|'+Math.round(r.x)+','+Math.round(r.y);
                })"""
            )
            print(tag, ids)
            print("   ", "URL:", page.url)

        await dump("SEBELUM:")
        await page.locator("#u-top-explorer").evaluate("e=>e.click()")
        await page.wait_for_timeout(2500)
        await dump("SESUDAH-EXPLORER:")
        await page.screenshot(path="/root/Myosa-Agent/shots/eksplorer.png")
        await ctx.close()

asyncio.run(main())
