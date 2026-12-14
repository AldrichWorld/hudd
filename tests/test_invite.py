"""Inviting people: newcomers are told to send the meeting link out.
- The start-a-meeting dialog says the next step is sending the link.
- Alone in a meeting, a card in the middle shows the link. On a computer its main button copies the invitation;
  "Copy link" copies just the link. The top-bar Invite button shows its label on phones too.
- When someone else joins, the card goes away and does not come back by itself.
- On a phone the main button (and the top-bar button) opens the system share sheet with the invitation;
  cancelling the sheet does nothing. The card fits on an upright and a sideways phone, and can be closed."""
import asyncio
import os
from playwright.async_api import async_playwright

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000")
ARGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"]
BOX = """(s) => { const e = document.querySelector(s); if (!e || !e.offsetParent) return null; const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; }"""
SHARE = """window.__shares = []; window.__abort = false;
  Object.defineProperty(navigator, 'share', { configurable: true, value: (d) => {
    if (window.__abort) return Promise.reject(new DOMException('cancelled', 'AbortError'));
    window.__shares.push(d); return Promise.resolve(); } });"""
CARD_ON = "!document.querySelector('#inviteCard').classList.contains('hidden')"


async def start(p, name):
    await p.goto(BASE + "/"); await p.click("#newBtn"); await p.fill("#cNick", name)
    await p.click("#createBtn"); await p.wait_for_url("**/r/*")
    await p.click("#pjBtn"); await p.wait_for_selector("#meeting:not(.hidden)")
    return p.url.rsplit("/", 1)[1].split("?")[0]


def fits(box, W, H):
    return box and box[0] >= -0.5 and box[1] >= -0.5 and box[0] + box[2] <= W + 0.5 and box[1] + box[3] <= H + 0.5


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=ARGS)
        # ---- computer: copy ----
        ca = await b.new_context(permissions=["camera", "microphone", "clipboard-read", "clipboard-write"], viewport={"width": 1280, "height": 800})
        a = await ca.new_page()
        await a.goto(BASE + "/"); await a.click("#newBtn")
        hint = await a.text_content("#newBox .next-hint")
        assert hint and hint == await a.evaluate("I18N.t('home.nextHint')"), hint
        code = await start(a, "Ana")
        await a.wait_for_function(CARD_ON)
        link = await a.text_content("#invLink")
        assert link.endswith("/r/" + code), link
        assert await a.text_content("#invSendLbl") == await a.evaluate("I18N.t('inv.copy')")
        await a.click("#invSend")
        clip = await a.evaluate("navigator.clipboard.readText()")
        assert link in clip, clip
        await a.click("#invCopy")
        assert await a.evaluate("navigator.clipboard.readText()") == link
        print("computer: card shown alone, copies invitation and link")
        # someone joins: the card goes away and stays away
        cb = await b.new_context(permissions=["camera", "microphone"], viewport={"width": 1280, "height": 800})
        g = await cb.new_page()
        await g.goto(f"{BASE}/r/{code}"); await g.fill("#pjNick", "Bo"); await g.click("#pjBtn"); await g.wait_for_selector("#meeting:not(.hidden)")
        await a.wait_for_function("!(" + CARD_ON + ")", timeout=10000)
        assert not await g.evaluate(CARD_ON)
        await cb.close()
        await a.wait_for_timeout(5000)  # Bo has left
        assert not await a.evaluate(CARD_ON)
        print("someone joined: card hidden, not shown again after they left")
        await ca.close()

        # ---- phones: share sheet ----
        for name in ("iPhone 13", "iPhone 13 landscape"):
            dev = dict(pw.devices[name]); dev.pop("default_browser_type", None)
            c = await b.new_context(permissions=["camera", "microphone"], **dev)
            await c.add_init_script(SHARE)
            p = await c.new_page()
            code = await start(p, "Momo")
            await p.wait_for_function(CARD_ON)
            W, H = await p.evaluate("[innerWidth, innerHeight]")
            for sel in (".invite-card", "#invSend", "#invCopy", "#invClose"):
                assert fits(await p.evaluate(BOX, sel), W, H), (name, sel, await p.evaluate(BOX, sel), W, H)
            inv = await p.evaluate(BOX, "#mInvite")
            assert fits(inv, W, H) and await p.evaluate("getComputedStyle(document.querySelector('#mInvite span')).display") != "none"
            assert (await p.text_content("#mInvite")).strip() == await p.evaluate("I18N.t('m.inviteBtn')")
            assert await p.text_content("#invSendLbl") == await p.evaluate("I18N.t('inv.send')")
            await p.click("#invSend")
            shares = await p.evaluate("window.__shares")
            assert len(shares) == 1 and f"/r/{code}" in shares[0]["text"], shares
            await p.click("#mInvite")
            assert len(await p.evaluate("window.__shares")) == 2
            # cancelling the share sheet: nothing else happens (no copy toast)
            await p.evaluate("window.__abort = true; document.querySelectorAll('.toast').forEach(t => t.remove())")
            await p.click("#invSend"); await p.wait_for_timeout(300)
            assert await p.evaluate("document.querySelectorAll('.toast').length") == 0
            await p.click("#invClose")
            await p.wait_for_function("!(" + CARD_ON + ")")
            print(f"{name} {W}x{H}: card fits, share sheet with the invitation, closable")
            await c.close()
        await b.close()
    print("INVITE OK")

asyncio.run(main())
