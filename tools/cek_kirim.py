import asyncio
from playwright.async_api import async_playwright

PESAN = "Halo Cayle! Saya Myosa Agent. Balas satu kalimat singkat."


async def main():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            "/root/.myosa/browser/xeon", headless=True,
            viewport={"width": 1280, "height": 720},
            args=["--disable-dev-shm-usage", "--no-sandbox"])
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto("https://xeontecnology.online/", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3500)

        backdrop = await page.evaluate(
            "() => [...document.querySelectorAll('[class*=backdrop]')]"
            ".filter(e=>getComputedStyle(e).display!=='none').map(e=>e.id)"
        )
        print("backdrop aktif:", backdrop)

        inp = page.locator("#u-ai-input")
        print("input count:", await inp.count(), "| visible:", await inp.is_visible())
        await inp.click(timeout=8000)
        await page.wait_for_timeout(500)
        aktif = await page.evaluate("() => document.activeElement && document.activeElement.id")
        print("elemen aktif:", aktif)
        await inp.fill(PESAN)
        await page.wait_for_timeout(600)
        print("nilai setelah fill:", repr(await inp.input_value()))
        await page.keyboard.type(" OK", delay=30)
        print("nilai setelah keyboard:", repr(await inp.input_value()))
        await ctx.close()

asyncio.run(main())
