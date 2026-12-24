# The progress card on web pages (extension/content.js) in a real Chromium: every button and state.
# Run: python3 tests/card_test.py   (pip install playwright && playwright install chromium)
import asyncio, json
from playwright.async_api import async_playwright
import os, sys
CS=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','extension','content.js'),encoding='utf-8').read().replace('mode: "closed"','mode: "open"')   # open shadow root only for the test
STUB='''
window.__sent=[]; window.__listeners=[];
window.chrome={runtime:{id:"x",getURL:(f)=>"data:,"+f,sendMessage:async(m)=>{window.__sent.push(m);return window.__answer||{ok:true}},onMessage:{addListener:(f)=>window.__listeners.push(f)}}};
window.__push=(msg)=>window.__listeners.forEach(f=>f(msg,{},()=>{}));
window.__root=()=>[...document.querySelectorAll('*')].find(e=>e.shadowRoot).shadowRoot;
'''
R={}
def ok(name, cond): R[name]=bool(cond); print(("PASS " if cond else "FAIL ")+name)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={"width":1200,"height":800})
        await pg.set_content("<html><body style='height:2000px'><p>page</p></body></html>")
        await pg.add_script_tag(content=STUB); await pg.add_script_tag(content=CS)
        push=lambda id,p: pg.evaluate("([id,p])=>__push({q:'hooknexa-progress',id,p})",[id,p])
        cards=lambda: pg.evaluate("()=>[...__root().querySelectorAll('.card:not(.out)')].length")
        btns=lambda id=None: pg.evaluate("()=>[...__root().querySelectorAll('.card:not(.out) .btn')].filter(b=>!b.hidden).map(b=>[b.textContent,b.dataset.cmd])")
        # 1. X closes at once and stays closed while progress keeps coming
        await push("hooknexa1",{"state":"downloading","pct":10,"lang":"en","title":"clip"}); await pg.wait_for_timeout(150)
        # the layout size (offsetWidth/Height): the card slides in with a transform, and a rectangle measured mid-slide can
        # come back a float step short (27.99993896484375) on a loaded machine although the button is 28 px (N-4)
        box=await pg.evaluate("()=>{const x=__root().querySelector('.x');return [x.offsetWidth,x.offsetHeight]}")
        ok("close button is at least 28x28 px (%sx%s)" % (box[0], box[1]), box[0]>=28 and box[1]>=28)
        # real mouse click on the X
        xy=await pg.evaluate("()=>{const r=__root().querySelector('.x').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}")
        await pg.mouse.click(xy[0],xy[1]); await pg.wait_for_timeout(50)
        ok("X: card starts closing within 50 ms", await cards()==0)
        for pc in (20,30,40): await push("hooknexa1",{"state":"downloading","pct":pc,"lang":"en","title":"clip"}); await pg.wait_for_timeout(100)
        await push("hooknexa1",{"state":"done","pct":100,"lang":"en","title":"clip","file":"C:\\\\d\\\\clip.mp4","files":1})
        await pg.wait_for_timeout(300)
        ok("X: card does not come back with new progress", await cards()==0)
        ok("X: tells the extension to stop watching", any(m.get("q")=="hooknexa-dismiss" for m in await pg.evaluate("__sent")))
        # 2. done: Open + Show in folder
        await push("hooknexa2",{"state":"done","pct":100,"lang":"en","title":"clip.mp4","file":"C:\\\\d\\\\clip.mp4","files":1}); await pg.wait_for_timeout(200)
        ok("done: Open and Show in folder", await btns()==[["Open file","play"],["Show in folder","folder"]])
        await push("hooknexa2",{"state":"done","pct":100,"lang":"ar","title":"clip.mp4","file":"C:\\\\d\\\\clip.mp4","files":1,"job":1700000000123}); await pg.wait_for_timeout(100)
        ok("done (Arabic): فتح الملف + إظهار في المجلد", await btns()==[["فتح الملف","play"],["إظهار في المجلد","folder"]])
        await pg.evaluate("()=>__root().querySelector('.b1').click()"); await pg.wait_for_timeout(200)
        sent=await pg.evaluate("__sent")
        ok("Open sends play for this card, with the app's job id (never 'the last download')", {"q":"hooknexa-cmd","cmd":"play","id":"hooknexa2","job":1700000000123} in sent)
        ok("card closes after Open", await cards()==0)
        # a button the app couldn't carry out: says why, never "couldn't reach" when the app did answer
        for why, want in [("refused", "HookNexa couldn't do that"), ("noanswer", "HookNexa didn't answer. Try again."), ("missing", "The HookNexa app is not installed")]:
            await pg.evaluate("(w)=>{window.__answer={ok:false,why:w}}", why)
            await push("hooknexa2%s" % why,{"state":"done","pct":100,"lang":"en","title":"clip.mp4","file":"C:\\\\d\\\\clip.mp4","files":1}); await pg.wait_for_timeout(150)
            await pg.evaluate("(id)=>__root().querySelector('.card:last-child .b1').click()", None); await pg.wait_for_timeout(150)
            sub = await pg.evaluate("()=>__root().querySelector('.card:last-child .sub').textContent")
            ok("card button failed (%s): %s" % (why, sub), want in sub)
            await pg.evaluate("()=>{window.__answer=null; __root().querySelector('.card:last-child .x').click()}"); await pg.wait_for_timeout(250)
        # 3. several files / not media: only Open folder
        await push("hooknexa3",{"state":"done","pct":100,"lang":"en","title":"5 files","file":"C:\\\\d\\\\a.jpg","files":5}); await pg.wait_for_timeout(150)
        ok("several files: only Open folder", await btns()==[["Open folder","folder"]])
        await pg.evaluate("()=>__root().querySelector('.x').click()")
        await push("hooknexa4",{"state":"done","pct":100,"lang":"en","title":"x","file":"C:\\\\d\\\\setup.exe","files":1}); await pg.wait_for_timeout(150)
        ok("non-media file: no Open button", await btns()==[["Open folder","folder"]])
        await pg.evaluate("()=>__root().querySelector('.x').click()"); await pg.wait_for_timeout(250)
        # L-2: a hand-off cancelled by the user whose browser copy couldn't be stopped: the card says so (never a plain "Cancelled")
        sub = lambda: pg.evaluate("()=>__root().querySelector('.card:not(.out):last-child .sub').textContent")
        await push("hooknexa5k",{"state":"cancelled","act":"","lang":"en","title":"x.zip","kept":True}); await pg.wait_for_timeout(150)
        ok("cancelled, browser copy kept (en): says so", await sub()=="Cancelled here; your browser may still finish its own copy")
        await pg.evaluate("()=>__root().querySelector('.card:not(.out) .x').click()"); await pg.wait_for_timeout(250)
        await push("hooknexa5l",{"state":"cancelled","act":"","lang":"ar","title":"x.zip","kept":True}); await pg.wait_for_timeout(150)
        ok("cancelled, browser copy kept (ar): says so", await sub()=="أُلغي هنا، وقد يُكمل متصفحك نسخته")
        await pg.evaluate("()=>__root().querySelector('.card:not(.out) .x').click()"); await pg.wait_for_timeout(250)
        await push("hooknexa5m",{"state":"cancelled","act":"","lang":"en","title":"x.zip"}); await pg.wait_for_timeout(150)
        ok("cancelled, nothing kept: plain Cancelled", await sub()=="Cancelled")
        await pg.evaluate("()=>__root().querySelector('.card:not(.out) .x').click()"); await pg.wait_for_timeout(250)
        # a file that waits for its turn or that the user paused in HookNexa: the card says so, with its name, percentage and Cancel
        n0 = await cards()
        for wait, lang, want in (("queued","en","Queued"),("queued","ar","بالانتظار"),("paused","en","Paused"),("paused","ar","متوقف مؤقتًا")):
            await push("hooknexaW"+wait+lang,{"state":"downloading","wait":wait,"pct":37.5,"speed":"","eta":"","lang":lang,"title":"photos.zip"}); await pg.wait_for_timeout(150)
            name = await pg.evaluate("()=>__root().querySelector('.card:not(.out):last-child .name').textContent")
            pc = await pg.evaluate("()=>__root().querySelector('.card:not(.out):last-child .pct').textContent")
            ok("a %s file (%s): the card says so (%s, %s, %s, %s)" % (wait, lang, await sub(), name, pc, await btns()), await sub()==want and name=="photos.zip" and pc=="37%" and (await btns())[-1][1]=="cancel" and await cards()==n0+1)
            await push("hooknexaW"+wait+lang,{"state":"downloading","pct":40,"speed":"1 MB/s","eta":"","lang":lang,"title":"photos.zip"}); await pg.wait_for_timeout(100)
            ok("... and goes on when it does (%s, %s)" % (wait, lang), "1 MB/s" in await sub())
            await pg.evaluate("()=>__root().querySelector('.card:not(.out):last-child .x').click()"); await pg.wait_for_timeout(250)
        # 4. hover pauses auto-close (over the new card: the one before may still be sliding out)
        await push("hooknexa5",{"state":"cancelled","act":"","lang":"en","title":"x"}); await pg.wait_for_timeout(150)
        xy=await pg.evaluate("()=>{const r=__root().querySelector('.card:not(.out) .name').getBoundingClientRect();return [r.x+5,r.y+5]}")
        await pg.mouse.move(xy[0],xy[1]); await pg.wait_for_timeout(3200)
        ok("hover keeps the card open past its 2.5 s close", await cards()==1)
        await pg.mouse.move(5,5); await pg.wait_for_timeout(4400)
        ok("card closes ~4 s after the pointer leaves", await cards()==0)
        # 5. undo / resume / error buttons
        await push("hooknexa6",{"state":"cancelled","act":"undo","lang":"en","title":"x"}); await pg.wait_for_timeout(150)
        ok("cancelled: Undo", await btns()==[["Undo","undo"]])
        await pg.evaluate("()=>__root().querySelector('.b1').click()"); await pg.wait_for_timeout(5800)
        ok("after Undo the card stays for the resumed download", await cards()==1)
        await push("hooknexa6",{"state":"downloading","pct":55,"lang":"en","title":"x"}); await pg.wait_for_timeout(150)
        ok("resumed progress shows on the same card", await pg.evaluate("()=>__root().querySelector('.card:not(.out) .pct').textContent")=="55%")
        await push("hooknexa7",{"state":"error","act":"resume","lang":"en","title":"x"}); await pg.wait_for_timeout(150)
        ok("error: Resume + Open HookNexa", (await btns())[-2:]==[["Resume","resume"],["Open HookNexa","open"]])
        # 6. connection lost: HookNexa retries by itself; the card offers Resume now + Cancel and does not close
        await push("hooknexa9",{"state":"retrying","act":"retry","eta":"15 s","lang":"en","title":"x"}); await pg.wait_for_timeout(150)
        ok("connection lost: Resume now + Cancel", (await btns())[-2:]==[["Resume now","resume"],["Cancel","cancel"]])
        ok("connection lost: says when it tries again", "in 15 s" in await pg.evaluate("()=>[...__root().querySelectorAll('.card:not(.out) .sub')].pop().textContent"))
        # 6b. HookNexa asks a question in its window (a very long list, a one-time component): the card says so and stays
        await push("hooknexa11",{"state":"ask","lang":"en","title":""}); await pg.wait_for_timeout(150)
        last = await pg.evaluate("()=>{const c=[...__root().querySelectorAll('.card:not(.out)')].pop();return [c.querySelector('.name').textContent,c.querySelector('.sub').textContent]}")
        ok("a question waits: the card says so, with Open HookNexa", last[0] == "Waiting for your answer" and "HookNexa" in last[1] and (await btns())[-1] == ["Open HookNexa","open"])
        await pg.wait_for_timeout(13000)
        ok("...and stays until it is answered", await pg.evaluate("()=>[...__root().querySelectorAll('.card:not(.out) .name')].some(n=>n.textContent=='Waiting for your answer')"))
        # 6c. Pause: offered only when HookNexa says so; the paused card stays, and its Cancel is shown although nobody follows it
        await push("hooknexaZ",{"state":"downloading","pct":41,"canpause":True,"lang":"en","title":"long.mp4","job":77}); await pg.wait_for_timeout(150)
        ok("downloading: Pause + Cancel", (await btns())[-2:]==[["Pause","pause"],["Cancel","cancel"]])
        await push("hooknexaZ",{"state":"paused","pct":41.5,"lang":"en","title":"long.mp4","job":77}); await pg.wait_for_timeout(150)
        last = await pg.evaluate("()=>{const c=[...__root().querySelectorAll('.card:not(.out)')].pop();return ['name','sub','pct'].map(k=>c.querySelector('.'+k).textContent)}")
        ok("paused: its name, its percentage, Continue + Cancel (%s)" % last, last==["long.mp4","Paused","41%"] and (await btns())[-2:]==[["Continue","resume"],["Cancel","cancel"]])
        await push("hooknexaZ",{"state":"paused","pct":41.5,"lang":"ar","title":"long.mp4","job":77}); await pg.wait_for_timeout(150)
        ok("paused, Arabic", (await btns())[-2:]==[["متابعة","resume"],["إلغاء","cancel"]])
        await pg.evaluate("()=>[...__root().querySelectorAll('.card:not(.out)')].pop().querySelector('.b2').click()"); await pg.wait_for_timeout(400)
        ok("Cancel on a paused card: the card says it is cancelled", await pg.evaluate("()=>[...__root().querySelectorAll('.card:not(.out)')].pop().querySelector('.sub').textContent")=="أُلغي التنزيل")
        await pg.wait_for_timeout(3000)
        # 7. Compress: progress of making it smaller, with a Skip button
        await push("hooknexa10",{"state":"compressing","pct":42.5,"lang":"en","title":"clip.mp4"}); await pg.wait_for_timeout(150)
        last = await pg.evaluate("()=>{const c=[...__root().querySelectorAll('.card:not(.out)')].pop();return [c.querySelector('.pct').textContent,c.querySelector('.sub').textContent]}")
        ok("compressing: real percentage + Skip compressing, and no claim of 'same quality'", last == ["42%", "Compressing the video…"] and (await btns())[-1] == ["Skip compressing","cancel"])
        # 8. no page text reaches innerHTML: a title with markup stays text
        await push("hooknexa8",{"state":"downloading","pct":5,"lang":"en","title":"<img src=x onerror=alert(1)>"}); await pg.wait_for_timeout(150)
        ok("title with markup is shown as text", await pg.evaluate("()=>__root().querySelectorAll('.t img, .name img, img[src=\"x\"]').length")==0)
        # ---- look and accessibility (round 2 review)
        st = lambda sel, prop: pg.evaluate("([s,p])=>{const e=[...__root().querySelectorAll(s)].pop();return e?getComputedStyle(e)[p]:null}", [sel, prop])
        await push("hooknexaE",{"state":"error","lang":"en","title":"clip"}); await pg.wait_for_timeout(200)
        ok("a failed card keeps the card's text size, colour and place (no leak from the chooser's error line)",
           await st(".card.err","fontSize")=="13px" and await st(".card.err","marginTop")=="0px" and await st(".card.err .name","color")!="rgb(229, 72, 77)")
        ok("card buttons: 12 px, weight 600 (valid font rules)", await st(".card.err .btn:not([hidden])","fontWeight")=="600" and await st(".card.err .btn:not([hidden])","fontSize")=="12px")
        rules = await pg.evaluate("()=>[...__root().styleSheets].flatMap(s=>[...s.cssRules]).map(r=>r.cssText).join('\\n')")
        ok("keyboard focus is visible on the card's buttons, close button and time fields", ":focus-visible" in rules and "outline" in rules.split(":focus-visible",1)[1][:200])
        ok("the stack is announced politely to screen readers", await pg.evaluate("()=>{const s=__root().querySelector('.stack');return s.getAttribute('role')=='status'&&s.getAttribute('aria-live')=='polite'}"))
        await push("hooknexaP",{"state":"downloading","pct":37.5,"lang":"ar","title":"clip"}); await pg.wait_for_timeout(200)
        ok("progress bar: role progressbar with its value", await pg.evaluate("()=>{const t=[...__root().querySelectorAll('.card')].pop().querySelector('.track');return t.getAttribute('role')=='progressbar'&&t.getAttribute('aria-valuenow')=='37'}"))
        ok("the close button speaks Arabic on an Arabic card", await pg.evaluate("()=>[...__root().querySelectorAll('.card')].pop().querySelector('.x').getAttribute('aria-label')")=="إغلاق")
        ok("the brand icon, not a drawn mock", await pg.evaluate("()=>{const l=[...__root().querySelectorAll('.card')].pop().querySelector('.logo img');return !!l&&l.src.includes('icon48.png')}"))
        ok("Arabic cards use the bundled Arabic font; English cards Segoe UI first", "HookNexa Arabic" in (await st(".card.rtl","fontFamily") or "") and (await st(".card.err","fontFamily") or "").startswith('"Segoe UI"'))
        await push("hooknexaH",{"state":"hint","lang":"en"}); await pg.wait_for_timeout(200)
        ok("a hint card shows its instruction whole (two lines allowed) and no empty progress bar",
           await st(".card:last-child .sub","webkitLineClamp")=="2" and await st(".card:last-child .track","display")=="none")
        await push("hooknexaD",{"state":"done","pct":100,"lang":"en","title":"clip.mp4","file":"C:\\\\d\\\\clip.mp4","files":1}); await pg.wait_for_timeout(200)
        ok("done: one check mark (drawn), not two text marks", await pg.evaluate("()=>{const c=[...__root().querySelectorAll('.card')].pop();return !c.textContent.includes('✓')&&!!c.querySelector('.pct svg')}"))
        for why, lang, want in (("refused","en","Downloaded without subtitles: the site refused them"),("none","ar","تمّ التنزيل، ولا ترجمة له باللغة المختارة"),("","en","Downloaded")):
            await push("hooknexaD",{"state":"done","pct":100,"lang":lang,"title":"clip.mp4","file":"C:\\\\d\\\\clip.mp4","files":1,"subs":why}); await pg.wait_for_timeout(150)
            ok("done: a video saved without the subtitles asked for says so (%s)" % (why or "with them"), want in await pg.evaluate("()=>[...__root().querySelectorAll('.card')].pop().innerText.split('\\n')"))
        ok("the card stack can't grow past the window", (await st(".stack","maxHeight")) not in (None,"none") and await st(".stack","overflowY")=="auto")
        await pg.evaluate("()=>document.querySelector('hooknexa-progress').remove()")
        await push("hooknexaR",{"state":"downloading","pct":5,"lang":"en","title":"after"}); await pg.wait_for_timeout(200)
        ok("the page removed the card layer: the next card brings it back", await pg.evaluate("()=>!!document.querySelector('hooknexa-progress')"))
        await pg.evaluate("__push({ q: 'hooknexa-choose', id: 'cz', p: { lang: 'en', duration: 120, at: 30, title: 'Clip' } })"); await pg.wait_for_timeout(200)
        hs = await pg.evaluate("()=>[...[...__root().querySelectorAll('.card.choose')].pop().querySelectorAll('.q .btn:not([hidden])')].map(b=>b.getBoundingClientRect().height)")
        ok("chooser: the three buttons are one line, the same height (%s)" % hs, len(hs) == 3 and max(hs) - min(hs) < 1)
        await push("hooknexaS",{"state":"hint","lang":"en","why":"selection"}); await pg.wait_for_timeout(200)
        ok("selected words that are not a link: the card says so", await pg.evaluate("()=>[...__root().querySelectorAll('.card')].pop().querySelector('.name').textContent")=="The selected text is not a link")
        await b.close()
    print("ALL PASSED" if all(R.values()) else "SOME FAILED")
    sys.exit(0 if all(R.values()) else 1)
asyncio.run(main())
