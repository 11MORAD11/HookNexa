# Toolbar popup (extension/popup.html): every button sends the right message; when the app is missing they are disabled.
# Run: python3 tests/popup_test.py   (needs: pip install playwright && playwright install chromium)
import asyncio, time, os, sys
from playwright.async_api import async_playwright
EXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "extension")
STUB = """
window.__sent = []; window.__closed = 0; window.close = () => { window.__closed++; };
window.__reloads = 0; window.__store = { lang: "%s" };
window.__perm = false; window.__grant = true; window.__asked = 0; window.__removed = 0;
window.chrome = { tabs: { create: async (o) => { window.__opened = o.url; } }, permissions: { contains: async () => window.__perm, request: async () => { window.__asked++; if (window.__grant) window.__perm = true; return window.__grant; },
                                 remove: async () => { window.__removed++; window.__perm = false; return true; } }, storage: { local: { get: async () => window.__store, set: async (o) => Object.assign(window.__store, o) } },
  runtime: { reload: () => { window.__reloads++; }, sendMessage: async (m) => { window.__sent.push(m);
    if (m.q === "hooknexa-list") return { kind: window.__listKind || 0 };
    if (m.q === "hooknexa-proto") return window.__oldBackground ? undefined : { proto: 5 };
    return m.q === "hooknexa-status" ? %s : { ok: true }; } } };
"""
fails = 0
def store_icon_padded():
    # the stores show the 128 px icon as 96 px of art inside 16 px of transparent margin (Chrome Web Store, Edge Add-ons)
    from PIL import Image
    bb = Image.open(os.path.join(EXT, "icon128.png")).convert("RGBA").split()[3].getbbox()
    return bb is not None and bb[0] >= 16 and bb[1] >= 16 and bb[2] <= 112 and bb[3] <= 112, bb
def ok(name, cond):
    global fails
    print(("PASS " if cond else "FAIL ") + name); fails += not cond

async def page(p, lang, status, old_background=False, reloaded_at=0, list_kind=0):
    b = await p.chromium.launch(); pg = await b.new_page()
    html = open(os.path.join(EXT, "popup.html"), encoding="utf-8").read().replace('<script src="popup.js"></script>', "")
    await pg.set_content(html)
    await pg.add_script_tag(content=STUB % (lang, status))
    await pg.evaluate("(a) => { window.__oldBackground = a[0]; window.__store.reloadedAt = a[1]; window.__listKind = a[2]; }", [old_background, reloaded_at, list_kind])
    await pg.add_script_tag(content=open(os.path.join(EXT, "popup.js"), encoding="utf-8").read())
    await pg.wait_for_timeout(200)
    return b, pg

async def main():
    async with async_playwright() as p:
        b, pg = await page(p, "ar", '{ ok: true, lang: "ar", version: "1.0.0" }')
        ok("Arabic popup is right-to-left", await pg.evaluate("document.documentElement.dir") == "rtl")
        ok("state shows connected + version", "v1.0.0" in await pg.text_content("#state"))
        for bid, want in [("video", {"q": "hooknexa-page", "kind": "video"}), ("audio", {"q": "hooknexa-page", "kind": "audio"}), ("open", {"q": "hooknexa-cmd", "cmd": "open"}),
                          ("pick", {"q": "hooknexa-pick"})]:
            await pg.evaluate("window.__sent = []")
            await pg.click("#" + bid)
            sent = await pg.evaluate("window.__sent")
            ok("button %s sends %s and closes the popup" % (bid, want), want in sent)
        await pg.wait_for_timeout(100)
        ok("popup closed after each button", await pg.evaluate("window.__closed") == 4)
        ok("the brand icon in the header (not a drawn mock), the page's language set", await pg.evaluate("!!document.querySelector('.logo img[src=\"icon32.png\"]') && !document.querySelector('.logo svg')")
           and await pg.evaluate("document.documentElement.lang") == "ar")
        ok("Arabic text in the bundled Arabic font; the font only covers Arabic letters (English stays Segoe UI)",
           "HookNexa Arabic" in await pg.evaluate("getComputedStyle(document.body).fontFamily") and "fonts/plex-arabic-400.woff2" in open(os.path.join(EXT, "popup.html"), encoding="utf-8").read()
           and "unicode-range" in open(os.path.join(EXT, "popup.html"), encoding="utf-8").read())
        ok("keyboard focus is visible on buttons, the switch and the size list", ":focus-visible" in open(os.path.join(EXT, "popup.html"), encoding="utf-8").read())
        ok("pick button says what it does", "اختيار من الصفحة" in await pg.text_content("#pick"))
        await b.close()
        b, pg = await page(p, "en", "null")
        ok("English popup is left-to-right", await pg.evaluate("document.documentElement.dir") == "ltr" and await pg.evaluate("document.documentElement.lang") == "en")
        ok("app missing: message shown", "not installed" in (await pg.text_content("#state")).lower())
        ok("app missing: one 'Get HookNexa' button and 'Check again'; no right-click hint that can't work",
           not await pg.evaluate("document.getElementById('get').hidden") and not await pg.evaluate("document.getElementById('again').hidden")
           and "right-click" not in (await pg.text_content("#hint")).lower())
        await pg.click("#get"); await pg.wait_for_timeout(50)
        ok("'Get HookNexa' opens the latest release page", await pg.evaluate("window.__opened") == "https://github.com/11MORAD11/HookNexa/releases/latest")
        ok("app missing: all buttons disabled", await pg.evaluate("['video','audio','open','pick'].every(id => document.getElementById(id).disabled)"))
        ok("app missing: the hand-off switch can still be turned off (the browser keeps its downloads anyway)", not await pg.evaluate("document.getElementById('handoff').disabled"))
        ok("English hand-off texts", (await pg.text_content("#handoffText")).strip() == "Send browser downloads to HookNexa" and "Any size" in await pg.text_content("#handoffMin"))
        await b.close()
        for why, want, ar_want in [("forbidden", "update hooknexa", "حدّث"), ("noanswer", "didn't answer", "لم يستجب")]:
            b, pg = await page(p, "en", '{ ok: false, why: "%s" }' % why)
            ok("%s: the popup says so (not 'not installed'), with Check again" % why, want in (await pg.text_content("#state")).lower()
               and "not installed" not in (await pg.text_content("#state")).lower() and not await pg.evaluate("document.getElementById('again').hidden"))
            await b.close()
            b, pg = await page(p, "ar", '{ ok: false, why: "%s" }' % why)
            ok("%s (Arabic)" % why, ar_want in await pg.text_content("#state"))
            await b.close()
        b, pg = await page(p, "ar", '{ ok: true, lang: "ar", version: "1.0.0" }')
        ok("connected: no Get / Check again buttons", await pg.evaluate("document.getElementById('get').hidden && document.getElementById('again').hidden"))
        await b.close()
        # HookNexa was updated but the browser still runs the old background: the popup reloads the extension once
        b, pg = await page(p, "ar", '{ ok: true, lang: "ar", version: "1.0.0" }', old_background=True)
        ok("old background: the extension reloads itself, and says so", await pg.evaluate("window.__reloads") == 1 and "تحديث" in await pg.text_content("#state"))
        await b.close()
        b, pg = await page(p, "ar", '{ ok: true, lang: "ar", version: "1.0.0" }', old_background=True, reloaded_at=int(time.time() * 1000) - 5000)
        ok("...but never twice in a row (no reload loop)", await pg.evaluate("window.__reloads") == 0)
        await b.close()
        b, pg = await page(p, "en", '{ ok: true, lang: "en", version: "1.0.0" }', list_kind=1)
        ok("video inside a playlist: 'This video only' and 'whole playlist' both shown",
           await pg.text_content("#video") == "This video only" and not await pg.evaluate("document.getElementById('list').hidden"))
        await pg.evaluate("window.__sent = []"); await pg.click("#video")
        ok("'This video only' asks for that video alone (it wins over the Settings switch)",
           {"q": "hooknexa-page", "kind": "video", "only": True} in await pg.evaluate("window.__sent"))
        await b.close()
        b, pg = await page(p, "en", '{ ok: true, lang: "en", version: "1.0.0" }', list_kind=2)
        ok("a playlist or channel page: one 'whole playlist' button, no second button doing the same",
           await pg.evaluate("document.getElementById('video').hidden") and not await pg.evaluate("document.getElementById('list').hidden"))
        await b.close()
        b, pg = await page(p, "ar", '{ ok: true, lang: "ar", version: "1.0.0" }')
        ok("current background: no reload", await pg.evaluate("window.__reloads") == 0)
        # browser downloads open in HookNexa: on from install (no permission to ask for), one click turns it off
        ok("hand-off switch: on by default, its size choice shown", await pg.is_checked("#handoff") and not await pg.evaluate("document.getElementById('minRow').hidden"))
        ok("hand-off switch: says what it does, in Arabic", (await pg.text_content("#handoffText")).strip() == "تحويل تنزيلات المتصفح إلى HookNexa")
        ok("hand-off sizes in Arabic units, in reading order", "1 ميغابايت" in await pg.text_content("#handoffMin") and "أي حجم" in await pg.text_content("#handoffMin"))
        await pg.select_option("#handoffMin", "10"); await pg.wait_for_timeout(50)
        ok("minimum size stored (10 MB)", await pg.evaluate("window.__store.handoffMin") == 10)
        await pg.click("#handoff"); await pg.wait_for_timeout(100)
        ok("one click turns it off (stored), no permission asked for or given back, the size hides",
           await pg.evaluate("window.__store.handoff") is False and await pg.evaluate("window.__asked") == 0 and await pg.evaluate("window.__removed") == 0
           and await pg.evaluate("document.getElementById('minRow').hidden"))
        await pg.click("#handoff"); await pg.wait_for_timeout(100)
        ok("...and one click turns it on again", await pg.evaluate("window.__store.handoff") is True and await pg.is_checked("#handoff"))
        await b.close()
    good, bb = store_icon_padded()
    ok("the 128 px icon has the stores' 16 px transparent margin (art %s)" % (bb,), good)
    print("ALL PASSED" if not fails else "%d FAILED" % fails)
    sys.exit(1 if fails else 0)
asyncio.run(main())
