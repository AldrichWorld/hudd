"""Phones held sideways: the shared screen gets the room it needs.
A desktop host shares their screen; phones join upright and sideways (iPhone 13, iPhone 14 Pro Max).
Sideways, the shared screen fills most of the height and width (thumbnails go to a narrow column on the right,
the members panel starts closed); upright, the layout is unchanged (thumbnails below)."""
import asyncio
import os
from playwright.async_api import async_playwright

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000")
ARGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required",
        "--auto-select-desktop-capture-source=Entire screen"]
BOX = """(s) => { const e = document.querySelector(s); if (!e || !e.offsetParent) return null; const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; }"""


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=ARGS)
        a = await (await b.new_context(permissions=["camera", "microphone"], viewport={"width": 1280, "height": 800})).new_page()
        await a.goto(BASE + "/"); await a.click("#newBtn"); await a.fill("#cNick", "Ana")
        await a.click("#createBtn"); await a.wait_for_url("**/r/*"); code = a.url.rsplit("/", 1)[1]
        await a.click("#pjBtn"); await a.wait_for_selector("#meeting:not(.hidden)")
        await a.click("#cScreen")
        for name in ("iPhone 13 landscape", "iPhone 14 Pro Max landscape", "iPhone 13"):
            dev = dict(pw.devices[name]); dev.pop("default_browser_type", None)
            p = await (await b.new_context(permissions=["camera", "microphone"], **dev)).new_page()
            await p.goto(f"{BASE}/r/{code}"); await p.fill("#pjNick", "Phone"); await p.click("#pjBtn"); await p.wait_for_selector("#meeting:not(.hidden)")
            await p.wait_for_function("[...document.querySelectorAll('.tile.screen video')].some(v => v.videoWidth > 0)", timeout=20000)
            await p.wait_for_timeout(500)
            W, H = await p.evaluate("[innerWidth, innerHeight]")
            t = await p.evaluate(BOX, ".tile.screen")
            assert t and await p.evaluate(BOX, ".panel") is None, (name, t)          # panel starts closed
            assert t[1] + t[3] <= H and t[0] + t[2] <= W, (name, t, W, H)            # on screen
            if W > H:
                strip = await p.evaluate(BOX, "#strip")
                assert t[3] >= 0.6 * H and t[2] >= 0.6 * W, (name, t, W, H)
                assert strip and strip[0] >= t[0] + t[2] - 1, (name, strip)            # thumbnails to the right
            else:
                assert t[3] >= 0.45 * H and t[2] >= 0.9 * W, (name, t, W, H)
            print(f"{name} {W}x{H}: shared screen {round(t[2])}x{round(t[3])}")
            await p.context.close()
        await b.close()
    print("LANDSCAPE OK")

asyncio.run(main())
