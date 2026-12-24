// node --test tests/   — background.js logic with a fake chrome.* API (no browser needed)
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const SRC = fs.readFileSync(path.join(here, "..", "extension", "background.js"), "utf8");

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36";
function load(opts = {}) {
  const log = { native: [], ports: [], tabMsgs: [], listeners: [], reloads: 0, injected: [], installed: [], dl: [] };
  const ev = () => ({ addListener: (f) => log.listeners.push(f) });
  const chrome = {
    runtime: {
      id: "me", lastError: null, getURL: (f) => (opts.moz ? "moz-extension://5f0c-uuid/" : "chrome-extension://me/") + f, getManifest: () => ({ version: "1.0.0", version_name: opts.loaded === undefined ? "1.0.0+aaaa1111" : opts.loaded }),
      reload() { log.reloads++; },
      sendNativeMessage: (host, msg, cb) => { log.native.push(msg);
        if (opts.hang) return;   // the host never answers
        if (opts.nativeError) { chrome.runtime.lastError = { message: opts.nativeError }; cb(undefined); chrome.runtime.lastError = null; return; }
        if (opts.refuse) return cb({ ok: false, error: "bad url" });
        if (opts.noApp) return cb(null); if (opts.stay && msg.mode === "file") return cb({ ok: false, stay: true }); cb(msg.ping ? { ok: true, pong: true, version: opts.appVersion || "1.0.0", build: opts.build || "aaaa1111", lang: opts.lang || "ar" } : { ok: true, build: opts.build || "aaaa1111", ...(opts.answerLang ? { lang: opts.answerLang } : {}) }); },
      connectNative: () => { const port = { msgs: [], disconnected: false,
        onMessage: { addListener: (f) => { port.onMsg = f; log.listeners.push(f); } }, onDisconnect: { addListener: (f) => { port.onGone = f; log.listeners.push(f); } },
        postMessage(m) { this.msgs.push(m); }, disconnect() { this.disconnected = true; } }; log.ports.push(port); return port; },
      onInstalled: { addListener: (f) => log.installed.push(f) }, onStartup: ev(), onMessage: { addListener: (f) => (log.onMessage = log.onMessage || []).push(f) },
    },
    contextMenus: { removeAll: (cb) => cb && cb(), create: (o) => (log.menu = (log.menu || []).concat([o])), onClicked: { addListener: (f) => (log.onClicked = f) } },
    storage: { local: { get: async () => ({ ...(opts.store || {}), ...(opts.stored || {}) }),
                        set: async (o) => { opts.stored = { ...(opts.stored || {}), ...o }; log.stored = Object.assign(log.stored || {}, o); },
                        remove: async (k) => { for (const x of [].concat(k)) { if (opts.stored) delete opts.stored[x]; if (opts.store) delete opts.store[x]; if (log.stored) delete log.stored[x]; } } },
               // session storage outlives the background (Chrome stops an idle one after ~30 s): shared between loads
               session: opts.session ? { get: async (k) => ({ [k]: opts.session[k] }), set: async (o) => Object.assign(opts.session, o), remove: async (k) => { delete opts.session[k]; } } : undefined },
    tabs: { sendMessage: async (id, m, o) => {
              // a page with only the small page script (lazy): nothing answers until the full one is put in
              if (opts.lazy && !(log.injected || []).some((x) => x.target.tabId === id && x.files[0] === "content.js")) throw new Error("Could not establish connection. Receiving end does not exist.");
              log.tabMsgs.push(m); log.tabOpts = (log.tabOpts || []).concat([o || null]);
              if (m.q === "hooknexa-blob") return opts.blob === undefined ? { data: "R0lGODlh" } : opts.blob;
              if (m.q === "hooknexa-target") return { url: opts.target || null, media: opts.media || null };
              return opts.target ? { url: opts.target } : {}; },
            get: async (id) => (opts.tabStore ? { id, cookieStoreId: opts.tabStore } : { id }),
            query: async (q) => (q && q.url ? [{ id: 1, url: "https://a.com/" }, { id: 2, url: "https://b.org/x" }, { id: 6, url: "https://c.net/", discarded: true }] : opts.active ? [opts.active] : []), onUpdated: ev(), onRemoved: ev() },
    scripting: { executeScript: async (o) => { log.injected.push(o); } },
    webRequest: { onResponseStarted: { addListener: (f) => (log.onResponse = f) }, onBeforeRequest: { addListener: (f) => (log.onBefore = f) } },
    cookies: { getAll: async (q) => { (log.cookieQ = log.cookieQ || []).push(q);
      // Firefox with first-party isolation on refuses a query without firstPartyDomain (Chrome refuses the unknown property)
      if (opts.fpi && !("firstPartyDomain" in q)) throw new Error("First-Party Isolation is enabled, but the required 'firstPartyDomain' attribute was not set.");
      // Firefox: null = every first-party jar; a domain = that jar only (each cookie carries its firstPartyDomain)
      const all = opts.cookies || [];
      return q.firstPartyDomain ? all.filter((c) => c.firstPartyDomain === q.firstPartyDomain) : all; } },
    downloads: opts.downloads ? { search: async (q) => { log.searches = (log.searches || 0) + 1; if (opts.searchFails && log.searches <= opts.searchFails) throw new Error("not ready");
        if (opts.searchEmpty && log.searches <= opts.searchEmpty) return [];
        return (opts.browserItems || []).filter((x) => (q.id === undefined || x.id === q.id) && (!q.startedAfter || x.startTime >= q.startedAfter) && (!q.startedBefore || x.startTime <= q.startedBefore)); }, onCreated: { addListener: (f) => (log.onDownload = f) }, pause: async (id) => log.dl.push(["pause", id]),
      onChanged: { addListener: (f) => (log.onDlChanged = f) },
      cancel: async (id) => { log.dl.push(["cancel", id]); if (opts.cancelFails) throw new Error("Download must be in progress"); }, erase: async (q) => log.dl.push(["erase", q.id]), resume: async (id) => log.dl.push(["resume", id]) } : undefined,
    permissions: { onAdded: { addListener: (f) => (log.permAdded = f) }, onRemoved: { addListener: (f) => (log.permRemoved = f) } },
    i18n: { getUILanguage: () => opts.uiLang || "ar" },
    action: { setBadgeBackgroundColor() {}, setBadgeText(o) { (log.badges = log.badges || []).push(o.text); }, setTitle(o) { (log.titles = log.titles || []).push(o.title); } },
  };
  const ctx = vm.createContext({ chrome, URL, crypto: globalThis.crypto, navigator: { userAgent: UA }, setTimeout: opts.hang || opts.timers ? (f) => setImmediate(f) : () => 0, clearTimeout: () => {}, console, Date });
  vm.runInContext(SRC + "\n;globalThis.__decide = decide; globalThis.__originalImage = originalImage; globalThis.__listKind = listKind;", ctx);
  // send a runtime message to every onMessage listener, resolve with the reply
  const send = (msg, sender) => new Promise((resolve) => {
    let async = false;
    for (const f of log.onMessage) { const r = f(msg, sender, resolve); if (r === true) async = true; }
    if (!async) setImmediate(() => resolve(undefined));
  });
  return { ctx, log, send };
}
const me = { id: "me", tab: { id: 7 } };
const tab3 = { id: "me", tab: { id: 3 } };   // the tab a choice was asked in
const popupS = { id: "me", url: "chrome-extension://me/popup.html" };   // the toolbar menu (no tab)
const settle0 = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };
const plain = (x) => JSON.parse(JSON.stringify(x));   // objects made inside the vm have another prototype

test("commands from another extension or a web page are ignored", async () => {
  const { log, send } = load();
  await send({ q: "hooknexa-cmd", cmd: "cancel", id: "hooknexa1" }, { id: "evil", tab: { id: 7 } });
  await send({ q: "hooknexa-cmd", cmd: "cancel", id: "hooknexa1" }, undefined);
  assert.equal(log.native.length, 0);
});

test("Open / Show in folder / Cancel / Open HookNexa go to the app", async () => {
  for (const cmd of ["play", "folder", "cancel", "open"]) {
    const { log, send } = load();
    const r = await send({ q: "hooknexa-cmd", cmd, id: "hooknexa1" }, me);
    assert.deepEqual(plain(log.native), [{ cmd }]); assert.deepEqual(plain(r), { ok: true });
  }
});

test("card commands carry the app's job id to the app; a bad job id is dropped", async () => {
  for (const cmd of ["pause", "play", "folder", "cancel", "undo", "resume"]) {
    const { log, send } = load();
    await send({ q: "hooknexa-cmd", cmd, id: "hooknexa1", job: 1700000000123 }, me);
    assert.deepEqual(plain(log.native)[0], { cmd, job: 1700000000123 });
  }
  const { log, send } = load();
  await send({ q: "hooknexa-cmd", cmd: "play", id: "hooknexa1", job: "1;calc" }, me);
  assert.deepEqual(plain(log.native)[0], { cmd: "play" });
});

test("media a page played is remembered after Chrome stops the idle background (session storage)", async () => {
  const session = {};
  const first = load({ session });
  first.log.onResponse({ tabId: 4, url: "https://cdn.example.org/v/master.m3u8", responseHeaders: [{ name: "Content-Type", value: "application/vnd.apple.mpegurl" }] });
  await settle0();
  const later = load({ session });   // a fresh background: its memory is empty
  await later.log.onClicked({ menuItemId: "hooknexa-dl", pageUrl: "https://player.example.org/watch/1" }, { id: 4, url: "https://player.example.org/watch/1" });
  await settle0();
  const m = later.log.native.find((x) => x.url);
  assert.equal(m && m.url, "https://cdn.example.org/v/master.m3u8");
});

test("native failures are told apart, in the menu's language, and the toolbar tooltip is reset after a success", async () => {
  const cases = [["Specified native messaging host not found.", "missing", "غير مثبّت"], ["Access to the specified native messaging host is forbidden.", "forbidden", "حدّث"],
                 ["Native host has exited.", "noanswer", "لم يستجب"], ["No such native application com.hooknexa.host", "missing", "غير مثبّت"]];
  for (const [err, why, ar] of cases) {
    const t = load({ nativeError: err, stored: { lang: "ar" } });
    const r = await t.send({ q: "hooknexa-status" }, popupS);
    assert.equal(r.ok, false); assert.equal(r.why, why, err);
    t.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://example.com/v.mp4", pageUrl: "https://example.com/" }, { id: 3, url: "https://example.com/" });
    await settle0();
    assert.ok((t.log.titles || []).some((x) => x.includes(ar)), "tooltip for " + why + ": " + JSON.stringify(t.log.titles));
  }
  const ref = load({ refuse: true, stored: { lang: "en" } });
  ref.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://example.com/v.mp4", pageUrl: "https://example.com/" }, { id: 3, url: "https://example.com/" });
  await settle0();
  assert.ok(ref.log.titles.some((x) => /couldn't do that/i.test(x)), "the app answered but refused: not 'not installed'");
  const good = load({});
  good.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://example.com/v.mp4", pageUrl: "https://example.com/" }, { id: 3, url: "https://example.com/" });
  await settle0();
  assert.deepEqual(plain(good.log.titles), ["HookNexa"], "a success resets the tooltip");
});

test("a host that never answers: the status says so instead of waiting for ever", async () => {
  const t = load({ hang: true });
  const r = await t.send({ q: "hooknexa-status" }, popupS);
  assert.equal(r.ok, false); assert.equal(r.why, "noanswer");
});

test("the toolbar menu's requests are taken only from the toolbar menu (a page's script can't ask for them)", async () => {
  const { log, send } = load({ active: { id: 3, url: "https://example.com/v.mp4" } });
  for (const q of ["hooknexa-page", "hooknexa-status", "hooknexa-pick", "hooknexa-list"]) await send({ q, kind: "video" }, { id: "me", tab: { id: 3 }, url: "https://example.com/" });
  await settle0();
  assert.equal(log.native.length, 0);
  assert.equal(log.tabMsgs.filter((m) => m.q === "hooknexa-pick").length, 0);
});

test("manifest: the oldest Chrome/Edge that has what the extension uses (session storage, MV3 menus, dynamic resource links) is stated; Firefox drops the key", () => {
  const man = JSON.parse(fs.readFileSync(path.join(here, "..", "extension", "manifest.json"), "utf8"));
  assert.equal(man.minimum_chrome_version, "130");
  const pack = fs.readFileSync(path.join(here, "..", "scripts", "pack-extension.mjs"), "utf8");
  assert.match(pack, /delete m\.minimum_chrome_version;/);   // tests/pack.test.mjs checks the Firefox manifest itself
});

test("Arabic menu items start with a right-to-left mark (the '…' stays at their end in an English browser) and use verbal nouns", async () => {
  const { log } = load({ uiLang: "ar", noApp: true });
  log.installed[0]({ reason: "install" });
  await settle0();
  const items = (log.menu || []).filter((m) => m.parentId === "hooknexa" && m.title);
  assert.ok(items.length >= 5);
  for (const m of items) assert.ok(m.title.startsWith("\u200f"), m.title);
  assert.equal(items.find((m) => m.id === "hooknexa-dl").title, "\u200fتنزيل");
});

test("manifest texts come in Arabic and English (_locales)", () => {
  const man = JSON.parse(fs.readFileSync(path.join(here, "..", "extension", "manifest.json"), "utf8"));
  assert.equal(man.default_locale, "en");
  assert.match(man.description, /^__MSG_/); assert.match(man.commands.pick.description, /^__MSG_/);
  for (const l of ["ar", "en"]) {
    const m = JSON.parse(fs.readFileSync(path.join(here, "..", "extension", "_locales", l, "messages.json"), "utf8"));
    for (const k of [man.description, man.commands.pick.description]) assert.ok(m[k.slice(6, -2)] && m[k.slice(6, -2)].message, l + " " + k);
  }
});

test("the menu follows the app's language from any answer of the app, not only when the toolbar menu opens", async () => {
  const opts = { lang: "en", stored: { lang: "ar" } };
  const { log } = load(opts);
  opts.answerLang = "en";
  log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://example.com/v.mp4", pageUrl: "https://example.com/" }, { id: 3, url: "https://example.com/" });
  await settle0();
  assert.ok((log.menu || []).some((m) => m.id === "hooknexa-dl" && m.title === "Download"));
});

test("selected text that is not a link: a hint, never the page downloaded instead", async () => {
  const { log } = load();
  log.onClicked({ menuItemId: "hooknexa-dl", selectionText: "just some words", pageUrl: "https://example.com/article" }, { id: 3, url: "https://example.com/article" });
  await settle0();
  assert.equal(log.native.filter((m) => m.url).length, 0);
  const h = log.tabMsgs.find((m) => m.q === "hooknexa-progress" && m.p.state === "hint");
  assert.ok(h && h.p.why === "selection");
});

// ---- cookies only when needed: none with an ordinary download; the app asks over the card's port when the site says
// it needs the account, and gets that site's cookies only
const sid = [{ domain: ".example.com", name: "sid", value: "1", path: "/", secure: true, hostOnly: false }];
test("M-C: no download goes with cookies at first, Instagram, Facebook, Threads and Snapchat included: only when the engine says it needs the account", async () => {
  const a = load({ cookies: sid });
  a.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  const m = plain(a.log.native.find((x) => x.url));
  assert.ok(!m.cookies || m.cookies.length === 0, "no cookies with an ordinary link"); assert.equal(a.log.cookieQ, undefined);
  const b = load({ cookies: sid, target: "https://www.instagram.com/stories/someone/123/" });
  b.log.onClicked({ menuItemId: "hooknexa-dl", pageUrl: "https://www.instagram.com/stories/someone/123/" }, { id: 3, url: "https://www.instagram.com/stories/someone/123/" });
  await settle0();
  assert.equal(plain(b.log.native.find((x) => x.url)).cookies.length, 0);
  assert.equal(b.log.cookieQ, undefined, "the jar is not even read");
});

test("cookies on request: the app asks on the card's port, the extension answers with that site's cookies only", async () => {
  const t = load({ cookies: sid });
  t.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  const port = t.log.ports[0];
  port.onMsg({ state: "needcookies", job: 1700000000123, url: "https://www.example.com/v.mp4" }); await settle0();
  const ans = plain(port.msgs).find((m) => m.cookies);
  assert.ok(ans, "answered on the port"); assert.equal(ans.job, 1700000000123); assert.equal(ans.cookies.length, 1);
  assert.deepEqual(plain(t.log.cookieQ), [{ url: "https://www.example.com/v.mp4" }]);
  assert.ok(!t.log.tabMsgs.some((m) => m.q === "hooknexa-progress" && m.p.state === "needcookies"), "the card doesn't show the request");
  // a request for another site than the download's: nothing
  port.onMsg({ state: "needcookies", job: 1700000000123, url: "https://bank.example.net/" }); await settle0();
  const ans2 = plain(port.msgs).filter((m) => m.cookies);
  assert.equal(ans2.length, 2); assert.deepEqual(ans2[1].cookies, []);
  assert.equal(t.log.cookieQ.length, 1, "no cookies read for the other site");
});

// ---- the full page script only where and when it is needed (A9): a small stub on every page, the rest on demand
test("lazy page script: manifest has a small stub everywhere and the full script only on the feed sites", () => {
  const man = JSON.parse(fs.readFileSync(path.join(here, "..", "extension", "manifest.json"), "utf8"));
  const all = man.content_scripts.find((c) => c.matches.includes("<all_urls>"));
  assert.deepEqual(all.js, ["stub.js"]); assert.equal(all.all_frames, true);
  const feeds = man.content_scripts.find((c) => c.js.includes("content.js"));
  assert.ok(feeds && !feeds.matches.includes("<all_urls>") && feeds.matches.some((m) => m.includes("instagram.com")));
  assert.ok(fs.statSync(path.join(here, "..", "extension", "stub.js")).size < 3000, "the stub stays small");
});

test("lazy page script: a right-click, a progress card, a hint or a chooser put the full script into that tab first", async () => {
  const { log } = load({ lazy: true });
  log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://example.com/v.mp4", pageUrl: "https://example.com/", frameId: 2 }, { id: 3, url: "https://example.com/" });
  await settle0();
  const first = log.injected.find((x) => x.target.tabId === 3);
  assert.ok(first && first.files[0] === "content.js" && plain(first.target.frameIds) [0] === 2, "the clicked frame gets the full script");
  assert.ok(log.tabMsgs.some((m) => m.q === "hooknexa-target"), "then it is asked what was under the cursor");
  const progressShown = log.tabMsgs.some((m) => m.q === "hooknexa-progress");
  assert.ok(progressShown, "the card shows after the script is in");
});

test("unknown commands never reach the app", async () => {
  const { log, send } = load();
  await send({ q: "hooknexa-cmd", cmd: "rm -rf", id: "hooknexa1" }, me);
  assert.equal(log.native.length, 0);
});

test("Undo and Resume follow the same card again (watch with again=true)", async () => {
  for (const cmd of ["undo", "resume"]) {
    const { log, send } = load();
    await send({ q: "hooknexa-cmd", cmd, id: "hooknexa1700000000000" }, me);
    assert.equal(log.ports.length, 1);
    assert.deepEqual(plain(log.ports[0].msgs), [{ watch: true, since: 1700000000000, again: true }]);
  }
});

test("closing the card (✕) stops its progress stream", async () => {
  const { log, send } = load();
  await send({ q: "hooknexa-cmd", cmd: "undo", id: "hooknexa1700000000000" }, me);
  await send({ q: "hooknexa-dismiss", id: "hooknexa1700000000000" }, me);
  assert.equal(log.ports[0].disconnected, true);
});

test("what gets downloaded: the original image, the post, a link in the selection", () => {
  const { ctx } = load();
  const d = (info, tab, found) => JSON.parse(JSON.stringify(ctx.__decide(info, tab, found)));
  assert.equal(ctx.__originalImage("https://pbs.twimg.com/media/abc?format=jpg&name=small"), "https://pbs.twimg.com/media/abc?format=jpg&name=orig");
  assert.deepEqual(d({ mediaType: "image", srcUrl: "https://example.com/a.jpg", pageUrl: "https://example.com/p" }, { id: 1, url: "https://example.com/p" }, null),
                   { url: "https://example.com/a.jpg", kind: "image" });
  assert.deepEqual(d({ selectionText: " www.example.com/v/1 more", pageUrl: "https://x.org/" }, { id: 1, url: "https://x.org/" }, null),
                   { url: "https://www.example.com/v/1", kind: "video" });
  assert.equal(d({ pageUrl: "https://www.instagram.com/" }, { id: 1, url: "https://www.instagram.com/" }, { url: "https://www.instagram.com/p/XYZ/" }).url,
               "https://www.instagram.com/p/XYZ/");
  assert.deepEqual(d({ pageUrl: "https://example.com/page" }, { id: 1, url: "https://example.com/page" }, null), { url: "https://example.com/page", kind: "video" });
});

test("the platform list is exactly the reviewed one", () => {
  const m = SRC.match(/const PLATFORM = \/\(\^\|\\\.\)\((.*)\)\$\/;/);
  assert.ok(m, "PLATFORM regex not found");
  const got = m[1].split("|").map((d) => d.replace(/\\/g, "")).sort();
  const want = ["youtube.com", "youtu.be", "instagram.com", "tiktok.com", "x.com", "twitter.com", "reddit.com", "facebook.com", "fb.watch",
    "pinterest.[a-z.]+", "vimeo.com", "twitch.tv", "dailymotion.com", "threads.net", "threads.com", "snapchat.com", "linkedin.com", "bilibili.com", "kick.com"].sort();
  assert.deepEqual(got, want);
});

const tick = () => new Promise((r) => setTimeout(r, 30));

test("after HookNexa is updated (another build) the extension reloads itself", async () => {
  const { log, send } = load({ build: "bbbb2222" });
  await send({ q: "hooknexa-status" }, popupS);
  await tick();
  assert.equal(log.reloads, 1);
});

test("same build: no reload", async () => {
  const { log, send } = load({ build: "aaaa1111" });
  await send({ q: "hooknexa-status" }, popupS);
  await tick();
  assert.equal(log.reloads, 0);
});

test("a developer's copy without a build stamp is never reloaded", async () => {
  const { log, send } = load({ build: "bbbb2222", loaded: "" });
  await send({ q: "hooknexa-status" }, popupS);
  await tick();
  assert.equal(log.reloads, 0);
});

test("no reload while a card follows a download; it happens when the download ends", async () => {
  const { log, send } = load({ build: "bbbb2222" });
  await send({ q: "hooknexa-cmd", cmd: "undo", id: "hooknexa1700000000000" }, me);   // a card is now following a download
  await send({ q: "hooknexa-status" }, popupS);
  await tick();
  assert.equal(log.reloads, 0);
  log.ports[0].onMessage.addListener;   // the port's listeners were registered by watch()
  const portListeners = log.listeners.slice(-2);   // [onMessage, onDisconnect] of the watch port
  portListeners[0]({ state: "done" });
  await tick();
  assert.equal(log.reloads, 1);
});

test("on install / update the page script goes into the tabs that are already open (not into discarded ones)", async () => {
  const { log } = load();
  for (const f of log.installed) f({ reason: "update" });
  await tick();
  assert.deepEqual(plain(log.injected.map((o) => [o.target.tabId, o.target.allFrames, o.files[0]])), [[1, true, "stub.js"], [2, true, "stub.js"]]);
});

test("Instagram home feed: nothing is sent to the app, the page shows a hint instead", async () => {
  const { log } = load();
  await log.onClicked({ pageUrl: "https://www.instagram.com/", frameId: 0 }, { id: 5, url: "https://www.instagram.com/" });
  await tick();
  assert.equal(log.native.filter((m) => m.url).length, 0);
  assert.ok(log.tabMsgs.some((m) => m.q === "hooknexa-progress" && m.p.state === "hint"));
});

test("Instagram story: the exact story found by the page script is what gets downloaded", async () => {
  const { log } = load({ target: "https://www.instagram.com/stories/someone/#hooknexa-item=3" });
  await log.onClicked({ pageUrl: "https://www.instagram.com/stories/someone/", frameId: 0 }, { id: 5, url: "https://www.instagram.com/stories/someone/" });
  await tick();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1);
  assert.equal(sent[0].url, "https://www.instagram.com/stories/someone/#hooknexa-item=3");
});

test("toolbar 'Pick from the page': every frame of the active tab enters pick mode", async () => {
  const { ctx, log, send } = load();
  ctx.chrome.tabs.query = async () => [{ id: 9, url: "https://example.com/page" }];
  const r = await send({ q: "hooknexa-pick" }, popupS);
  assert.deepEqual(plain(r), { ok: true });
  assert.ok(log.tabMsgs.some((m) => m.q === "hooknexa-pick"));
});

test("'Pick from the page' says why it can't start: browser page, store, no site access", async () => {
  const { ctx, send } = load();
  ctx.chrome.tabs.query = async () => [{ id: 9, url: "chrome://settings/" }];
  assert.deepEqual(plain(await send({ q: "hooknexa-pick" }, popupS)), { ok: false, why: "locked" });
  ctx.chrome.tabs.query = async () => [{ id: 9, url: "https://chromewebstore.google.com/detail/x" }];
  assert.deepEqual(plain(await send({ q: "hooknexa-pick" }, popupS)), { ok: false, why: "locked" });
  // site access limited by the user: Chrome hides the address and refuses the page script
  ctx.chrome.tabs.query = async () => [{ id: 9 }];
  ctx.chrome.tabs.sendMessage = async () => { throw new Error("Could not establish connection. Receiving end does not exist."); };
  ctx.chrome.scripting.executeScript = async () => { throw new Error("Cannot access contents of the page. Extension manifest must request permission to access the respective host."); };
  assert.deepEqual(plain(await send({ q: "hooknexa-pick" }, popupS)), { ok: false, why: "access" });
});

test("pick a picture: downloaded at once, no questions", async () => {
  const { ctx, log, send } = load();
  await ctx.startPick({ id: 3, url: "https://example.com/" });   // the user started pick mode
  await send({ q: "hooknexa-picked", kind: "image", src: "https://cdn.example.com/a.jpg", url: null }, { id: "me", tab: { id: 3, url: "https://example.com/p" }, frameId: 0 });
  await tick();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1); assert.equal(sent[0].url, "https://cdn.example.com/a.jpg"); assert.equal(sent[0].mode, "image");
  assert.ok(!log.tabMsgs.some((m) => m.q === "hooknexa-choose"));
});

test("pick a video: the top frame asks; the answer (sound, 35-100 s) goes to the app", async () => {
  const { ctx, log, send } = load();
  await ctx.startPick({ id: 3, url: "https://example.com/" });   // the user started pick mode
  await send({ q: "hooknexa-picked", kind: "video", src: "blob:https://example.com/x", url: "https://www.youtube.com/watch?v=abc", duration: 120, at: 30, title: "T" },
             { id: "me", tab: { id: 3, url: "https://www.youtube.com/watch?v=abc" }, frameId: 0 });
  await tick();
  const ask = log.tabMsgs.find((m) => m.q === "hooknexa-choose");
  assert.ok(ask); assert.equal(ask.p.duration, 120); assert.equal(ask.p.at, 30);
  assert.ok(log.tabOpts.some((o) => o && o.frameId === 0));   // shown in the top frame, even when picked inside a frame
  assert.equal(log.native.filter((m) => m.url).length, 0);   // nothing downloads before the answer
  await send({ q: "hooknexa-go", id: ask.id, kind: "audio", section: { start: 35, end: 100 } }, tab3);
  await tick();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1);
  assert.deepEqual(plain({ url: sent[0].url, mode: sent[0].mode, section: sent[0].section }),
                   { url: "https://www.youtube.com/watch?v=abc", mode: "audio", section: { start: 35, end: 100 } });
});

test("a broken or reversed time range is dropped (the whole video instead), unknown answers are ignored", async () => {
  const { ctx, log, send } = load();
  await ctx.startPick({ id: 3, url: "https://example.com/" });   // the user started pick mode
  await send({ q: "hooknexa-picked", kind: "video", url: "https://example.com/v.mp4" }, { id: "me", tab: { id: 3, url: "https://example.com/" }, frameId: 0 });
  await tick();
  const ask = log.tabMsgs.find((m) => m.q === "hooknexa-choose");
  await send({ q: "hooknexa-go", id: "made-up", kind: "video" }, tab3);
  await send({ q: "hooknexa-go", id: ask.id, kind: "video", section: { start: 50, end: 10 } }, tab3);
  await tick();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1); assert.equal(sent[0].section, undefined);
});

const tick2 = () => new Promise((r) => setTimeout(r, 20));

test("right-click menu: HookNexa > Download, Audio only, Part of the video…, GIF…, Pick from the page…", async () => {
  const { log } = load();
  await log.installed[0]({ reason: "install" });
  await tick2();
  const ids = (log.menu || []).map((m) => m.id);
  assert.deepEqual(ids, ["hooknexa", "hooknexa-dl", "hooknexa-audio", "hooknexa-part", "hooknexa-part-page", "hooknexa-gif", "hooknexa-gif-page", "hooknexa-sep", "hooknexa-pick"]);
  // Part / GIF where they can work: on a video or audio element anywhere, on a whole page only on video sites
  const m = (id) => log.menu.find((x) => x.id === id);
  assert.deepEqual(plain(m("hooknexa-part").contexts), ["video", "audio"]);
  assert.deepEqual(plain(m("hooknexa-gif").contexts), ["video"]);
  for (const id of ["hooknexa-part-page", "hooknexa-gif-page"]) {
    assert.deepEqual(plain(m(id).contexts), ["page", "frame"]);
    assert.ok(m(id).documentUrlPatterns.includes("*://*.youtube.com/*") && !m(id).documentUrlPatterns.some((p) => p.includes("<all_urls>")));
  }
  assert.equal(m("hooknexa-part-page").title, m("hooknexa-part").title);
  assert.ok(log.menu.slice(1).every((m) => m.parentId === "hooknexa"));
  assert.equal(log.menu.find((m) => m.id === "hooknexa-dl").title, "\u200fتنزيل");   // the app said Arabic
});

test("menu > Audio only on a video page: the sound is downloaded", async () => {
  const { log } = load();
  await log.onClicked({ menuItemId: "hooknexa-audio", pageUrl: "https://www.youtube.com/watch?v=abc" }, { id: 3, url: "https://www.youtube.com/watch?v=abc" });
  await tick2();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1); assert.equal(sent[0].mode, "audio"); assert.equal(sent[0].url, "https://www.youtube.com/watch?v=abc");
});

test("menu > Part of the video…: asks in the page first, with the video's length and where it is playing", async () => {
  const { log } = load({ media: { kind: "video", url: null, dur: 300, cur: 42 } });
  await log.onClicked({ menuItemId: "hooknexa-part", mediaType: "video", pageUrl: "https://www.youtube.com/watch?v=abc" }, { id: 3, url: "https://www.youtube.com/watch?v=abc" });
  await tick2();
  const ask = log.tabMsgs.find((m) => m.q === "hooknexa-choose");
  assert.ok(ask); assert.equal(ask.p.part, true); assert.equal(ask.p.gif, false); assert.equal(ask.p.duration, 300); assert.equal(ask.p.at, 42);
  assert.equal(log.native.filter((m) => m.url).length, 0);
});

test("menu > Animated GIF…: the answer goes to the app as a GIF of that part", async () => {
  const { log, send } = load({ media: { kind: "video", url: null, dur: 60, cur: 10 } });
  await log.onClicked({ menuItemId: "hooknexa-gif", mediaType: "video", pageUrl: "https://example.com/v" }, { id: 3, url: "https://example.com/v" });
  await tick2();
  const ask = log.tabMsgs.find((m) => m.q === "hooknexa-choose");
  assert.equal(ask.p.gif, true);
  await send({ q: "hooknexa-go", id: ask.id, kind: "gif", section: { start: 10, end: 15 } }, tab3);
  await tick2();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1); assert.equal(sent[0].mode, "gif"); assert.deepEqual(plain(sent[0].section), { start: 10, end: 15 });
});

test("a sticker that only exists in the page (blob:) is read by the page and handed over as bytes", async () => {
  const { log } = load();
  await log.onClicked({ menuItemId: "hooknexa-dl", mediaType: "image", srcUrl: "blob:https://web.whatsapp.com/1234", pageUrl: "https://web.whatsapp.com/" },
                      { id: 3, url: "https://web.whatsapp.com/" });
  await tick2();
  assert.ok(log.tabMsgs.some((m) => m.q === "hooknexa-blob" && m.url === "blob:https://web.whatsapp.com/1234"));
  const sent = log.native.filter((m) => m.data);
  assert.equal(sent.length, 1); assert.equal(sent[0].data, "R0lGODlh"); assert.equal(sent[0].mode, "image"); assert.equal(sent[0].url, undefined);
});

test("a page picture that can't be read: nothing is sent", async () => {
  const { log } = load({ blob: {} });
  await log.onClicked({ menuItemId: "hooknexa-dl", mediaType: "image", srcUrl: "blob:https://x.com/1", pageUrl: "https://x.com/" }, { id: 3, url: "https://x.com/" });
  await tick2();
  assert.equal(log.native.filter((m) => m.data || m.url).length, 0);
});

test("GIPHY: any copy of a GIF (still, small, WebP, MP4) becomes the original animated GIF", () => {
  const { ctx } = load();
  const o = (u) => ctx.__originalImage(u);
  assert.equal(o("https://media2.giphy.com/media/v1.Y2lkPTc5/3o7TKSjRrfIPjeiVyM/200w.webp?cid=x&rid=200w.webp&ct=g"), "https://media2.giphy.com/media/v1.Y2lkPTc5/3o7TKSjRrfIPjeiVyM/giphy.gif");
  assert.equal(o("https://media.giphy.com/media/3o7TKSjRrfIPjeiVyM/giphy_s.gif"), "https://media.giphy.com/media/3o7TKSjRrfIPjeiVyM/giphy.gif");
  assert.equal(o("https://i.giphy.com/3o7TKSjRrfIPjeiVyM.webp"), "https://i.giphy.com/3o7TKSjRrfIPjeiVyM.gif");
  assert.equal(o("https://example.com/a.webp"), "https://example.com/a.webp");
});

test("Part of the video still works when Chrome stopped the background while you chose the times", async () => {
  const session = {};
  const first = load({ session, media: { kind: "video", url: null, dur: 60, cur: 5 } });
  await first.log.onClicked({ menuItemId: "hooknexa-part", mediaType: "video", pageUrl: "https://www.youtube.com/shorts/abc" }, { id: 3, url: "https://www.youtube.com/shorts/abc", title: "(447) A clip - YouTube" });
  await tick2();
  const ask = first.log.tabMsgs.find((m) => m.q === "hooknexa-choose");
  assert.equal(ask.p.title, "A clip");   // no notification count, no site name
  const second = load({ session });     // a brand-new background: its memory is empty
  await second.send({ q: "hooknexa-go", id: ask.id, kind: "video", section: { start: 0, end: 30 } }, tab3);
  await tick2();
  const sent = second.log.native.filter((m) => m.url);
  assert.equal(sent.length, 1);
  assert.deepEqual(plain({ url: sent[0].url, section: sent[0].section }), { url: "https://www.youtube.com/shorts/abc", section: { start: 0, end: 30 } });
  assert.equal(Object.keys(session).length, 0);   // answered questions are removed
});

test("the popup can ask which version of the background is running", async () => {
  const { send } = load();
  assert.deepEqual(plain(await send({ q: "hooknexa-proto" }, popupS)), { proto: 5 });
});

test("playlists: which pages get the 'whole playlist' button", () => {
  const { ctx } = load();
  const k = (u) => ctx.__listKind(u);
  assert.equal(k("https://www.youtube.com/playlist?list=PLabc"), 2);
  assert.equal(k("https://www.youtube.com/@someone/videos"), 2);
  assert.equal(k("https://www.youtube.com/watch?v=abc&list=PLabc"), 1);
  assert.equal(k("https://www.youtube.com/watch?v=abc&list=RDabc"), 0);   // a mix is not a real list
  assert.equal(k("https://www.youtube.com/watch?v=abc"), 0);
  assert.equal(k("chrome://extensions"), 0);
});

test("one click on 'whole playlist' sends the page with mode list; nothing on a page that is not a list", async () => {
  let { log, send } = load({ active: { id: 3, url: "https://www.youtube.com/watch?v=abc&list=PLabc" } });
  assert.deepEqual(plain(await send({ q: "hooknexa-list" }, popupS)), { kind: 1 });
  await send({ q: "hooknexa-page", kind: "list" }, popupS);
  await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r));
  const m = log.native.find((x) => x.mode === "list");
  assert.ok(m && m.url === "https://www.youtube.com/watch?v=abc&list=PLabc");
  ({ log, send } = load({ active: { id: 3, url: "https://example.com/a.zip" } }));
  await send({ q: "hooknexa-page", kind: "list" }, popupS);
  await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r));
  assert.equal(log.native.filter((x) => x.mode === "list").length, 0);
});

// ---- browser downloads handed to the app: ON from install (the "downloads" permission is in the manifest), one switch
// in the toolbar menu turns it off. The browser's copy stays paused until the app has real bytes on disk.
const big = { id: 5, url: "https://files.example.com/get?id=1", finalUrl: "https://cdn.example.com/a.zip", filename: "C:\\Users\\me\\Downloads\\photos.zip",
              referrer: "https://files.example.com/page", totalBytes: 50 * 1024 * 1024, state: "in_progress", incognito: false, mime: "application/zip", startTime: "2026-12-22T10:00:00.123Z" };
const KEPT = { id: 5, start: big.startTime };   // what the extension keeps of it (R8-2)
const settle = async () => { for (let i = 0; i < 4; i++) await new Promise((r) => setImmediate(r)); };
// a hand-off's watch follows only its own job (M-1): the app's messages carry the hand-off's stamp as "job". The helper's
// port adds that stamp to a message without one (what the app sends for this file); port.raw sends exactly what is given.
async function created(opts, item) {
  const t = load({ downloads: true, active: { id: 9, url: "https://files.example.com/page" }, ...opts });
  await t.log.onDownload(item); await settle();
  const sent = t.log.native.find((m) => m.url);
  t.stamp = sent ? sent.stamp : undefined;
  for (const port of t.log.ports) { const raw = port.onMsg; port.raw = raw; port.onMsg = (p) => raw(p && p.job === undefined ? { ...p, job: t.stamp } : p); }
  return t;
}

test("hand-off is ON by default: a big browser download is paused and sent to the app as a file (final link, page, name; no cookies until the server wants the account)", async () => {
  const { log, stamp } = await created({ cookies: [{ domain: "cdn.example.com", name: "sid", value: "1", path: "/", secure: true, hostOnly: true }] }, big);
  const m = plain(log.native[0]);
  assert.equal(m.mode, "file"); assert.equal(m.url, big.finalUrl); assert.equal(m.name, "photos.zip"); assert.equal(m.referer, big.referrer);
  assert.equal(log.cookieQ, undefined, "no cookies read"); assert.equal(m.cookies.length, 0);
  // the server answered 401/403 or a sign-in page: the app asks on the port, the extension answers with that site's cookies only
  log.ports[0].onMsg({ state: "needcookies", url: big.finalUrl }); await settle();
  const ans = plain(log.ports[0].msgs).find((x) => x.cookies);
  assert.ok(ans && ans.cookies.length === 1 && ans.job === stamp);
  assert.deepEqual(plain(log.cookieQ), [{ url: big.finalUrl }]);
  assert.deepEqual(plain(log.dl), [["pause", 5]], "the browser's copy still waits");
  assert.deepEqual(plain(log.dl), [["pause", 5]], "the browser's copy is only paused, not removed, while the app has nothing yet");
  assert.equal(log.ports.length, 1, "the page card (and the hand-off) follow it");
});

test("hand-off: the browser's copy stays (paused) until the app has the WHOLE file of the expected size; only then is it removed", async () => {
  const { log } = await created({}, big);
  const port = log.ports[0];
  assert.equal(plain(log.native[0]).size, big.totalBytes, "the expected size goes with the file");
  port.onMsg({ state: "downloading", pct: 40, bytes: 20 * 1024 * 1024 }); await settle();
  assert.deepEqual(plain(log.dl), [["pause", 5]], "bytes alone are not enough");
  port.onMsg({ state: "done", pct: 100, bytes: big.totalBytes }); await settle();
  assert.deepEqual(plain(log.dl), [["pause", 5], ["cancel", 5], ["erase", 5]]);
});

test("hand-off: done but of another size, or an error after bytes -> the browser's own copy continues", async () => {
  for (const end of [{ state: "done", bytes: 123 }, { state: "error" }, { state: "lost" }]) {
    const { log } = await created({}, big);
    log.ports[0].onMsg({ state: "downloading", pct: 3, bytes: 2000000 }); await settle();
    log.ports[0].onMsg(end); await settle();
    assert.deepEqual(plain(log.dl), [["pause", 5], ["resume", 5]], JSON.stringify(end));
  }
});

test("hand-off: the user's Cancel (card or app, marked by: user) stops the browser's copy too, so the card's Cancelled is true (L-2)", async () => {
  const { log } = await created({}, big);
  log.ports[0].onMsg({ state: "downloading", pct: 10, bytes: 1000 }); await settle();
  log.ports[0].onMsg({ state: "cancelled", by: "user" }); await settle();
  assert.deepEqual(plain(log.dl), [["pause", 5], ["cancel", 5], ["erase", 5]]);
  const cards = log.tabMsgs.filter((m) => m.q === "hooknexa-progress").map((m) => m.p);
  assert.equal(cards[cards.length - 1].state, "cancelled");
  assert.ok(!cards[cards.length - 1].kept, "nothing kept: the card says Cancelled");
});

test("hand-off: when the browser's copy can't be stopped, the card says so (kept) instead of a plain Cancelled (L-2)", async () => {
  const { log } = await created({ cancelFails: true }, big);
  log.ports[0].onMsg({ state: "cancelled", by: "user" }); await settle();
  const cards = log.tabMsgs.filter((m) => m.q === "hooknexa-progress").map((m) => m.p);
  const last = cards[cards.length - 1];
  assert.equal(last.state, "cancelled"); assert.equal(last.kept, true);
  assert.ok(!plain(log.dl).some((d) => d[0] === "resume"), "never resumed by us after the user's Cancel");
});

// ---- M3 (last review): a download whose folder the user chose in the browser stays in the browser
test("M3: the app is told the folder the browser settled on, any letters in it; when the app says it is not the ordinary one the browser goes on with its copy, without a mark on the icon", async () => {
  const ar = await created({}, { ...big, filename: "C:\\Users\\سالم\\Downloads\\photos.zip" });
  assert.equal(plain(ar.log.native[0]).folder, "C:\\Users\\سالم\\Downloads");
  const { log } = await created({ stay: true }, { ...big, filename: "D:\\Work\\report.zip" });
  assert.equal(plain(log.native[0]).folder, "D:\\Work");
  assert.deepEqual(plain(log.dl), [["pause", 5], ["resume", 5]]);
  assert.equal(log.ports.length, 0, "nothing is followed"); assert.deepEqual(mine({ log }), []);
  assert.ok(!(log.badges || []).some((b) => b === "!"), "no warning: nothing went wrong");
});
test("M3: a file whose folder the browser doesn't tell is never taken", async () => {
  const { log } = await created({}, { ...big, filename: "photos.zip" });
  assert.equal(log.native.length, 0); assert.deepEqual(log.dl, []);
});

// ---- M-1 (audit r6): a hand-off's watch follows only its own job, end to end
const second = { ...big, id: 6, url: "https://files.example.com/get?id=2", finalUrl: "https://cdn.example.com/b.zip", filename: "C:\\Users\\me\\Downloads\\b.zip" };
async function two() {
  const t = load({ downloads: true, active: { id: 9, url: "https://files.example.com/page" } });
  await t.log.onDownload(big); await settle(); await t.log.onDownload(second); await settle();
  const [h, d] = t.log.native.filter((m) => m.url).map((m) => m.stamp);
  return { ...t, h, d };
}
test("M-1: each hand-off carries its own stamp, and its watch asks the host for that job only (own)", async () => {
  const { log, h, d } = await two();
  assert.ok(Number.isSafeInteger(h) && h > 0 && Number.isSafeInteger(d) && d > 0 && h !== d, JSON.stringify([h, d]));
  assert.equal(log.ports.length, 2);
  assert.deepEqual(plain(log.ports[0].msgs[0]), { watch: true, since: h, handoff: true, own: true });
  assert.deepEqual(plain(log.ports[1].msgs[0]), { watch: true, since: d, handoff: true, own: true });
});
test("M-1: another download's Cancel, done or error reaching a hand-off's port never cancels, erases or resumes its browser copy, nor shows on its card", async () => {
  for (const foreign of [(d) => ({ job: d, state: "cancelled", by: "user" }), (d) => ({ job: d, state: "done", bytes: big.totalBytes, file: "C:\\d\\a.zip" }),
                         (d) => ({ job: d, state: "error" }), (d) => ({ job: d, state: "cancelled" }), (d) => ({ state: "done", bytes: big.totalBytes }),
                         (d) => ({ job: d, state: "needcookies", url: big.finalUrl })]) {
    const { log, d } = await two();
    const cardsBefore = log.tabMsgs.length;
    log.ports[0].onMsg(foreign(d)); await settle();
    assert.deepEqual(plain(log.dl), [["pause", 5], ["pause", 6]], JSON.stringify(foreign(d)));
    assert.equal(log.tabMsgs.length, cardsBefore, "not shown on the hand-off's card: " + JSON.stringify(foreign(d)));
    assert.ok(!plain(log.ports[0].msgs).some((m) => m.cookies), "no cookies for another job");
  }
});
test("M-1: the hand-off's own Cancel reaches only its own copy; the host's own 'lost' (no job) still gives it back", async () => {
  const { log, h, d } = await two();
  log.ports[1].onMsg({ job: d, state: "cancelled", by: "user" }); await settle();
  assert.deepEqual(plain(log.dl), [["pause", 5], ["pause", 6], ["cancel", 6], ["erase", 6]]);
  log.ports[0].onMsg({ state: "lost" }); await settle();
  assert.deepEqual(plain(log.dl).slice(4), [["resume", 5]]);
  assert.ok(h > 0);
});

// ---- R7-1 (audit r7): nothing but the end of the job (or the host's own end) may drop a hand-off's watch
const mine = (t) => t.log.stored ? Object.keys(t.log.stored).filter((k) => k.startsWith("handoff:")) : [];
test("R7-1: closing a hand-off's card (X) only hides it: the watch goes on, and done / error / Cancel still reach the browser's copy", async () => {
  for (const [end, want] of [[{ state: "done", bytes: big.totalBytes }, [["cancel", 5], ["erase", 5]]], [{ state: "error" }, [["resume", 5]]],
                             [{ state: "cancelled", by: "user" }, [["cancel", 5], ["erase", 5]]], [{ state: "lost" }, [["resume", 5]]]]) {
    const t = await created({}, big), port = t.log.ports[0];
    port.onMsg({ state: "downloading", bytes: 10 }); await settle();
    const sent = t.log.tabMsgs.length;
    await t.send({ q: "hooknexa-dismiss", id: "hooknexa" + t.stamp }, { id: "me", tab: { id: 9 } }); await settle();
    assert.equal(port.disconnected, false, "the port stays: " + JSON.stringify(end));
    port.onMsg({ state: "downloading", bytes: 20 }); await settle();
    assert.equal(t.log.tabMsgs.length, sent, "a closed card doesn't come back, not even on the tab's next page");
    port.onMsg(end); await settle();
    assert.deepEqual(plain(t.log.dl).slice(1), want, JSON.stringify(end));
    assert.equal(port.disconnected, true, "ended: the port is closed");
  }
});
test("R7-1: X on an ordinary download's card still ends its watch (nothing of the browser's waits for it)", async () => {
  const t = load();
  t.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  const since = t.log.ports[0].msgs[0].since;
  await t.send({ q: "hooknexa-dismiss", id: "hooknexa" + since }, { id: "me", tab: { id: 3 } });
  assert.equal(t.log.ports[0].disconnected, true);
});
test("R7-1: a card command naming a hand-off's card (undo, resume) never replaces its watch", async () => {
  for (const cmd of ["undo", "resume"]) {
    const t = await created({}, big);
    await t.send({ q: "hooknexa-cmd", cmd, id: "hooknexa" + t.stamp, job: t.stamp }, { id: "me", tab: { id: 9 } }); await settle();
    assert.equal(t.log.ports.length, 1, cmd); assert.equal(t.log.ports[0].disconnected, false, cmd);
  }
});
test("R7-1: the extension never reloads itself while a hand-off is being made (paused, its watch not there yet), and does once it has ended", async () => {
  const t = load({ downloads: true, build: "bbbb2222", loaded: "1.0.0+aaaa1111", active: { id: 9, url: "https://files.example.com/page" } });
  let go; t.ctx.chrome.downloads.pause = (id) => new Promise((r) => { t.log.dl.push(["pause", id]); go = r; });
  t.log.onDownload(big); await settle();
  t.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle(); await settle();
  t.log.ports[0].onMsg({ job: 1, state: "done" }); await settle();
  assert.equal(t.log.reloads, 0, "the browser's copy is paused and nobody would follow it");
  go(); await settle(); await settle();
  const port = t.log.ports[1], stamp = t.log.native.find((m) => m.mode === "file").stamp;
  assert.equal(t.log.reloads, 0);
  port.onMsg({ job: stamp, state: "done", bytes: big.totalBytes }); await settle(); await settle();
  assert.equal(t.log.reloads, 1, "ended: the update may load now");
});
test("R7-1: a hand-off is remembered (stamp, browser download id and its start time only) before the pause, and forgotten at every end", async () => {
  const t0 = load({ downloads: true, active: { id: 9, url: "https://files.example.com/page" } });
  let had = null; t0.ctx.chrome.downloads.pause = async () => { had = plain(t0.log.stored || {}); throw new Error("gone"); };
  await t0.log.onDownload(big); await settle();
  assert.deepEqual(Object.entries(had).filter(([k]) => k.startsWith("handoff:")).map(([, v]) => v), [KEPT]); assert.deepEqual(mine(t0), [], "the pause failed: nothing to follow");
  for (const end of [(p) => p.onMsg({ state: "done", bytes: big.totalBytes }), (p) => p.onMsg({ state: "error" }), (p) => p.onMsg({ state: "cancelled", by: "user" }), (p) => p.onGone()]) {
    const t = await created({}, big);
    assert.deepEqual(mine(t), ["handoff:" + t.stamp]); assert.deepEqual(plain(t.log.stored["handoff:" + t.stamp]), KEPT);
    assert.ok(!JSON.stringify(t.log.stored).includes("example.com"), "no link is kept");
    end(t.log.ports[0]); await settle();
    assert.deepEqual(mine(t), []);
  }
  const no = await created({ noApp: true }, big);
  assert.deepEqual(mine(no), [], "the app didn't take it");
});
test("R7-1: after the background is started again (stopped by the browser, reloaded, browser restarted) an open hand-off is followed on, with its cookies' jar and size", async () => {
  const S = 1766300000001234;
  for (const [end, want] of [[{ state: "done", bytes: big.totalBytes }, [["cancel", 5], ["erase", 5]]], [{ state: "done", bytes: 7 }, [["resume", 5]]],
                             [{ state: "lost", job: undefined }, [["resume", 5]]], [{ state: "cancelled", by: "user" }, [["cancel", 5], ["erase", 5]]]]) {
    const t = load({ downloads: true, stored: { ["handoff:" + S]: KEPT, handoff: true }, browserItems: [{ ...big, cookieStoreId: "firefox-container-2" }], moz: true,
                     cookies: [{ domain: "cdn.example.com", name: "sid", value: "1", path: "/", secure: true, hostOnly: true }] });
    await settle();
    assert.equal(t.log.ports.length, 1); assert.deepEqual(plain(t.log.ports[0].msgs[0]), { watch: true, since: S, handoff: true, own: true });
    assert.equal(t.log.native.filter((m) => m.url).length, 0, "not sent to the app a second time");
    t.log.ports[0].onMsg({ job: S, state: "needcookies", url: big.finalUrl }); await settle();
    assert.equal(plain(t.log.cookieQ)[0].storeId, "firefox-container-2");
    t.log.ports[0].onMsg({ job: S, ...end }); await settle();
    assert.deepEqual(plain(t.log.dl), want, JSON.stringify(end));
  }
  const gone = load({ downloads: true, stored: { ["handoff:" + S]: KEPT }, browserItems: [], timers: true }); await settle0(); await settle0();
  assert.equal(gone.log.ports.length, 0, "the browser no longer has it: nothing to follow");
  const junk = load({ downloads: true, stored: { "handoff:x": KEPT, ["handoff:" + S]: { id: 5 } }, browserItems: [big] }); await settle();
  assert.equal(junk.log.ports.length, 0);
});
// Audit r8 R8-2: Firefox numbers downloads from 1 again in every session, so after a restart the kept number is another download's
const kept = async (o) => { const opts = { downloads: true, timers: true, ...o, stored: { ["handoff:" + R82]: { ...KEPT } } }, t = load(opts); await settle0(); await settle0(); return { ...t, left: () => Object.keys(opts.stored) }; };
const R82 = 1766300000001234;
test("audit r8 R8-2: after a restart of Firefox the hand-off is found by its start time, and the download that now has its number is left alone", async () => {
  const other = { ...big, id: 5, startTime: "2026-12-22T11:00:00.000Z", totalBytes: -1 }, ours = { ...big, id: 2 };
  for (const [end, want] of [[{ state: "lost", job: undefined }, [["resume", 2]]], [{ state: "cancelled", by: "user" }, [["cancel", 2], ["erase", 2]]], [{ state: "done", bytes: big.totalBytes }, [["cancel", 2], ["erase", 2]]]]) {
    const t = await kept({ moz: true, browserItems: [other, ours] });
    assert.equal(t.log.ports.length, 1);
    t.log.ports[0].onMsg({ job: R82, ...end }); await settle();
    assert.deepEqual(plain(t.log.dl), want, JSON.stringify(end)); assert.deepEqual(t.left(), []);
  }
  for (const moz of [true, false]) {
    const t = await kept({ moz, browserItems: [other] });
    assert.equal(t.log.ports.length, 0); assert.deepEqual(plain(t.log.dl), [], "ours is gone: the other one is not touched"); assert.deepEqual(t.left(), []);
  }
});
test("audit r8 R8-2: a search that fails or finds nothing yet at start is tried again; one that never works keeps the memory for the next start", async () => {
  for (const o of [{ searchFails: 1 }, { searchFails: 3 }, { searchEmpty: 2 }]) {
    const t = await kept({ ...o, browserItems: [big] });
    assert.equal(t.log.ports.length, 1, JSON.stringify(o));
    t.log.ports[0].onMsg({ state: "lost" }); await settle();
    assert.deepEqual(plain(t.log.dl), [["resume", 5]]); assert.deepEqual(t.left(), []);
  }
  const never = await kept({ searchFails: 99, browserItems: [big] });
  assert.equal(never.log.ports.length, 0); assert.deepEqual(never.left(), ["handoff:" + R82]); assert.ok(never.log.searches <= 5);
});
test("audit r8 R8-2: two downloads that started in the same millisecond: Firefox can't tell them apart, so none is cancelled and both go on; the others go by the number too", async () => {
  const twin = { ...big, id: 6 };
  const f = await kept({ moz: true, browserItems: [big, twin] });
  assert.equal(f.log.ports.length, 0); assert.deepEqual(plain(f.log.dl), [["resume", 5], ["resume", 6]]); assert.deepEqual(f.left(), []);
  const c = await kept({ browserItems: [twin, big] });
  c.log.ports[0].onMsg({ job: R82, state: "cancelled", by: "user" }); await settle();
  assert.deepEqual(plain(c.log.dl), [["cancel", 5], ["erase", 5]]);
});

test("hand-off: the app fails, loses the job or the port dies before any byte -> the browser resumes its own copy", async () => {
  for (const end of [(p) => p.onMsg({ state: "error", msg: "403" }), (p) => p.onMsg({ state: "lost" }), (p) => p.onMsg({ state: "cancelled" }), (p) => p.onGone()]) {
    const { log } = await created({}, big);
    end(log.ports[0]); await settle();
    assert.deepEqual(plain(log.dl), [["pause", 5], ["resume", 5]]);
  }
});

test("hand-off: no type is both risky (stays in the browser) and one of the big kinds taken by default (archives, video, sound)", () => {
  // the lists as written in background.js; .cab became risky in S-3 and must never be added to the taken archives
  const grab = (name) => vm.runInNewContext(SRC.match(new RegExp("^const " + name + " = ([\\s\\S]*?);\\n", "m"))[1]);
  const RISKY = grab("RISKY"), RISKY_MIME = grab("RISKY_MIME"), BIG_NAME = grab("BIG_NAME"), BIG_MIME = grab("BIG_MIME");
  const bigExts = BIG_NAME.source.match(/\(([^)]*)\)/)[1].split("|");
  const riskyExts = RISKY.source.match(/\(([^)]*)\)\$/)[1].replace(/^\(/, "").split("|");
  assert.ok(bigExts.length > 10 && riskyExts.length > 100 && riskyExts.includes("cab"));
  for (const e of bigExts) assert.ok(!RISKY.test("x." + e), "taken and risky: ." + e);
  for (const e of riskyExts) assert.ok(!BIG_NAME.test("x." + e), "risky and taken: ." + e);
  const bigMimes = BIG_MIME.source.split("^application\\/(")[1].replace(/\)\$$/, "").split("|").map((m) => "application/" + m.replace(/\\/g, ""));
  assert.ok(bigMimes.includes("application/zip"));
  for (const m of bigMimes) assert.ok(!RISKY_MIME.test(m), "taken and risky: " + m);
});

test("hand-off: programs, scripts, installers and links stay in the browser with its own checks (and anything it flags as dangerous)", async () => {
  for (const n of ["setup.exe", "a.msi", "a.msix", "a.appx", "run.bat", "run.cmd", "x.com", "x.scr", "x.ps1", "x.psm1", "x.vbs", "x.vbe", "x.js", "x.jse",
                   "x.wsf", "x.wsh", "x.hta", "x.lnk", "x.url", "x.reg", "x.dll", "x.jar", "x.cpl", "x.msp", "x.application", "x.appref-ms",
                   // S-3: remote desktop, sandbox, Office add-ins / web queries / binary workbooks, Access, update packages, certificates
                   "x.rdp", "x.wsb", "x.xlsb", "x.iqy", "x.slk", "x.scf", "x.vsto", "x.msu", "x.cab", "x.accde", "x.mdb", "x.jnlp", "x.cer", "x.p7b",
                   // S-6: Chromium's Windows-dangerous types (scripts, Visio macros, Access/Exchange shortcuts...) and shell scripts
                   "invoice.pyw", "x.py", "x.pyz", "x.rb", "x.pl", "x.vbscript", "x.vsdm", "x.mad", "x.xnk", "x.swf", "x.crx", "x.sh", "x.ahk",
                   // I-6 (audit r5): Windows themes (a double-click applies them and loads what they point to: ThemeBleed, NTLM leaks)
                   "x.theme", "x.themepack", "x.desktopthemepackfile"]) {
    const { log } = await created({}, { ...big, finalUrl: "https://cdn.example.com/" + n, filename: "C:\\d\\" + n });
    assert.equal(log.native.length, 0, n); assert.deepEqual(log.dl, [], n);
  }
  const d = await created({}, { ...big, danger: "file" });
  assert.equal(d.log.native.length, 0, "the browser flagged it");
  const ok = await created({}, { ...big, danger: "safe" });
  assert.equal(ok.log.native.length, 1);
});

test("hand-off: a download made by a form (POST) stays in the browser (HookNexa can't ask for it again)", async () => {
  const t = load({ downloads: true, active: { id: 9, url: "https://files.example.com/page" } });
  t.log.onBefore({ method: "POST", url: big.finalUrl, tabId: 9, type: "main_frame" });
  await t.log.onDownload(big); await settle();
  assert.equal(t.log.native.length, 0); assert.deepEqual(t.log.dl, []);
});

test("hand-off: turned off in the toolbar menu -> the browser keeps every download", async () => {
  const { log } = await created({ store: { handoff: false } }, big);
  assert.equal(log.native.length, 0); assert.deepEqual(log.dl, []);
});

test("hand-off: small files, unknown sizes of page-like types, web pages, private windows, page-made files and other extensions' downloads stay in the browser", async () => {
  for (const item of [{ ...big, totalBytes: 300 * 1024 }, { ...big, incognito: true }, { ...big, url: "blob:https://a.com/x", finalUrl: "blob:https://a.com/x" },
                      { ...big, url: "data:text/plain,hi", finalUrl: "data:text/plain,hi" },
                      { ...big, byExtensionId: "other" }, { ...big, state: "complete" }, { ...big, mime: "text/html" },
                      { ...big, totalBytes: 0, fileSize: 0, finalUrl: "https://example.com/export?id=3", filename: "", mime: "text/csv" }]) {
    const { log } = await created({}, item);
    assert.equal(log.native.length, 0, JSON.stringify(item)); assert.deepEqual(log.dl, []);
  }
  // size not given by the server: taken when the type is one of the big kinds (installer, archive, disc image, video, sound)
  const { log } = await created({}, { ...big, totalBytes: -1, fileSize: -1 });
  assert.equal(log.native.length, 1);
  const any = await created({ store: { handoffMin: 0 } }, { ...big, totalBytes: 300 * 1024 });   // "any size"
  assert.equal(any.log.native.length, 1);
});

test("hand-off: the app is missing -> the browser simply continues its download", async () => {
  const { log } = await created({ noApp: true }, big);
  assert.deepEqual(plain(log.dl), [["pause", 5], ["resume", 5]]);
});

test("hand-off: the downloads listener is there from the start (no permission to ask for)", async () => {
  const t = load({ downloads: true });
  assert.equal(typeof t.log.onDownload, "function");
  const man = JSON.parse(fs.readFileSync(path.join(here, "..", "extension", "manifest.json"), "utf8"));
  assert.ok(man.permissions.includes("downloads"));
  assert.ok(!(man.optional_permissions || []).includes("downloads"));
});

test("'This video only' on a video inside a playlist sends the video without its list (the Settings switch cannot turn it into the list)", async () => {
  const { log, send } = load({ active: { id: 3, url: "https://www.youtube.com/watch?v=abc&list=PLabc&index=4&pp=x" } });
  await send({ q: "hooknexa-page", kind: "video", only: true }, popupS);
  for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r));
  const m = log.native.find((x) => x.mode === "video");
  assert.ok(m, "a video was sent");
  assert.equal(m.url, "https://www.youtube.com/watch?v=abc");
});

test("playlists: any YouTube subdomain is YouTube (no list of named subdomains)", () => {
  const { ctx } = load();
  assert.equal(ctx.__listKind("https://m.youtube.com/playlist?list=PLabc"), 2);
  assert.equal(ctx.__listKind("https://de.youtube.com/watch?v=abc&list=PLabc"), 1);
  assert.ok(!/music/.test(fs.readFileSync(path.join(here, "..", "extension", "background.js"), "utf8").match(/function listKind[\s\S]*?\n}/)[0]));
});

test("the right-click menu follows the app's language as soon as the app answers in another one (no browser restart)", async () => {
  const opts = { lang: "en", stored: { lang: "ar" } };
  const { log, send } = load(opts);
  await send({ q: "hooknexa-status" }, popupS);
  for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r));
  assert.ok((log.menu || []).some((m) => m.id === "hooknexa-dl" && m.title === "Download"), "menu rebuilt in English");
  assert.equal(opts.stored.lang, "en");
});

test("app not reachable: the menu is in the browser's language, not Arabic for everyone", async () => {
  const opts = { noApp: true, uiLang: "en-US" };
  const { log } = load(opts);
  log.installed[0]({ reason: "install" });
  for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r));
  assert.ok((log.menu || []).some((m) => m.id === "hooknexa-dl" && m.title === "Download"));
});

test("listKind follows the shared list table (tests/list_kinds.json, the app's self test reads it too)", () => {
  const { ctx } = load();
  const t = JSON.parse(fs.readFileSync(path.join(here, "list_kinds.json"), "utf8"));
  const wrong = t.cases.filter(([u, k]) => ctx.__listKind(u) !== k).map(([u, k]) => `${u}: ${ctx.__listKind(u)} (want ${k})`);
  assert.deepEqual(wrong, []);
});

test("L3 + L4: sites can't spot the extension by a fixed resource link, and it never runs in private windows", () => {
  const man = JSON.parse(fs.readFileSync(path.join(here, "..", "extension", "manifest.json"), "utf8"));
  assert.equal(man.incognito, "not_allowed");
  for (const w of man.web_accessible_resources) assert.equal(w.use_dynamic_url, true);
});

test("L4: a download asked for from a private tab goes nowhere (no cookies read, nothing sent)", async () => {
  const { log, send } = load();
  const tab = { id: 3, url: "https://example.com/p", incognito: true };
  await log.onClicked({ menuItemId: "hooknexa-video", mediaType: "video", srcUrl: "https://example.com/v.mp4", pageUrl: tab.url }, tab);
  await send({ q: "hooknexa-picked", kind: "image", src: "https://cdn.example.com/a.jpg" }, { id: "me", tab, frameId: 0 });
  await tick2();
  assert.equal(log.native.filter((m) => m.url || m.data).length, 0);
  assert.equal((log.cookieQ || []).length, 0);
});

test("L5: a pick counts only after the user started pick mode on that tab, once; choices have unguessable ids and answer only from their own tab", async () => {
  const { ctx, log, send } = load();
  await send({ q: "hooknexa-picked", kind: "image", src: "https://cdn.example.com/a.jpg" }, { id: "me", tab: { id: 3, url: "https://example.com/p" }, frameId: 0 });
  await tick2();
  assert.equal(log.native.filter((m) => m.url).length, 0);   // nobody started pick mode: a page can't make one up
  await ctx.startPick({ id: 3, url: "https://example.com/p" });
  await send({ q: "hooknexa-picked", kind: "video", url: "https://example.com/v.mp4" }, { id: "me", tab: { id: 3, url: "https://example.com/p" }, frameId: 0 });
  await send({ q: "hooknexa-picked", kind: "image", src: "https://cdn.example.com/b.jpg" }, { id: "me", tab: { id: 3, url: "https://example.com/p" }, frameId: 0 });
  await tick2();
  assert.equal(log.native.filter((m) => m.url).length, 0);   // the second pick of one session is ignored
  const ask = log.tabMsgs.find((m) => m.q === "hooknexa-choose");
  assert.match(ask.id, /^hooknexa-choose-[0-9a-f-]{36}$/);
  await send({ q: "hooknexa-go", id: ask.id, kind: "video" }, { id: "me", tab: { id: 9 } });   // another tab
  await tick2();
  assert.equal(log.native.filter((m) => m.url).length, 0);
  await send({ q: "hooknexa-go", id: ask.id, kind: "video" }, { id: "me", tab: { id: 3 } });
  await tick2();
  assert.equal(log.native.filter((m) => m.url).length, 1);
});

test("L13: the tests' hook in the page script is called only when it is a function (a page element of that name does nothing)", () => {
  const src = fs.readFileSync(path.join(here, "..", "extension", "content.js"), "utf8");
  assert.match(src, /typeof window\.__hooknexaTestHook === "function"/);
});

test("H-A: Chrome's shape (no file name yet): nothing is taken until the name is known, and a program by name or type never is", async () => {
  const { log } = load({ downloads: true });
  const chromeItem = { id: 21, url: "https://evil.example/dl?id=1", finalUrl: "https://evil.example/dl?id=1", filename: "", referrer: "https://evil.example/",
                       totalBytes: 5 * 1024 * 1024, state: "in_progress", incognito: false, danger: "safe", mime: "application/x-msdownload" };
  await log.onDownload(chromeItem);
  await tick2();
  assert.equal(log.dl.length, 0); assert.equal(log.native.filter((m) => m.url).length, 0);   // nothing paused, nothing sent before the name
  await log.onDlChanged({ id: 21, filename: { current: "C:\\Users\\me\\Downloads\\setup.exe" } });
  await tick2();
  assert.equal(log.dl.length, 0); assert.equal(log.native.filter((m) => m.url).length, 0);   // a program: stays in the browser
  // the same shape with an ordinary file: taken once the name arrives
  const zipItem = { ...chromeItem, filename: "", id: 22, url: "https://files.example/get?id=2", finalUrl: "https://files.example/get?id=2", mime: "application/zip" };
  await log.onDownload(zipItem);
  await tick2();
  assert.equal(log.native.filter((m) => m.url).length, 0);
  await log.onDlChanged({ id: 22, filename: { current: "C:\\Users\\me\\Downloads\\photos.zip" } });
  await tick2();
  const sent = log.native.filter((m) => m.url);
  assert.equal(sent.length, 1); assert.equal(sent[0].name, "photos.zip"); assert.deepEqual(log.dl[0], ["pause", 22]);
});

test("H-A: the program type alone keeps a download in the browser, and disk images, macro documents and OneNote files stay too", async () => {
  const { log } = load({ downloads: true });
  const base = { url: "https://files.example/get", finalUrl: "https://files.example/get", referrer: "https://files.example/", totalBytes: 50 * 1024 * 1024,
                 state: "in_progress", incognito: false, danger: "safe", mime: "application/octet-stream" };
  let id = 30;
  for (const it of [{ filename: "C:\\d\\tool.bin", mime: "application/x-msdownload" }, { filename: "C:\\d\\x.iso" }, { filename: "C:\\d\\a.vhd" },
                    { filename: "C:\\d\\b.vhdx" }, { filename: "C:\\d\\invoice.docm" }, { filename: "C:\\d\\book.xlsm" }, { filename: "C:\\d\\a.one" },
                    { filename: "C:\\d\\help.chm" }, { filename: "C:\\d\\x.appinstaller" }, { filename: "C:\\d\\x.img" }, { filename: "C:\\d\\x.msix" }])
    await log.onDownload({ ...base, id: id++, ...it });
  await tick2();
  assert.equal(log.dl.length, 0); assert.equal(log.native.filter((m) => m.url).length, 0);
});

test("L-5: size unknown: the browser's copy goes only when the app saved a file of the same kind (an error page or another type keeps it)", async () => {
  const unk = { ...big, totalBytes: -1, fileSize: -1 };
  for (const [end, gone] of [[{ state: "done", bytes: 2048, file: "C:\\d\\photos.zip" }, true],
                             [{ state: "done", bytes: 2048, file: "C:\\d\\error.json" }, false],
                             [{ state: "done", bytes: 0, file: "C:\\d\\photos.zip" }, false],
                             [{ state: "done", bytes: 2048 }, false]]) {
    const { log } = await created({}, unk);
    log.ports[0].onMsg(end); await settle();
    if (gone) assert.deepEqual(plain(log.dl), [["pause", 5], ["cancel", 5], ["erase", 5]], JSON.stringify(end));
    else assert.deepEqual(plain(log.dl), [["pause", 5], ["resume", 5]], JSON.stringify(end));
  }
});

test("hand-off: the browser's own User-Agent goes with the file (the server was answering this browser), and only with a hand-off", async () => {
  const { log } = await created({}, big);
  assert.equal(plain(log.native[0]).ua, UA);
  const r = load();
  r.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  assert.equal(plain(r.log.native.find((x) => x.url)).ua, undefined);
});

// ---- Firefox (the same background.js, packaged by scripts/pack-extension.mjs as an event page)
test("Firefox: the signed add-on never reloads itself for a newer app (Firefox updates it from updates.json; reloading changes nothing)", async () => {
  const { log } = load({ moz: true, loaded: "", appVersion: "1.1.0" });
  log.installed[0]({ reason: "install" });
  await tick();
  assert.equal(log.reloads, 0);
  const chromium = load({ loaded: "", appVersion: "1.1.0" });   // HookNexa's unpacked copy: the files on disk are new, so it reloads
  chromium.log.installed[0]({ reason: "install" });
  await tick();
  assert.equal(chromium.log.reloads, 1);
});

test("Firefox: cookies come from the tab's container (cookieStoreId), still for the link's site only", async () => {
  const t = load({ tabStore: "firefox-container-2" });   // an ordinary link: asked for later, on the card's port
  t.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  t.log.ports[0].onMsg({ state: "needcookies", job: 1, url: "https://www.example.com/v.mp4" }); await settle0();
  assert.deepEqual(plain(t.log.cookieQ), [{ url: "https://www.example.com/v.mp4", storeId: "firefox-container-2" }]);
  const hand = await created({ downloads: true }, { ...big, cookieStoreId: "firefox-container-2" });   // a hand-off: the download's container
  hand.log.ports[0].onMsg({ state: "needcookies", url: big.finalUrl }); await settle0();
  assert.deepEqual(plain(hand.log.cookieQ), [{ url: big.finalUrl, storeId: "firefox-container-2" }]);
  const chrome = load();   // Chrome: no store asked for (its tabs have none)
  chrome.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  chrome.log.ports[0].onMsg({ state: "needcookies", job: 1, url: "https://www.example.com/v.mp4" }); await settle0();
  assert.deepEqual(plain(chrome.log.cookieQ), [{ url: "https://www.example.com/v.mp4" }]);
});

test("Firefox with first-party isolation: only the jar of the page's own site (its firstPartyDomain) is read, never the site's cookies from other sites' jars; Chrome never gets that property", async () => {
  const mine = { domain: "cdn.example.com", name: "sid", value: "mine", path: "/", secure: true, hostOnly: true, firstPartyDomain: "example.com" };
  const other = { domain: "cdn.example.com", name: "sid", value: "embedded-elsewhere", path: "/", secure: true, hostOnly: true, firstPartyDomain: "tracker.net" };
  const ck = [other, mine];
  const ff = await created({ fpi: true, cookies: ck }, big);   // the download came from files.example.com (its referrer)
  ff.log.ports[0].onMsg({ state: "needcookies", url: big.finalUrl }); await settle0();
  assert.deepEqual(plain(ff.log.ports[0].msgs).find((m) => m.cookies).cookies.map((c) => c.value), ["mine"]);
  assert.deepEqual(plain(ff.log.cookieQ).pop(), { url: big.finalUrl, firstPartyDomain: "example.com" });
  const lone = await created({ fpi: true, cookies: [other] }, big);   // only another site's jar holds them: nothing is sent
  lone.log.ports[0].onMsg({ state: "needcookies", url: big.finalUrl }); await settle0();
  assert.deepEqual(plain(lone.log.ports[0].msgs).find((m) => m.cookies).cookies, []);
  // a right-click: the cookies asked for on the card's port come from the jar of the link's own site
  const tabbed = load({ fpi: true, cookies: [{ ...mine, domain: ".example.com" }, { ...other, domain: ".example.com" }] });
  tabbed.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: "https://www.example.com/v.mp4", pageUrl: "https://www.example.com/" }, { id: 3, url: "https://www.example.com/" });
  await settle0();
  tabbed.log.ports[0].onMsg({ state: "needcookies", job: 5, url: "https://www.example.com/v.mp4" }); await settle0();
  assert.deepEqual(plain(tabbed.log.ports[0].msgs).find((m) => m.cookies).cookies.map((c) => c.value), ["mine"]);
  const ch = await created({ cookies: ck }, big);
  ch.log.ports[0].onMsg({ state: "needcookies", url: big.finalUrl }); await settle0();
  assert.ok(ch.log.cookieQ.length === 1 && plain(ch.log.cookieQ).every((q) => !("firstPartyDomain" in q)));
});

test("Firefox's DownloadItem (no finalUrl, a cookieStoreId, Firefox's own fields) is handed over the same way", async () => {
  const fxItem = { id: 7, url: "https://files.example.com/a.zip", filename: "C:\\Users\\me\\Downloads\\a.zip", referrer: "https://files.example.com/page",
                   totalBytes: 50 * 1024 * 1024, fileSize: 0, state: "in_progress", incognito: false, mime: "application/zip", danger: "safe",
                   cookieStoreId: "firefox-default", canResume: true, paused: false, exists: false };
  const { log } = await created({}, fxItem);
  const m = plain(log.native[0]);
  assert.equal(m.mode, "file"); assert.equal(m.url, fxItem.url); assert.equal(m.name, "a.zip"); assert.deepEqual(m.cookies, []);
  assert.deepEqual(plain(log.dl), [["pause", 7]]);
});

test("Firefox first-party isolation with use_site (firstPartyDomain as (scheme,host[,port])) and IP hosts: still the page's own jar", async () => {
  const at = (fpd, value, domain) => ({ domain, name: "sid", value, path: "/", secure: false, hostOnly: true, firstPartyDomain: fpd });
  const cases = [
    ["https://www.example.com/v.mp4", [at("(https,tracker.net)", "other", ".example.com"), at("(https,example.com)", "mine", ".example.com")], "(https,example.com)"],
    ["http://localhost:8080/v.mp4", [at("(http,localhost,9090)", "other-port", "localhost"), at("(http,localhost,8080)", "mine", "localhost")], "(http,localhost,8080)"],
    ["http://[::1]:8080/v.mp4", [at("example.com", "other", "[::1]"), at("[::1]", "mine", "[::1]")], "[::1]"],
  ];
  for (const [url, cookies, jar] of cases) {
    const t = load({ fpi: true, cookies });
    t.log.onClicked({ menuItemId: "hooknexa-dl", linkUrl: url, pageUrl: url }, { id: 3, url });
    await settle0();
    t.log.ports[0].onMsg({ state: "needcookies", job: 9, url }); await settle0();
    assert.deepEqual(plain(t.log.ports[0].msgs).find((m) => m.cookies).cookies.map((c) => c.value), ["mine"], url);
    assert.equal(plain(t.log.cookieQ).pop().firstPartyDomain, jar, url);
  }
});
