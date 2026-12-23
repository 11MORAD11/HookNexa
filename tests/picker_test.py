# "Pick from the page" (extension/content.js) in Chromium: the picker highlights what is under the pointer, never lets
# the click reach the page, and the chooser card asks Video/Sound -> Whole/Part (with times) before downloading.
# Run: python3 tests/picker_test.py
import asyncio, os, sys
from playwright.async_api import async_playwright
CS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "extension", "content.js"), encoding="utf-8").read() \
       .replace('mode: "closed"', 'mode: "open"')   # open shadow roots only so the test can look inside
STUB = """window.__sent = []; window.__listeners = []; window.__pageClicks = 0;
window.chrome = { runtime: { id: "x", getURL: (f) => "data:," + f, sendMessage: async (m) => { window.__sent.push(m); return { ok: true }; }, onMessage: { addListener: (f) => window.__listeners.push(f) } } };
window.__push = (msg) => window.__listeners.forEach((f) => f(msg, {}, () => {}));
window.__roots = () => [...document.querySelectorAll('*')].filter((e) => e.shadowRoot).map((e) => e.shadowRoot);"""
PAGE = """<html><body style='margin:0;height:1400px' onclick='window.__pageClicks++'>
<img id='pic' src='data:image/gif;base64,R0lGODlhAQABAAAAACw=' style='position:absolute;left:40px;top:80px;width:300px;height:200px'>
<video id='vid' style='position:absolute;left:400px;top:80px;width:400px;height:225px;background:#000'></video>
<div style='position:absolute;left:400px;top:80px;width:400px;height:225px'></div>
<a id='lnk' href='https://example.com/watch/1' style='position:absolute;left:40px;top:340px;font-size:20px'>a video page</a></body></html>"""
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra))); fails += not cond

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1000, "height": 700})
        await pg.set_content(PAGE)
        await pg.evaluate("() => Object.defineProperty(document.getElementById('vid'), 'duration', { get: () => 120 })")
        await pg.evaluate("() => Object.defineProperty(document.getElementById('vid'), 'currentTime', { get: () => 30, set: () => {} })")
        await pg.add_script_tag(content=STUB); await pg.add_script_tag(content=CS)
        tag = lambda: pg.evaluate("() => { for (const r of __roots()) { const t = r.querySelector('.tag'); if (t) return t.style.display === 'none' ? '' : t.textContent; } return null; }")
        box = lambda: pg.evaluate("() => { for (const r of __roots()) { const b = r.querySelector('.box'); if (b) return b.style.display === 'none' ? null : [parseInt(b.style.left), parseInt(b.style.top), parseInt(b.style.width), parseInt(b.style.height)]; } return null; }")
        sent = lambda: pg.evaluate("window.__sent")

        await pg.evaluate("__push({ q: 'hooknexa-pick', lang: 'en' })")
        ok("pick mode: a hint bar at the top", await pg.evaluate("() => __roots().some((r) => r.querySelector('.bar'))"))
        cur = "() => { const e = document.elementFromPoint(500, 400); return e ? getComputedStyle(e).cursor : ''; }"
        ok("pick mode: crosshair pointer (on HookNexa's own layer)", await pg.evaluate(cur) == "crosshair")
        ok("pick mode: nothing added to the page's own styles (the page can't tell from its CSS)",
           await pg.evaluate("() => [...document.querySelectorAll('style')].filter((s) => !s.closest('hooknexa-pick')).length") == 0)
        await pg.mouse.move(150, 150); await pg.wait_for_timeout(120)
        ok("hover a picture: 'Image' and a box around it", await tag() == "Image" and (await box() or [0])[0] in range(35, 40), await box())
        await pg.mouse.move(600, 190); await pg.wait_for_timeout(120)
        ok("hover a video under a transparent layer: 'Video'", await tag() == "Video", await tag())
        await pg.mouse.move(60, 352); await pg.wait_for_timeout(120)
        ok("hover a link: 'Link'", await tag() == "Link", await tag())
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(100)
        ok("Esc leaves pick mode (and tells the other frames)", await box() is None and await tag() is None and {"q": "hooknexa-pick-end"} in await sent())

        await pg.evaluate("__push({ q: 'hooknexa-pick', lang: 'en' })")
        await pg.mouse.move(600, 190); await pg.wait_for_timeout(100)
        await pg.mouse.click(600, 190); await pg.wait_for_timeout(150)
        picked = [m for m in await sent() if m.get("q") == "hooknexa-picked"]
        ok("click picks the video (its length and where it is playing go along)", picked and picked[-1]["kind"] == "video" and picked[-1]["duration"] == 120 and picked[-1]["at"] == 30, picked)
        ok("the page never got that click", await pg.evaluate("window.__pageClicks") == 0)
        ok("pick mode ended after the pick", await box() is None and await pg.evaluate(cur) != "crosshair")
        # a click the page makes up (not the user's) never picks anything
        await pg.evaluate("__push({ q: 'hooknexa-pick', lang: 'en' })"); await pg.wait_for_timeout(50)
        n0 = len([m for m in await sent() if m.get("q") == "hooknexa-picked"])
        await pg.evaluate("() => document.getElementById('pic').dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: 150, clientY: 150, button: 0 }))"); await pg.wait_for_timeout(100)
        ok("a synthetic click from the page does not pick", len([m for m in await sent() if m.get("q") == "hooknexa-picked"]) == n0 and await pg.evaluate(cur) == "crosshair")
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(50)
        # a right-click the page makes up never replaces what the user right-clicked
        await pg.mouse.click(150, 150, button="right"); await pg.wait_for_timeout(50)
        await pg.evaluate("() => document.getElementById('lnk').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, clientX: 60, clientY: 352 }))")
        await pg.evaluate("() => new Promise((r) => __listeners.forEach((f) => f({ q: 'hooknexa-target' }, {}, (v) => { window.__target = v; r(); })))")
        tgt = await pg.evaluate("window.__target")
        ok("a synthetic right-click from the page doesn't replace the user's (still the picture)", tgt and (tgt.get("media") or {}).get("kind") == "image", tgt)

        # the chooser: Video -> Whole
        await pg.evaluate("__push({ q: 'hooknexa-choose', id: 'c1', p: { lang: 'en', duration: 120, at: 30, title: 'Clip' } })"); await pg.wait_for_timeout(200)
        q = lambda: pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) return [c.querySelector('.name').textContent, c.querySelector('.a').textContent, c.querySelector('.b').textContent]; } return null; }")
        ok("asks: Video or Audio only", (await q()) == ["What do you want to download?", "Video", "Audio only"], await q())
        ok("...or a GIF", await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) return !c.querySelector('.c').hidden && c.querySelector('.c').textContent === 'GIF'; } }"))
        await pg.evaluate("() => { for (const r of __roots()) { const c = r.querySelector('.card.choose'); if (c) c.querySelector('.a').click(); } }")
        ok("then asks: Whole or Part", (await q()) == ["All of it or a part?", "All of it", "A part"], await q())
        await pg.evaluate("() => { for (const r of __roots()) { const c = r.querySelector('.card.choose'); if (c) c.querySelector('.a').click(); } }")
        go = [m for m in await sent() if m.get("q") == "hooknexa-go"]
        ok("Video + Whole -> download the whole video", go and go[-1] == {"q": "hooknexa-go", "id": "c1", "kind": "video", "section": None}, go)

        # Audio only -> Part, times filled in from where the video was playing, then edited
        await pg.evaluate("__push({ q: 'hooknexa-choose', id: 'c2', p: { lang: 'ar', duration: 120, at: 30, title: 'Clip' } })"); await pg.wait_for_timeout(200)
        click = lambda sel: pg.evaluate("(s) => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) c.querySelector(s).click(); } }", sel)
        await click(".b"); await click(".b")
        vals = await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) return [c.querySelector('.from').value, c.querySelector('.to').value, c.querySelector('.l1').textContent]; } }")
        ok("part: starts where the video is playing (0:30 -> 1:00), Arabic labels", vals == ["0:30", "1:00", "من"], vals)
        await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) { c.querySelector('.from').value = '0:35'; c.querySelector('.to').value = '0:20'; } } }")
        await click(".ok"); await pg.wait_for_timeout(100)
        err = await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) return c.querySelector('.msg').textContent; } }")
        ok("end before start: a message, nothing sent", err and not [m for m in await sent() if m.get("id") == "c2"], err)
        await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) c.querySelector('.to').value = '1:40'; } }")
        await click(".ok")
        go = [m for m in await sent() if m.get("id") == "c2"]
        ok("Audio only + Part 0:35-1:40 -> section 35 s to 100 s", go and go[-1]["kind"] == "audio" and go[-1]["section"] == {"start": 35, "end": 100}, go)

        await pg.evaluate("__push({ q: 'hooknexa-choose', id: 'c3', p: { lang: 'en', audioOnly: true, duration: 0, at: 0, title: 'Podcast' } })"); await pg.wait_for_timeout(200)
        ok("an audio element: no Video/Audio question, straight to Whole/Part", (await q()) == ["All of it or a part?", "All of it", "A part"], await q())

        # GIF from the right-click menu: straight to the times, 5 seconds from where it is playing
        await pg.evaluate("__push({ q: 'hooknexa-choose', id: 'c4', p: { lang: 'en', gif: true, part: true, duration: 120, at: 30, title: 'Clip' } })"); await pg.wait_for_timeout(200)
        vals = await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) return [c.querySelector('.name').textContent, c.querySelector('.from').value, c.querySelector('.to').value, c.querySelector('.ok').textContent]; } }")
        ok("GIF: straight to which part (0:30 -> 0:35)", vals == ["Which part becomes the GIF?", "0:30", "0:35", "Make the GIF"], vals)
        await click(".ok")
        go = [m for m in await sent() if m.get("id") == "c4"]
        ok("GIF: kind gif, 30-35 s", go and go[-1]["kind"] == "gif" and go[-1]["section"] == {"start": 30, "end": 35}, go)
        # Part from the right-click menu: asks video or sound, then straight to the times (no "whole or part")
        await pg.evaluate("__push({ q: 'hooknexa-choose', id: 'c5', p: { lang: 'en', part: true, duration: 120, at: 0, title: 'Clip' } })"); await pg.wait_for_timeout(200)
        await click(".a")
        vals = await pg.evaluate("() => { for (const r of __roots()) { const c = [...r.querySelectorAll('.card.choose:not(.out)')].pop(); if (c) return [c.querySelector('.name').textContent, c.querySelector('.range').hidden]; } }")
        ok("Part (menu): Video, then straight to the times", vals == ["Which part?", False], vals)

        # a sticker held in page memory (blob:): the page script reads its bytes
        b64 = await pg.evaluate("""async () => {
            const gif = Uint8Array.from(atob('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'), (c) => c.charCodeAt(0));
            const u = URL.createObjectURL(new Blob([gif], { type: 'image/gif' }));
            return await new Promise((res) => window.__listeners.forEach((f) => f({ q: 'hooknexa-blob', url: u }, {}, (r) => res(r && r.data))));
        }""")
        ok("blob: sticker is read as bytes (base64)", b64 == "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7", b64)
        notpic = await pg.evaluate("""async () => {
            const u = URL.createObjectURL(new Blob(['<script>x</script>'], { type: 'text/html' }));
            return await new Promise((res) => window.__listeners.forEach((f) => f({ q: 'hooknexa-blob', url: u }, {}, (r) => res(r))));
        }""")
        ok("blob: anything that isn't a picture is refused", notpic == {}, notpic)
        # the lazy page script: only stub.js is on the page; the full script comes after the right-click and still knows
        # what was right-clicked (the picture, through its transparent layer)
        pg = await b.new_page(viewport={"width": 1000, "height": 700})
        await pg.set_content(PAGE)
        STUBJS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "extension", "stub.js"), encoding="utf-8").read()
        await pg.add_script_tag(content=STUB); await pg.add_script_tag(content=STUBJS)
        ok("stub: no listener for the extension's messages (the full script is put in when needed)", await pg.evaluate("window.__listeners.length") == 0)
        await pg.mouse.click(150, 150, button="right"); await pg.wait_for_timeout(50)
        await pg.evaluate("() => document.getElementById('lnk').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, clientX: 60, clientY: 352 }))")
        await pg.add_script_tag(content=CS)
        tgt = await pg.evaluate("() => new Promise((r) => __listeners.forEach((f) => f({ q: 'hooknexa-target' }, {}, r)))")
        ok("stub + full script put in later: the right-clicked picture is found (a made-up right-click doesn't count)", tgt and (tgt.get("media") or {}).get("kind") == "image", tgt)
        await b.close()
    print("ALL PASSED" if not fails else "%d FAILED" % fails)
    sys.exit(1 if fails else 0)
asyncio.run(main())
