# What a right-click on Instagram picks (extension/content.js) on Instagram-like pages, in Chromium (Playwright).
# Pages are served at real instagram.com addresses by Playwright itself (nothing goes to the internet).
# Run: python3 tests/instagram_test.py
import asyncio, os, sys
from playwright.async_api import async_playwright
CS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "extension", "content.js"), encoding="utf-8").read()
STUB = """window.__listeners = []; window.chrome = { runtime: { id: "x", getURL: (f) => "data:," + f, sendMessage: async () => ({ ok: true }), onMessage: { addListener: (f) => window.__listeners.push(f) } } };
window.__ask = (msg) => new Promise((r) => window.__listeners.forEach((f) => f(msg, {}, r)));"""

def bars(fills, how="width", left=400, width=400, top=28):
    segs = ""
    for f in fills:
        inner = {"width": "width:%d%%" % f, "scale": "width:100%%;transform:scaleX(%.2f);transform-origin:left" % (f / 100),
                 "slide": "width:100%%;transform:translateX(%d%%)" % (f - 100)}[how]
        segs += '<div style="flex:1;height:2px;background:#555;overflow:hidden"><div style="height:100%%;background:#fff;%s"></div></div>' % inner
    return '<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:2px;display:flex;gap:4px">%s</div>' % (left + 8, top, width - 16, segs)

def story_page(fills, how="width"):
    return ("<html><body style='margin:0;background:#111'><section>"
            # a neighbour's preview on the left, with its own bars (must be ignored)
            "<div style='position:absolute;left:40px;top:200px;width:180px;height:320px;background:#222'></div>" + bars([60, 0], left=40, width=180, top=206) +
            "<div style='position:absolute;left:400px;top:20px;width:400px;height:700px;background:#000'>"
            "<video id='v' style='position:absolute;left:0;top:30px;width:400px;height:660px'></video>"
            "<div id='layer' style='position:absolute;left:0;top:30px;width:400px;height:660px'></div></div>" + bars(fills, how) +
            "</section></body></html>")

POST = """<html><body style='margin:0'><main><div role='dialog' style='position:absolute;left:100px;top:40px;width:500px;height:600px'>
<img id='ph' src='data:image/gif;base64,R0lGODlhAQABAAAAACw=' style='width:100px;height:100px'>
<div id='slide' style='position:absolute;left:0;top:0;width:500px;height:500px;background:#333'></div>
<div style='position:absolute;left:220px;top:520px;display:flex;gap:4px'>
<div style='width:6px;height:6px;border-radius:3px;background:#999;opacity:.4'></div><div style='width:6px;height:6px;border-radius:3px;background:#0095f6;opacity:1'></div>
<div style='width:6px;height:6px;border-radius:3px;background:#999;opacity:.4'></div></div></div></main></body></html>"""

FEED = """<html><body><article><div id='m' style='width:400px;height:400px;background:#333'></div>
<a href='/someone/p/CODE123/'>2h</a></article></body></html>"""

fails = 0
def ok(name, got, want):
    global fails
    good = got == want
    print(("PASS " if good else "FAIL ") + name + ("" if good else "   got %r want %r" % (got, want))); fails += not good

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1200, "height": 800})
        html = {}
        await pg.route("https://www.instagram.com/**", lambda r: r.fulfill(body=html["now"], content_type="text/html"))
        async def load(url, body):
            html["now"] = body
            await pg.goto(url)
            await pg.add_script_tag(content=STUB); await pg.add_script_tag(content=CS)
        async def rclick(sel):
            # a real right-click (the page script ignores made-up ones) at the middle of the element
            xy = await pg.evaluate("""(sel) => { const r = document.querySelector(sel).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }""", sel)
            await pg.mouse.click(xy[0], xy[1], button="right")
        ask = lambda frm="menu": pg.evaluate("(f) => window.__ask({ q: 'hooknexa-target', from: f }).then((r) => r.url)", frm)

        for how in ("width", "scale", "slide"):
            await load("https://www.instagram.com/stories/someone/", story_page([100, 100, 40, 0], how))
            await rclick("#layer")
            ok("story: the 3rd of 4 is on screen (bars drawn by %s)" % how, await ask(), "https://www.instagram.com/stories/someone/#hooknexa-item=3")

        await load("https://www.instagram.com/stories/someone/", story_page([0]))
        await rclick("#layer")
        ok("story: an account with one story", await ask(), "https://www.instagram.com/stories/someone/#hooknexa-item=1")

        await load("https://www.instagram.com/stories/someone/", story_page([100, 100, 0, 0]))
        await rclick("#layer")
        ok("story: paused at the very start of the 3rd", await ask(), "https://www.instagram.com/stories/someone/#hooknexa-item=3")

        await load("https://www.instagram.com/stories/someone/3555/", story_page([100, 100, 40, 0]))
        await rclick("#layer")
        # the story moves on while the menu is open: the right-click's story still wins
        await pg.evaluate("() => document.querySelectorAll('section > div:last-child > div > div')[2].style.width = '100%'")
        ok("story: what was on screen at the right-click, even if it moved on", await ask(), "https://www.instagram.com/stories/someone/#hooknexa-item=3")

        await load("https://www.instagram.com/stories/someone/3555/", story_page([100, 100, 100, 100]))
        await rclick("#layer")
        ok("story: bars unreadable -> the story's own id from the address", await ask(), "https://www.instagram.com/stories/someone/3555/")

        await load("https://www.instagram.com/stories/highlights/1789/", story_page([100, 30, 0]))
        await rclick("#layer")
        ok("highlight: the 2nd of 3", await ask(), "https://www.instagram.com/stories/highlights/1789/#hooknexa-item=2")

        await load("https://www.instagram.com/stories/someone/", story_page([100, 100, 40, 0]))
        await rclick("#layer")
        await pg.evaluate("() => document.querySelectorAll('section > div:last-child > div > div')[2].style.width = '100%'")
        await pg.evaluate("() => document.querySelectorAll('section > div:last-child > div > div')[3].style.width = '10%'")
        ok("toolbar button: the story on screen now (not an old right-click)", await ask("page"), "https://www.instagram.com/stories/someone/#hooknexa-item=4")

        await load("https://www.instagram.com/someone/p/ABCDEFGHIJK/", POST)
        await rclick("#slide")
        ok("post page in the newer link format, 2nd slide of a carousel", await ask(), "https://www.instagram.com/p/ABCDEFGHIJK/#hooknexa-item=2")

        await load("https://www.instagram.com/", FEED)
        await rclick("#m")
        ok("feed: the post's newer-format link becomes /p/CODE/", await ask(), "https://www.instagram.com/p/CODE123/")

        await load("https://www.instagram.com/", "<html><body><div id='x' style='width:200px;height:200px'></div></body></html>")
        await rclick("#x")
        ok("home page with nothing under the pointer: no target (the extension shows a hint)", await ask(), None)

        # HookNexa updated the extension: the page script is injected again -> exactly one live copy, old cards gone
        await load("https://www.instagram.com/", "<html><body><hooknexa-progress></hooknexa-progress></body></html>")
        n = await pg.evaluate("() => document.querySelectorAll('hooknexa-progress').length")
        await pg.add_script_tag(content=CS)
        ok("old card left by a stale copy is removed; a live copy is not doubled", (n, len(await pg.evaluate("window.__listeners"))), (0, 1))
        await b.close()
    print("ALL PASSED" if not fails else "%d FAILED" % fails)
    sys.exit(1 if fails else 0)
asyncio.run(main())
