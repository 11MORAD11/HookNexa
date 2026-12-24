// HookNexa browser extension (Manifest V3).
// One right-click item: HookNexa works out what you clicked and downloads it at the best quality.
//   - an image            -> the full-size original image
//   - a video / reel       -> the video, best quality
//   - a story              -> the story you are viewing (stories have no link to copy)
//   - a post in a feed     -> that post (all its photos/videos)
// Links go to the HookNexa app through native messaging, with the cookies your browser already has for
// that one site (so content you can see while logged in works). Nothing is sent anywhere else.
const HOST = "com.hooknexa.host";
// Right-click menu: HookNexa > Download / Audio only / Part of the video… / Animated GIF… / Pick from the page…
const MENU = {
  // Arabic items start with U+200F (RLM): in a browser with English menus the "…" then stays at the end of the Arabic words
  ar: { dl: "\u200fتنزيل", audio: "\u200fالصوت فقط", part: "\u200fجزء من الفيديو…", gif: "\u200fGIF متحرّك…", pick: "\u200fاختيار من الصفحة…" },
  en: { dl: "Download", audio: "Audio only", part: "Part of the video…", gif: "Animated GIF…", pick: "Pick from the page…" }
};

// One question to the app. The answer, or null; lastWhy says why there was none:
//   "missing"   the app is not installed (the browser finds no native host)
//   "forbidden" the installed app doesn't list this copy of the extension (an older HookNexa, or another store's build)
//   "noanswer"  the app started but crashed, closed or didn't answer within 10 s
let lastWhy = "";
const NATIVE_WAIT = 10000;
function whyOf(message) {
  const m = String(message || "");
  if (/not found|no such native application/i.test(m)) return "missing";
  if (/forbidden/i.test(m)) return "forbidden";
  return "noanswer";
}
function call(message) {
  return new Promise((resolve) => {
    let done = false;
    const end = (res, why) => { if (done) return; done = true; clearTimeout(timer); lastWhy = res ? "" : why; resolve(res || null); };
    const timer = setTimeout(() => end(null, "noanswer"), NATIVE_WAIT);
    try {
      chrome.runtime.sendNativeMessage(HOST, message, (res) => {
        const err = chrome.runtime.lastError;
        if (err) end(null, whyOf(err.message));
        else end(res, res ? "" : "noanswer");
      });
    } catch (e) { end(null, whyOf(e && e.message)); }
  });
}

// What the toolbar tooltip says after a download was asked for (in the menu's language).
const WHY = {
  ar: { missing: "تطبيق HookNexa غير مثبّت على هذا الجهاز. ثبّته من صفحة التنزيل.", forbidden: "نسخة HookNexa المثبّتة لا تعرف هذه الإضافة بعد. حدّث HookNexa إلى أحدث إصدار.",
        noanswer: "لم يستجب HookNexa. حاول مرة أخرى.", refused: "تعذّر على HookNexa تنفيذ هذا الطلب." },
  en: { missing: "The HookNexa app is not installed on this PC. Get it from the download page.", forbidden: "The installed HookNexa doesn't know this extension yet. Update HookNexa to the latest version.",
        noanswer: "HookNexa didn't answer. Try again.", refused: "HookNexa couldn't do that." }
};
async function tellWhy(why) {
  const { lang } = await chrome.storage.local.get("lang");
  const T = WHY[lang === "en" ? "en" : "ar"];
  chrome.action.setTitle({ title: why ? "HookNexa: " + T[why] : "HookNexa" });   // shown on hover; plain "HookNexa" again after a success
}

// After HookNexa updates the extension's files, the browser keeps running the old copy until it is reloaded.
// HookNexa stamps every build into manifest.json ("version_name": "1.0.0+<build>"); when the app's build differs from the
// one loaded here, reload - but not while a progress card is following a download.
let reloadWanted = false;
const loadedBuild = () => String(chrome.runtime.getManifest().version_name || "").split("+")[1] || "";

function checkBuild(pong) {
  if (!pong || !pong.build || !loadedBuild() || pong.build === loadedBuild()) return;   // no stamp: a developer's copy
  reloadWanted = true;
  maybeReload();
}

async function maybeReload() {
  if (!reloadWanted || making || Object.keys(watchers).length) return;   // making: a hand-off is paused, its watch not there yet
  const { reloadedAt = 0 } = await chrome.storage.local.get("reloadedAt");
  if (Date.now() - reloadedAt < 60 * 1000) return;   // never loop
  await chrome.storage.local.set({ reloadedAt: Date.now() });
  if (making || Object.keys(watchers).length) return;   // one began while the time was read
  chrome.runtime.reload();
}

// Tabs that were open before the extension was added or updated get the page script now (no F5 needed).
async function injectOpenTabs() {
  let tabs = [];
  try { tabs = await chrome.tabs.query({ url: ["http://*/*", "https://*/*"] }); } catch (e) { return; }
  for (const t of tabs.filter((t) => !t.discarded))   // a discarded tab gets it when it is opened again
    chrome.scripting.executeScript({ target: { tabId: t.id, allFrames: true }, files: ["stub.js"] }).catch(() => {});
}

// The language: the app's; when the app doesn't answer, the browser's own.
function browserLang() {
  try { return /^ar\b/i.test(chrome.i18n.getUILanguage()) ? "ar" : "en"; } catch (e) { return "ar"; }
}

// Firefox runs the Mozilla-signed package, which Firefox itself updates (updates.json); HookNexa never writes its files,
// so reloading it for a newer app would change nothing.
const signedPackage = () => /^moz-extension:/.test(chrome.runtime.getURL(""));

async function setupMenu() {
  const pong = await call({ ping: true });
  const lang = pong && (pong.lang === "en" || pong.lang === "ar") ? pong.lang : browserLang();
  await buildMenu(lang);
  // HookNexa updated the extension files on disk? reload so the new version runs right away.
  if (pong && pong.version && !signedPackage() && newer(pong.version, chrome.runtime.getManifest().version)) { reloadWanted = true; maybeReload(); }
  else checkBuild(pong);
}

// The app answered in another language than the menu's (switched in its Settings): the menu follows now.
async function followLang(pong) {
  if (!pong || (pong.lang !== "en" && pong.lang !== "ar")) return;
  const { lang } = await chrome.storage.local.get("lang");
  if (lang !== pong.lang) await buildMenu(pong.lang);
}

// Sites whose pages are videos (Part / GIF are offered on the page itself there).
const VIDEO_PAGES = ["youtube.com", "youtube-nocookie.com", "vimeo.com", "dailymotion.com", "twitch.tv", "tiktok.com", "x.com", "twitter.com",
  "instagram.com", "facebook.com", "reddit.com", "rumble.com", "odysee.com", "bilibili.com", "kick.com"].map((h) => "*://*." + h + "/*").concat(["*://youtu.be/*"]);

async function buildMenu(lang) {
  await chrome.storage.local.set({ lang });
  const T = MENU[lang], all = ["page", "link", "image", "video", "audio", "frame", "selection"];
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: "hooknexa", title: "HookNexa", contexts: all });
    chrome.contextMenus.create({ id: "hooknexa-dl", parentId: "hooknexa", title: T.dl, contexts: all });
    chrome.contextMenus.create({ id: "hooknexa-audio", parentId: "hooknexa", title: T.audio, contexts: ["page", "link", "video", "audio", "frame", "selection"] });
    // Part / GIF only where they can work: on a video (or audio) element anywhere, and on a whole page only on sites whose
    // pages are videos (an article page has nothing to cut)
    chrome.contextMenus.create({ id: "hooknexa-part", parentId: "hooknexa", title: T.part, contexts: ["video", "audio"] });
    chrome.contextMenus.create({ id: "hooknexa-part-page", parentId: "hooknexa", title: T.part, contexts: ["page", "frame"], documentUrlPatterns: VIDEO_PAGES });
    chrome.contextMenus.create({ id: "hooknexa-gif", parentId: "hooknexa", title: T.gif, contexts: ["video"] });
    chrome.contextMenus.create({ id: "hooknexa-gif-page", parentId: "hooknexa", title: T.gif, contexts: ["page", "frame"], documentUrlPatterns: VIDEO_PAGES });
    chrome.contextMenus.create({ id: "hooknexa-sep", parentId: "hooknexa", type: "separator", contexts: all });
    chrome.contextMenus.create({ id: "hooknexa-pick", parentId: "hooknexa", title: T.pick, contexts: all });
  });
}

function newer(a, b) {
  const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number);
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return false;
}

chrome.runtime.onInstalled.addListener((d) => {
  setupMenu();
  if (d && (d.reason === "install" || d.reason === "update")) injectOpenTabs();
});
chrome.runtime.onStartup.addListener(setupMenu);

const isHttp = (u) => /^https?:\/\//i.test(u || "");

// A message to the page script. Pages carry only the small stub.js (feed sites the full content.js): when nothing
// answers, the full script is put into that frame (or the whole tab) and the message is sent again.
async function toPage(tabId, msg, opts) {
  try { return await chrome.tabs.sendMessage(tabId, msg, opts); }
  catch (e) {
    if (!/receiving end|establish connection/i.test(String((e && e.message) || e))) throw e;
    const target = opts && opts.frameId >= 0 ? { tabId, frameIds: [opts.frameId] } : { tabId };
    await chrome.scripting.executeScript({ target, files: ["content.js"] });
    return await chrome.tabs.sendMessage(tabId, msg, opts);
  }
}

// Ask the page for the real post behind what was right-clicked (see content.js).
async function pageTarget(tabId, frameId, from) {
  try {
    const res = await toPage(tabId, { q: "hooknexa-target", from: from || "menu" }, { frameId: frameId || 0 });
    return { url: res && isHttp(res.url) ? res.url : null, media: (res && res.media) || null };
  } catch (e) { return { url: null, media: null }; }
}

// Thumbnails are usually scaled down; ask the CDN for the original.
function originalImage(src) {
  try {
    const u = new URL(src);
    if (u.hostname === "pbs.twimg.com" && u.pathname.startsWith("/media/")) { u.searchParams.set("name", "orig"); return u.href; }
    if (u.hostname === "i.pinimg.com") return u.href.replace(/\/(\d+x\d*|\d+x)\//, "/originals/");
    if (u.hostname === "preview.redd.it") return "https://i.redd.it" + u.pathname;
    if (/(^|\.)googleusercontent\.com$/.test(u.hostname)) return u.href.replace(/=[swh]\d+[^/]*$/, "=s0");
    if (/(^|\.)giphy\.com$/.test(u.hostname)) {   // any GIPHY copy (still, small, WebP, MP4) -> the original animated GIF
      const m = u.pathname.match(/^(\/media\/(?:v1\.[^/]+\/)?[^/]+)\/[^/]+\.(gif|webp|mp4)$/);
      if (m) return "https://" + u.hostname + m[1] + "/giphy.gif";
      const i = u.pathname.match(/^\/([A-Za-z0-9]+)\.(gif|webp|mp4)$/);
      if (u.hostname === "i.giphy.com" && i) return "https://i.giphy.com/" + i[1] + ".gif";
    }
  } catch (e) {}
  return src;
}

// ---- Media the page plays. Many sites play a plain file or stream (mp4, m3u8, mp3, …) with no link
// you can copy; we note what each tab loads so "Download with HookNexa" can grab it.
// (Encrypted streams are skipped by the engine.) Chrome stops an idle background after ~30 s and its memory goes with
// it, so each tab's list is also kept in session storage (until the browser closes) and read back before a decision.
const media = {};   // tabId -> [{ url, kind, size, at }]
const mediaKey = (tabId) => "media:" + tabId;
function keepMedia(tabId) {
  try { chrome.storage.session.set({ [mediaKey(tabId)]: media[tabId] || [] }).catch(() => {}); } catch (e) { /* older browser: memory only */ }
}
async function loadMedia(tabId) {
  if (!(tabId >= 0) || media[tabId]) return;
  try { const v = (await chrome.storage.session.get(mediaKey(tabId)))[mediaKey(tabId)]; if (Array.isArray(v) && v.length) media[tabId] = v; } catch (e) { /* memory only */ }
}
function forgetMedia(tabId) {
  delete media[tabId];
  try { chrome.storage.session.remove(mediaKey(tabId)).catch(() => {}); } catch (e) { /* memory only */ }
}
const MEDIA_CT = /^(video|audio)\/|mpegurl|dash\+xml/i;
const MEDIA_EXT = /\.(m3u8|mpd|mp4|m4v|webm|mov|mkv|mp3|m4a|aac|ogg|opus|flac|wav)(\?|$)/i;
const PIECE = /\.(ts|m4s|aac\?.*seg|cmfv|cmfa)(\?|$)|[?&](range|bytestart)=|\/seg-?\d|\/chunk-?\d|\/frag/i;

chrome.webRequest.onResponseStarted.addListener((d) => {
  if (d.tabId < 0 || !isHttp(d.url)) return;
  const ct = ((d.responseHeaders || []).find((h) => h.name.toLowerCase() === "content-type") || {}).value || "";
  const len = +(((d.responseHeaders || []).find((h) => h.name.toLowerCase() === "content-length") || {}).value || 0);
  if (!(MEDIA_CT.test(ct) || MEDIA_EXT.test(d.url)) || PIECE.test(d.url)) return;
  if (/^image\//i.test(ct)) return;
  const stream = /mpegurl|dash/i.test(ct) || /\.(m3u8|mpd)(\?|$)/i.test(d.url);
  const audio = /^audio\//i.test(ct) || /\.(mp3|m4a|aac|ogg|opus|flac|wav)(\?|$)/i.test(d.url);
  const key = d.url.split("#")[0];
  const list = (media[d.tabId] = media[d.tabId] || []);
  const old = list.find((m) => m.url === key);
  if (old) { old.size = Math.max(old.size, len); old.at = Date.now(); keepMedia(d.tabId); return; }
  list.push({ url: key, stream, audio, size: len, at: Date.now() });
  if (list.length > 30) list.shift();
  keepMedia(d.tabId);
}, { urls: ["<all_urls>"], types: ["media", "xmlhttprequest", "other"] }, ["responseHeaders"]);

chrome.tabs.onUpdated.addListener((tabId, ch) => { if (ch.url) forgetMedia(tabId); });
chrome.tabs.onRemoved.addListener((tabId) => { forgetMedia(tabId); });

// The best thing this tab played: a stream playlist (all qualities) beats a single file; then the biggest file.
function playedMedia(tabId) {
  const list = (media[tabId] || []).filter((m) => Date.now() - m.at < 30 * 60 * 1000);
  if (!list.length) return null;
  // The video you played most recently is the one you mean (pages with several players).
  const last = list.filter((m) => !m.audio).sort((a, b) => b.at - a.at)[0] || list.slice().sort((a, b) => b.at - a.at)[0];
  if (last.stream) {
    // prefer that player's master playlist (all qualities) if it was loaded just before
    const master = list.filter((m) => m.stream && m.at <= last.at && last.at - m.at < 15000 && /master|index|playlist/i.test(m.url))
                       .sort((a, b) => b.at - a.at)[0];
    return (master || last).url;
  }
  return last.url;
}

// Big platforms where the page link gives the best result (yt-dlp knows them).
const PLATFORM = /(^|\.)(youtube\.com|youtu\.be|instagram\.com|tiktok\.com|x\.com|twitter\.com|reddit\.com|facebook\.com|fb\.watch|pinterest\.[a-z.]+|vimeo\.com|twitch\.tv|dailymotion\.com|threads\.net|threads\.com|snapchat\.com|linkedin\.com|bilibili\.com|kick\.com)$/;

function hostOf(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return ""; } }

// Decide what to download and how.
function decide(info, tab, found) {
  const target = found && found.url, under = found && found.media;
  const page = info.frameUrl || info.pageUrl || (tab && tab.url) || "";
  const site = hostOf(page);
  const played = !PLATFORM.test(hostOf((tab && tab.url) || page)) && tab ? playedMedia(tab.id) : null;
  const instagram = /(^|\.)instagram\.com$/.test(site);

  // Selected text that is a link
  if (info.selectionText) {
    const t = info.selectionText.trim().split(/\s+/)[0];
    if (/^(https?:\/\/|www\.)/i.test(t)) return { url: /^www\./i.test(t) ? "https://" + t : t, kind: "video" };
    // plain words, not on a link or a picture: say so (downloading the whole page instead would surprise)
    if (!info.linkUrl && !info.srcUrl && !info.mediaType) return { url: null, kind: "hint", why: "selection" };
  }
  // Instagram: images are protected and scaled, so always go through the post / story itself
  if (instagram) {
    if (target && /^https:\/\/[^/]*(cdninstagram\.com|fbcdn\.net)\//.test(target)) return { url: target, kind: "image" };
    // the home feed, a profile grid, search...: nothing the engines can download - say so instead of failing
    let pth = "";
    try { pth = new URL(page).pathname; } catch (e) { /* no page address */ }
    if (!target && !/^\/([^/]+\/)?(p|reel|reels|tv|stories)\//.test(pth)) return { url: null, kind: "hint" };
    return { url: target || page, kind: "video" };
  }

  // Exactly what is under the cursor (looked up through any transparent layer the site puts on top):
  // a photo -> that photo at its largest size; a video that is a real file -> that file.
  if (under && under.kind === "image" && isHttp(under.url)) return { url: originalImage(under.url), kind: "image", referer: page };
  if (under && under.kind === "image" && /^(blob|data):/.test(under.url || "")) return { blob: under.url, kind: "image", referer: page };
  if (under && under.kind === "video" && isHttp(under.url)) return { url: under.url, kind: "video", referer: page };
  const streamed = under && under.kind === "video";   // a streamed video (blob:) - go through its post below

  // A thumbnail that links to another page (a video page, a post) -> what it links to, not the thumbnail
  const link = isHttp(info.linkUrl) ? info.linkUrl : null;
  if (info.mediaType === "image" && link && link.split("#")[0] !== page.split("#")[0] &&
      !/\.(jpe?g|png|gif|webp|avif|bmp)(\?|$)/i.test(link) && !/\/photo\/\d+/.test(link))
    return { url: target || link, kind: "video" };

  // An image under the cursor -> the original image file
  if (info.mediaType === "image" && isHttp(info.srcUrl)) return { url: originalImage(info.srcUrl), kind: "image" };
  if (info.mediaType === "image" && /^(blob|data):/.test(info.srcUrl || "")) return { blob: info.srcUrl, kind: "image", referer: page };

  // A video: real files download directly; streamed ones (blob:) go through the post / page
  if (info.mediaType === "video" || info.mediaType === "audio" || streamed) {
    if (isHttp(info.srcUrl) && /\.(mp4|webm|mov|m4a|mp3)(\?|$)/i.test(info.srcUrl)) return { url: info.srcUrl, kind: "video", referer: page };
    if (target) return { url: target, kind: "video" };
    if (played) return { url: played, kind: "video", referer: page };   // a streamed player on any other site
    return { url: isHttp(info.linkUrl) ? info.linkUrl : page, kind: "video" };
  }
  // The post the content script found, a link, or the page
  if (target) return { url: target, kind: "video" };
  if (isHttp(info.linkUrl)) return { url: info.linkUrl, kind: "video" };
  if (played) return { url: played, kind: "video", referer: page };   // right-click on a custom player
  return { url: page, kind: "video" };
}

function flash(text, color) {
  chrome.action.setBadgeBackgroundColor({ color });
  chrome.action.setBadgeText({ text });
  setTimeout(() => chrome.action.setBadgeText({ text: "" }), 2500);
}

// Buttons on the page popup: pause, cancel, undo a cancel, resume, open the file, show it in its folder, open HookNexa
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!sender || sender.id !== chrome.runtime.id) return;   // only our own content script
  if (msg && msg.q === "hooknexa-dismiss" && sender.tab) {
    const port = watchers[sender.tab.id + ":" + msg.id];
    // a hand-off (R7-1): only its card closes. The browser's paused copy waits for this watch: without it nobody would
    // remove that copy when HookNexa is done, continue it when HookNexa fails, or stop it on Cancel
    if (port && port.handoff) { port.hidden = true; return; }
    unwatch(sender.tab.id, msg.id); maybeReload(); return;
  }
  if (msg && msg.q === "hooknexa-pick-end" && sender.tab) { chrome.tabs.sendMessage(sender.tab.id, { q: "hooknexa-pick-stop" }).catch(() => {}); return; }
  if (msg && msg.q === "hooknexa-picked" && sender.tab) { picked(msg, sender); return; }
  if (msg && msg.q === "hooknexa-go" && sender.tab) { chosen(msg, sender); return; }
  if (msg && msg.q === "hooknexa-cmd" && ["pause", "cancel", "undo", "resume", "play", "folder", "open"].includes(msg.cmd)) {
    // the app's id of the download this card shows: Open / Show in folder / Cancel / Undo act on it, never on "the last one"
    const job = Number.isSafeInteger(msg.job) && msg.job > 0 ? msg.job : 0;
    call(job ? { cmd: msg.cmd, job } : { cmd: msg.cmd }).then((res) => {
      const ok = !!(res && res.ok);
      // the same card follows the download again (HookNexa keeps the job's id on Undo/Resume)
      const since = Number(String(msg.id || "").replace(/^hooknexa/, ""));
      if (ok && (msg.cmd === "undo" || msg.cmd === "resume") && sender.tab && since > 0 && !followed.has(since)) watch(sender.tab.id, since, true);
      reply(ok ? { ok } : { ok, why: res ? "refused" : lastWhy || "noanswer" });
    });
    return true;
  }
});

// Live progress popup (beta): HookNexa's native host streams the download's state; the page shows it.
const watchers = {};   // "tabId:cardId" -> the native port streaming that download's progress

function unwatch(tabId, id) {
  const key = tabId + ":" + id, port = watchers[key];
  delete watchers[key];
  if (port) try { port.disconnect(); } catch (e) {}
}

// A browser hand-off's own stamp (M-1): never the same twice in this browser (and a random part against another browser
// in the same millisecond). The app writes that hand-off's progress with it as "job", and its watch follows only that.
let lastStamp = 0;
function newStamp() {
  const s = Math.max(Date.now() * 1000 + Math.floor(Math.random() * 1000), lastStamp + 1);
  lastStamp = s;
  return s;
}

// tabId -1: no card (a hand-off with no web page in front); hooks: { progress(p), gone() } for the browser hand-off.
// A hand-off's watch follows only its own job (M-1): a message for any other job is dropped before anything sees it - the
// card, a cookie request, the decision to erase or resume the browser's copy. The host's own "lost" carries no job.
function watch(tabId, since, again, hooks, url) {
  if (!(tabId >= 0) && !hooks) return;
  const id = "hooknexa" + since;
  const card = tabId >= 0;
  let port;
  const show = (p) => { if (card && !p.quiet && !(port && port.hidden)) toPage(tabId, { q: "hooknexa-progress", id, p }, { frameId: 0 }).catch(() => {}); };
  show({ state: "sent", pct: 0 });
  unwatch(tabId, id);
  try { port = chrome.runtime.connectNative(HOST); } catch (e) { if (hooks) hooks.gone(); return; }
  if (hooks) port.handoff = true;
  watchers[tabId + ":" + id] = port;
  port.onMessage.addListener((p) => {
    if (hooks && !(p && (p.job === since || (p.job === undefined && p.state === "lost")))) return;
    if (p && p.state === "needcookies") { answerCookies(port, p, url, tabId, hooks && hooks.jar); return; }   // not for the card
    show(p);
    if (hooks) hooks.progress(p, show);
    if (["done", "error", "cancelled", "paused", "off", "lost"].includes(p.state)) { unwatch(tabId, id); maybeReload(); }
  });
  port.onDisconnect.addListener(() => {
    void chrome.runtime.lastError;
    if (watchers[tabId + ":" + id] === port) delete watchers[tabId + ":" + id];
    if (hooks) hooks.gone();
  });
  const m = again ? { watch: true, since, again: true } : { watch: true, since };
  if (hooks) { m.handoff = true; m.own = true; }   // the app streams it even with the page card off ("quiet"); own: only this job
  port.postMessage(m);
}

async function hint(tabId, why) {
  const { lang = "ar" } = await chrome.storage.local.get("lang");
  const p = why ? { state: "hint", lang, why } : { state: "hint", lang };
  toPage(tabId, { q: "hooknexa-progress", id: "hooknexa-hint" + Date.now(), p }, { frameId: 0 }).catch(() => {});
}

// ---- Pick from the page: toolbar button / Alt+Shift+S -> the pointer becomes a picker in every frame of the tab.
// The answer to a chooser card can come minutes later, and Chrome stops an idle background after ~30 s (its memory is
// gone): pending questions live in session storage (kept until the browser closes), memory only as a fallback.
const choiceMem = {};
const pending = {
  async put(id, v) { choiceMem[id] = v; try { await chrome.storage.session.set({ [id]: v }); } catch (e) { /* older browser: memory only */ } },
  async take(id) {
    let v = choiceMem[id];
    delete choiceMem[id];
    try { if (!v) v = (await chrome.storage.session.get(id))[id]; await chrome.storage.session.remove(id); } catch (e) { /* memory only */ }
    return v || null;
  }
};
// The popup asks this; an older background (still running after HookNexa was updated) doesn't know it -> the popup reloads us.
const PROTO = 5;
// "(12) Title - YouTube" -> "Title": no notification counts or site names in the card
const cleanTitle = (t) => String(t || "").replace(/^\(\d+\)\s*/, "").replace(/\s+[-–|•·]\s+(YouTube|Instagram|TikTok|Facebook|X|Twitter|Vimeo)\s*$/i, "").trim().slice(0, 200);

// Pick mode on this tab. { ok: true }, or why not: "locked" (browser pages, the extension stores), "access" (the user
// limited the extension's site access), "error" (anything else - the popup asks to reload the page).
const STORES = /^https:\/\/(chromewebstore\.google\.com|chrome\.google\.com\/webstore|microsoftedge\.microsoft\.com\/addons|addons\.mozilla\.org)/i;
async function startPick(tab) {
  if (!tab || !(tab.id >= 0)) return { ok: false, why: "locked" };
  const url = tab.url || tab.pendingUrl || "";
  if (url && (!isHttp(url) || STORES.test(url))) return { ok: false, why: "locked" };   // no page script can run there
  if (tab.incognito) return { ok: false, why: "locked" };
  const { lang = "ar" } = await chrome.storage.local.get("lang");
  await pending.put(PICK + tab.id, { at: Date.now() });   // the one pick this tab may answer (see picked)
  try { await chrome.tabs.sendMessage(tab.id, { q: "hooknexa-pick", lang }); return { ok: true }; }
  catch (e) {   // a tab opened before HookNexa was added (or before it was updated): put the page script in, then try again
    try {
      await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, files: ["content.js"] });
      await chrome.tabs.sendMessage(tab.id, { q: "hooknexa-pick", lang });
      return { ok: true };
    } catch (e2) {
      await pending.take(PICK + tab.id);
      const m = String((e2 && e2.message) || e2);
      return { ok: false, why: !url || /cannot access|permission|host/i.test(m) ? "access" : /gallery|cannot be scripted/i.test(m) ? "locked" : "error" };
    }
  }
}

chrome.commands && chrome.commands.onCommand.addListener(async (command, tab) => {
  if (command !== "pick") return;
  if (!tab) [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  startPick(tab);
});

// A pick counts only when the user started pick mode on that tab (toolbar, shortcut or menu), and only once: a page
// (or a compromised page process) can't start downloads by sending "picked" on its own.
const PICK = "hooknexa-pickon-";
async function picked(msg, sender) {
  const tab = sender.tab;
  chrome.tabs.sendMessage(tab.id, { q: "hooknexa-pick-stop" }).catch(() => {});   // every frame leaves pick mode
  if (tab.incognito || !(await pending.take(PICK + tab.id))) return;
  const info = { mediaType: ["video", "audio", "image"].includes(msg.kind) ? msg.kind : undefined, srcUrl: msg.src || undefined,
                 linkUrl: msg.link || undefined, pageUrl: tab.url, frameUrl: sender.frameId ? sender.url : undefined };
  await loadMedia(tab.id);
  const choice = decide(info, tab, { url: msg.url || null, media: msg.media || null });
  if (choice.kind === "hint") { hint(tab.id); return; }
  if (choice.blob) { sendBlob(tab, sender.frameId, choice.blob, choice.referer); return; }
  if (choice.kind === "image") { send(choice.url, "image", tab.id, choice.referer); return; }   // a picture: nothing to ask
  ask(tab, choice, { audioOnly: msg.kind === "audio", duration: +msg.duration || 0, at: +msg.at || 0, title: msg.title });
}

// The chooser card in the page (top frame): video / audio / GIF, then all of it or a part.
async function ask(tab, choice, p) {
  const id = "hooknexa-choose-" + crypto.randomUUID();   // unguessable
  await pending.put(id, { url: choice.url, referer: choice.referer, tabId: tab.id });
  const { lang = "ar" } = await chrome.storage.local.get("lang");
  toPage(tab.id, { q: "hooknexa-choose", id, p: { lang, audioOnly: !!p.audioOnly, part: !!p.part, gif: !!p.gif,
    duration: +p.duration || 0, at: +p.at || 0, title: cleanTitle(p.title || tab.title) } }, { frameId: 0 }).catch(() => {});
}

// A picture the page holds only in memory: the page script reads it, the app gets the bytes (nothing leaves the PC).
async function sendBlob(tab, frameId, url, referer) {
  let r = null;
  try { r = await toPage(tab.id, { q: "hooknexa-blob", url }, { frameId: frameId || 0 }); } catch (e) { r = null; }
  if (!r || !r.data) { flash("!", "#e5484d"); return; }
  const since = Date.now();
  const msg = { data: r.data, mode: "image" };
  if (isHttp(referer)) msg.referer = referer;
  const res = await call(msg);
  checkBuild(res);
  if (res && res.ok) { flash("✓", "#2fbf71"); watch(tab.id, since); }
  else flash("!", "#e5484d");
}

async function chosen(msg, sender) {
  const c = await pending.take(String(msg.id));
  if (!c) return;
  if (!sender.tab || sender.tab.id !== c.tabId) { await pending.put(String(msg.id), c); return; }   // only the tab it was asked in answers
  const s = msg.section, start = s && +s.start, end = s && +s.end;
  const section = s && isFinite(start) && isFinite(end) && start >= 0 && end > start ? { start, end } : null;
  send(c.url, msg.kind === "audio" ? "audio" : msg.kind === "gif" ? "gif" : "video", c.tabId, c.referer, section);
}

// The cookies of one link's site, as the app's cookie file wants them ([] when there are none or they can't be read).
// Firefox: from the tab's container (storeId). With first-party isolation on, Firefox keeps one cookie jar per top-level
// site and refuses a query without firstPartyDomain: only the jar of the page the user is on (top: the tab's address,
// or the download's page) is read - the jar whose firstPartyDomain is that page's own site (a domain its host ends
// with). The site's cookies from other sites' jars (set while it was embedded there) are never sent. Chrome has neither
// and would refuse the unknown properties, so both are only added where Firefox needs them.
const hostName = (u) => { try { return new URL(u).hostname.toLowerCase(); } catch (e) { return ""; } };
// Is firstPartyDomain d the jar of this page? A site ("example.com", an IP, "[::1]") its host is or ends with; with
// privacy.firstparty.isolate.use_site the form is "(scheme,site[,port])", and scheme and port must match too.
// Returns the matched site ("" = no match), the longest being the page's own.
function jarOf(d, page) {
  let u;
  try { u = new URL(page); } catch (e) { return ""; }
  const h = u.hostname.toLowerCase();
  let site = String(d || "").toLowerCase();
  const tuple = /^\(([a-z][a-z0-9+.-]*),([^,()]+)(?:,(\d+))?\)$/.exec(site);
  if (tuple) {
    if (tuple[1] + ":" !== u.protocol || (tuple[3] || "") !== (u.port || "")) return "";
    site = tuple[2];
  }
  return site && (h === site || h.endsWith("." + site)) ? site : "";
}
async function siteCookies(url, storeId, top) {
  const q = storeId ? { url, storeId } : { url };
  try {
    let list;
    try { list = await chrome.cookies.getAll(q); }
    catch (e) {
      if (!/firstPartyDomain/.test(String((e && e.message) || e))) throw e;
      const page = isHttp(top) ? top : url;
      const jars = (await chrome.cookies.getAll({ ...q, firstPartyDomain: null })).map((c) => c.firstPartyDomain)
        .filter((d) => jarOf(d, page)).sort((a, b) => jarOf(b, page).length - jarOf(a, page).length);
      list = jars.length ? await chrome.cookies.getAll({ ...q, firstPartyDomain: jars[0] }) : [];
    }
    return list.map((c) => ({
      domain: c.domain, name: c.name, value: c.value, path: c.path, secure: c.secure, hostOnly: c.hostOnly, expirationDate: c.expirationDate
    }));
  } catch (e) { return []; }
}
// The cookie store of a tab - Firefox's container (cookieStoreId); Chrome's tabs have none (its default store) - and the
// address of its page (the top-level site, for first-party isolation).
async function tabJar(tabId) {
  try { const t = tabId >= 0 ? await chrome.tabs.get(tabId) : null; return { storeId: t && t.cookieStoreId, top: t && t.url }; } catch (e) { return {}; }
}

// The app says the site wants the account for this download: answer on the same port with that site's cookies only.
// A request about any other site than the download's own gets an empty answer (and nothing is read).
async function answerCookies(port, p, url, tabId, jar) {
  const same = isHttp(p.url) && isHttp(url) && hostOf(p.url) === hostOf(url);   // the very same site (www. aside)
  const j = jar || await tabJar(tabId);
  const cookies = same ? await siteCookies(p.url, j.storeId, j.top) : [];
  try { port.postMessage({ cookies, job: p.job }); } catch (e) { /* the card was closed */ }
}

async function send(url, kind, tabId, referer, section) {
  if (kind === "hint") { flash("!", "#e5484d"); if (tabId >= 0) hint(tabId); return; }
  if (!isHttp(url)) { flash("!", "#e5484d"); return; }
  // Cookies only when needed, for every site: none at first; if the engine then says the site needs the account, the
  // app asks for that one site's cookies on the card's port (answerCookies).
  const cookies = [];
  const since = Date.now();
  const msg = { url, mode: kind, cookies };
  if (isHttp(referer) && referer !== url) msg.referer = referer;
  if (section) msg.section = section;   // part of a clip, in seconds
  const res = await call(msg);
  checkBuild(res);   // the app was updated? reload once this download's card is finished
  followLang(res);   // the app's language changed in its Settings: the menu follows now
  if (res && res.ok) { flash("✓", "#2fbf71"); tellWhy(""); watch(tabId, since, false, null, url); }
  else { flash("!", "#e5484d"); tellWhy(res ? "refused" : lastWhy || "noanswer"); }
}

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (tab && tab.incognito) return;   // never in private windows (the manifest keeps the extension out of them too)
  const id = String(info.menuItemId).replace(/-page$/, "");   // the page items do the same as the element ones
  if (id === "hooknexa-pick") { startPick(tab); return; }
  const found = tab && tab.id >= 0 ? await pageTarget(tab.id, info.frameId) : null;
  if (tab) await loadMedia(tab.id);
  const choice = decide(info, tab, found);
  if (choice.kind === "hint" && choice.why && tab) { flash("!", "#e5484d"); hint(tab.id, choice.why); return; }
  if (choice.blob && tab) { sendBlob(tab, info.frameId, choice.blob, choice.referer); return; }
  if (id === "hooknexa-audio" && choice.kind === "video") { send(choice.url, "audio", tab && tab.id, choice.referer); return; }
  if ((id === "hooknexa-part" || id === "hooknexa-gif") && choice.kind === "video" && tab) {   // which part (and video or audio) first
    const m = (found && found.media) || {};
    ask(tab, choice, { part: true, gif: id === "hooknexa-gif", audioOnly: info.mediaType === "audio", duration: +m.dur || 0, at: +m.cur || 0 });
    return;
  }
  send(choice.url, choice.kind, tab && tab.id, choice.referer);
});

// Toolbar menu (popup.html): "Download this page" and "Open HookNexa". Only the menu itself may ask these: a page's
// script (even a compromised one) sends from a tab and could otherwise start a download of the tab with its cookies.
const fromMenu = (sender) => !!sender && sender.id === chrome.runtime.id && !sender.tab && sender.url === chrome.runtime.getURL("popup.html");
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!fromMenu(sender)) return;
  if (msg && msg.q === "hooknexa-proto") { reply({ proto: PROTO }); return; }
  if (msg && msg.q === "hooknexa-pick") {   // toolbar menu: "Pick from the page"
    chrome.tabs.query({ active: true, currentWindow: true }).then(([tab]) => startPick(tab)).then(reply, () => reply({ ok: false, why: "error" }));
    return true;
  }
  if (msg && msg.q === "hooknexa-status") {
    call({ ping: true }).then((pong) => {
      checkBuild(pong); followLang(pong);
      const ok = !!(pong && pong.ok);
      reply({ ok, why: ok ? "" : pong ? "noanswer" : lastWhy || "noanswer", lang: pong && pong.lang, version: pong && pong.version });
    });
    return true;
  }
  if (msg && msg.q === "hooknexa-list") {   // is the active tab a playlist, or a video inside one?
    chrome.tabs.query({ active: true, currentWindow: true }).then(([tab]) => reply({ kind: listKind(tab && tab.url) })).catch(() => reply({ kind: 0 }));
    return true;
  }
  if (msg && msg.q === "hooknexa-page" && msg.kind === "list") {   // one click: the whole playlist
    chrome.tabs.query({ active: true, currentWindow: true }).then(([tab]) => { if (tab && listKind(tab.url)) send(tab.url, "list", tab.id, null); });
    return;
  }
  if (msg && msg.q === "hooknexa-page") {
    (async () => {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (!tab) return;
      const target = tab.id >= 0 ? (await pageTarget(tab.id, 0, "page")).url : null;
      await loadMedia(tab.id);
      const played = !target && !PLATFORM.test(hostOf(tab.url || "")) ? playedMedia(tab.id) : null;
      let url = target || played || (/(^|\.)instagram\.com$/.test(hostOf(tab.url || "")) ? tab.url.split("?")[0] : tab.url);
      if (msg.only && listKind(url) === 1) url = videoOnly(url);   // "This video only": without its list
      send(url, msg.kind === "audio" ? "audio" : "video", tab.id, played ? tab.url : null);
    })();
  }
});

// ---- Browser downloads open in HookNexa. On from install (the "downloads" permission is in the manifest, so the browser
// shows it when the extension is added); one switch in the toolbar menu turns it off. A file the browser starts is
// paused and sent to the app (its link, the page it came from, the browser's name; no cookies: the app asks for this
// site's sign-in only if the server refuses without it). The browser's copy stays paused until the app reports the
// whole file at the expected size, and only then is it erased; if the app fails, loses the job or never answers, the
// browser resumes its own copy, so nothing is ever lost. Programs, scripts and anything the browser flags stay there.
// Stays in the browser: files under the chosen size (1 MB by default: below that the browser is done in about a second
// and starting the app would only slow it down), web pages, files of unknown size unless their type is one of the
// big kinds, private windows, blob:/data: files made by the page, and downloads started by another extension.
const MB = 1024 * 1024;
// Never a RISKY type here (.cab is risky since S-3 and stays in the browser): tests/background.test.mjs checks both ways.
const BIG_NAME = /\.(zip|7z|rar|tar|gz|tgz|bz2|xz|zst|apk|mp4|m4v|mkv|webm|mov|avi|wmv|mp3|m4a|aac|flac|wav|ogg|opus)$/i;
const BIG_MIME = /^(video|audio)\/|^application\/(zip|x-zip-compressed|x-7z-compressed|x-rar-compressed|vnd\.rar|vnd\.android\.package-archive|gzip|x-xz|x-tar)$/i;
// Chromium names the file only after onCreated (its target is chosen later; Firefox knows it at once): an item without
// a name waits here until onChanged brings it, and only then is it judged. A name that never comes: it stays.
const unnamed = {};
if (chrome.downloads && chrome.downloads.onCreated) chrome.downloads.onCreated.addListener((item) => {   // top level: the browser may wake us for it
  if (item && !baseName(item.filename)) { unnamed[item.id] = item; return; }
  return takeDownload(item);
});
if (chrome.downloads && chrome.downloads.onChanged) chrome.downloads.onChanged.addListener((d) => {
  const item = unnamed[d.id];
  if (!item) return;
  if (d.mime && d.mime.current) item.mime = d.mime.current;
  if (d.danger && d.danger.current) item.danger = d.danger.current;
  if (d.state && d.state.current && d.state.current !== "in_progress") { delete unnamed[d.id]; return; }
  if (!(d.filename && d.filename.current)) return;
  delete unnamed[d.id];
  item.filename = d.filename.current;
  return takeDownload(item);
});

const baseName = (f) => String(f || "").split(/[\\/]/).pop();
const folderOf = (f) => { const m = /^(.+)[\\/][^\\/]*$/.exec(String(f || "")); return m ? m[1] : ""; };
const extOf = (f) => { const m = /\.([a-z0-9]{1,8})$/i.exec(baseName(f)); return m ? m[1].toLowerCase() : ""; };
const pathOf = (u) => { try { return decodeURIComponent(new URL(u).pathname); } catch (e) { return ""; } };

// Programs, scripts, installers and shortcuts stay with the browser and its own checks (Safe Browsing, the dangerous-file
// prompt, the administrator's download rules), and so does anything the browser itself flags as dangerous.
// Generated by scripts/risky-types.py from scripts/risky-types.txt (don't edit by hand): every type Chromium itself
// treats as dangerous on Windows (pinned revision), plus HookNexa's own: disk images, macro documents, OneNote,
// remote-desktop and sandbox files, update packages and cabinets, certificates, shell/AutoHotkey/AutoIt scripts.
// The app keeps the same list (RiskyFile in src/HookNexa.cs); tests/names_test.py and its --test fail when they differ.
const RISKY = new RegExp("\\.(accda|accdb|accde|accdr|accdt|ad|ade|adp|ahk|app|appinstaller|application|appref-ms|appx|appxbundle|asp|asx|" +
  "au3|bas|bash|bat|bgi|cab|cer|cfg|chi|chm|class|cmd|com|cpi|cpl|crt|crx|der|desktopthemepackfile|diagcab|" +
  "diagcfg|diagpkg|dll|dmg|docm|dotm|drv|efi|eml|exe|fon|fxp|gadget|grp|hlp|hta|htt|img|inf|ini|ins|inx|iqy|iso|" +
  "isp|isu|jar|jnlp|job|js|jse|library-ms|lnk|local|mad|maf|mag|mam|manifest|maq|mar|mas|mat|mau|mav|maw|mda|mdb|" +
  "mde|mdt|mdw|mdz|mht|mhtml|mmc|mof|msc|msg|msh|msh1|msh1xml|msh2|msh2xml|mshxml|msi|msix|msixbundle|msp|mst|" +
  "msu|ocx|one|onepkg|ops|oxt|p7b|paf|partial|pcd|pif|pl|plg|potm|ppa|ppam|ppsm|pptm|prf|prg|ps1|ps1xml|ps2|" +
  "ps2xml|psc1|psc2|psd1|psm1|pst|py|pyc|pyd|pyo|pyw|pyz|pyzw|rb|rdp|reg|rels|rgs|scf|scr|sct|search-ms|" +
  "searchconnector-ms|settingcontent-ms|sh|shb|shs|sldm|slk|spl|swf|sys|theme|themepack|u3p|url|vb|vbe|vbs|" +
  "vbscript|vdx|vhd|vhdx|vmdk|vsd|vsdm|vsdx|vsmacros|vss|vssm|vssx|vst|vstm|vsto|vstx|vsw|vsx|vtx|website|ws|wsb|" +
  "wsc|wsf|wsh|xbap|xla|xlam|xll|xlm|xlsb|xlsm|xltm|xml|xnk|xrm-ms|xsd|xsl)$", "i");
const RISKY_MIME = /^application\/(x-msdownload|x-msdos-program|x-dosexec|vnd\.microsoft\.portable-executable|x-msi|x-ms-installer|x-ms-shortcut|hta|x-iso9660-image|x-apple-diskimage|x-raw-disk-image|x-virtualbox-vhdx?|onenote|x-bat|x-sh|javascript|x-javascript|vnd\.ms-[a-z]+\.[a-z.]*macroenabled\.12|vnd\.ms-htmlhelp|x-chm|x-python-code|x-shockwave-flash|x-chrome-extension|x-ms-application)$/i;
// Downloads that came from a form (POST): HookNexa could only ask again with GET and get something else.
const posted = [];
if (chrome.webRequest && chrome.webRequest.onBeforeRequest)
  chrome.webRequest.onBeforeRequest.addListener((d) => {
    if (d.method && d.method !== "GET") { posted.push(d.url.split("#")[0]); if (posted.length > 50) posted.shift(); }
  }, { urls: ["<all_urls>"], types: ["main_frame", "sub_frame", "other"] });

// Should this browser download go to the app? (handoffMin: the size in MB, 0 = any size)
function wanted(item, handoffMin) {
  const url = item.finalUrl || item.url;
  if (!isHttp(url) || item.incognito || item.byExtensionId || (item.state && item.state !== "in_progress")) return false;
  if (item.danger && item.danger !== "safe" && item.danger !== "accepted") return false;   // the browser has a warning for it
  if (RISKY.test(baseName(item.filename)) || RISKY.test(pathOf(url)) || RISKY_MIME.test(item.mime || "")) return false;
  if (posted.includes((item.url || "").split("#")[0]) || posted.includes(url.split("#")[0])) return false;
  if (/^text\/html\b|^application\/xhtml/i.test(item.mime || "")) return false;   // a web page, often an error page
  const size = item.totalBytes > 0 ? item.totalBytes : item.fileSize > 0 ? item.fileSize : -1;   // -1: the server didn't say
  const min = +handoffMin || 0;
  if (size >= 0) return size >= min * MB;
  return min === 0 || BIG_MIME.test(item.mime || "") || BIG_NAME.test(baseName(item.filename)) || BIG_NAME.test(pathOf(url));
}

async function takeDownload(item) {
  const { handoff = true, handoffMin = 1 } = await chrome.storage.local.get(["handoff", "handoffMin"]);
  if (!handoff || !item || !folderOf(item.filename) || !wanted(item, handoffMin)) return;
  const since = newStamp();
  making++; followed.add(since);
  try {
    await remember(since, item);   // before the pause: a background stopped right after it still finds its way back
    try { await chrome.downloads.pause(item.id); } catch (e) { forget(since); return; }   // already finished, or gone
    await handOver(item, since);
  } finally { making--; }
  maybeReload();
}

// ---- What the browser's paused copy depends on (R7-1): the hand-off's watch. It belongs to the background, not to a tab or a
// card, so X, closing the tab and leaving the page change nothing. The background itself can end while HookNexa works (the
// browser stops or updates it, the popup reloads it after an update, the browser closes): every open hand-off is remembered
// in the extension's own storage - its stamp, the browser's download id and when that download started, no link - and followed
// on at the next start.
const HANDOFF = "handoff:";
const followed = new Set();   // the stamps this background follows or is about to
let making = 0;               // hand-offs between "remembered" and "watched"
const remember = (stamp, item) => chrome.storage.local.set({ [HANDOFF + stamp]: { id: item.id, start: item.startTime } });
const forget = (stamp) => { followed.delete(stamp); chrome.storage.local.remove(HANDOFF + stamp).catch(() => {}); };
async function followAgain() {
  let all = {};
  try { all = await chrome.storage.local.get(null); } catch (e) { return; }
  for (const [k, was] of Object.entries(all)) {
    if (!k.startsWith(HANDOFF)) continue;
    const stamp = Number(k.slice(HANDOFF.length));
    if (followed.has(stamp)) continue;   // made since this background started
    const at = was && typeof was.start === "string" ? Date.parse(was.start) : NaN;
    if (!Number.isSafeInteger(stamp) || stamp <= 0 || !(at > 0)) { chrome.storage.local.remove(k).catch(() => {}); continue; }
    followed.add(stamp);
    followOn(stamp, was, at);
  }
}
// The browser's download is found by the moment it started, never by its number alone: Firefox numbers downloads from 1 again
// in every session, so after a restart the number is another download's, which would be resumed, or cancelled and erased (audit
// r8 R8-2). The other browsers keep the number, so there both must fit. A search that fails or finds nothing is tried again (the browser may still be loading its list); what no search
// could answer stays remembered for the next start, and only a download the browser really no longer has is forgotten.
const LOOK_AGAIN = [2000, 8000, 15000];   // ms
async function followOn(stamp, was, at) {
  const near = { startedAfter: new Date(at - 2000).toISOString(), startedBefore: new Date(at + 2000).toISOString() };
  for (let i = 0; ; i++) {
    const found = await chrome.downloads.search(near).catch(() => null);
    const same = (found || []).filter((x) => x.startTime === was.start && (signedPackage() || x.id === was.id));
    if (same.length === 1 && same[0].state !== "complete") { follow(same[0], stamp, -1); return; }   // no card: which page showed it isn't known any more
    if (same.length) {   // saved already; or several in one millisecond (Firefox): none is cancelled on a guess, the browser goes on with them
      for (const x of same) if (x.state !== "complete") chrome.downloads.resume(x.id).catch(() => {});
      forget(stamp); return;
    }
    if (i === LOOK_AGAIN.length) { if (found) forget(stamp); else followed.delete(stamp); return; }
    await new Promise((r) => setTimeout(r, LOOK_AGAIN[i]));
  }
}
if (chrome.downloads) followAgain();

async function handOver(item, since) {
  const url = item.finalUrl || item.url;
  const giveBack = async () => { try { await chrome.downloads.resume(item.id); } catch (e) { /* nothing to resume */ } };
  // no cookies at first: if the server wants the account (401/403, a sign-in page), the app asks on the card's port
  // and gets that site's cookies only (answerCookies), as for a right-click
  const msg = { url, mode: "file", cookies: [] };
  if (item.totalBytes > 0) msg.size = item.totalBytes;   // the app checks it gets exactly this many bytes
  const name = baseName(item.filename);
  if (name) msg.name = name;
  // Where the browser puts the file, known only now, after its own dialog if it showed one (Save link as, "Ask where to save each
  // file"). No API says whether the user chose that folder, so the app compares it with the browser's own settings and takes only
  // what goes to the ordinary download folder (HandoffFolder); a file sent anywhere else stays in the browser and lands there.
  msg.folder = folderOf(item.filename);
  if (isHttp(item.referrer)) msg.referer = item.referrer;
  // the browser's own name: the server was answering this browser, so the app asks as it did (this file only)
  if (typeof navigator !== "undefined" && typeof navigator.userAgent === "string" && navigator.userAgent.startsWith("Mozilla/5.0 (")) msg.ua = navigator.userAgent;
  msg.stamp = since;   // this hand-off's own id: its progress, its card and its Cancel are this job's only (M-1)
  const res = await call(msg);
  if (!res || !res.ok) { forget(since); await giveBack(); if (!res || !res.stay) flash("!", "#e5484d"); return; }
  flash("✓", "#2fbf71");
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true }).catch(() => []);
  follow(item, since, tab && tab.id >= 0 && isHttp(tab.url) ? tab.id : -1);
}

// The watch of one hand-off, until its job ends; what the browser's copy then does is decided here.
function follow(item, since, tabId) {
  const url = item.finalUrl || item.url;
  const giveBack = async () => { try { await chrome.downloads.resume(item.id); } catch (e) { /* nothing to resume */ } };
  // waiting -> taken (the app saved the whole file, of the size the browser expected: the browser's copy goes),
  // cancelled (the user's Cancel, on the card or in the app: the browser's copy goes too, so "Cancelled" is true; L-2) or
  // returned (anything else - an error, a lost app, the port gone: the browser goes on with its own copy)
  let state = "waiting";
  const expected = item.totalBytes > 0 ? item.totalBytes : -1;
  watch(tabId, since, false, {
    jar: { storeId: item.cookieStoreId, top: isHttp(item.referrer) ? item.referrer : url },   // Firefox: the download's container and page
    progress(p, show) {
      if (state !== "waiting") return;
      if (p.state === "cancelled" && p.by === "user") {
        state = "cancelled"; forget(since);
        // the browser's copy is stopped and removed from its list; if that fails, the card says the browser may still finish it
        chrome.downloads.cancel(item.id).then(() => chrome.downloads.erase({ id: item.id }).catch(() => {}),
          () => show({ ...p, kept: true }));
        return;
      }
      // size unknown: only a non-empty file of the same kind (its ending) as the browser's - not an error page or a JSON reply
      const sameKind = () => +p.bytes > 0 && !!p.file && extOf(p.file) !== "" && extOf(p.file) === extOf(item.filename);
      if (p.state === "done" && (expected < 0 ? sameKind() : +p.bytes === expected)) {
        state = "taken"; forget(since);
        chrome.downloads.cancel(item.id).catch(() => {}).then(() => chrome.downloads.erase({ id: item.id })).catch(() => {});
      } else if (p.state === "done" || ["error", "cancelled", "lost", "off"].includes(p.state)) { state = "returned"; forget(since); giveBack(); }
    },
    gone() { if (state === "waiting") { state = "returned"; forget(since); giveBack(); } }
  }, url);
}

// A video-inside-a-list link without its list (as the app's Lists.VideoOnly).
function videoOnly(url) {
  const u = new URL(url);
  for (const k of ["list", "index", "start_radio", "playlist", "pp"]) u.searchParams.delete(k);
  return u.toString();
}

// 0 = not a list, 1 = a video inside a list, 2 = a list itself (a playlist, a channel's videos…).
// The app's own rules (Lists.Kind), line for line; tests/list_kinds.json holds the table both are tested against.
function listKind(url) {
  let u;
  try { u = new URL(url); } catch (e) { return 0; }
  if (!/^https?:$/.test(u.protocol) || /#hooknexa-item=/.test(url)) return 0;
  const h = u.hostname.toLowerCase().replace(/^(www|m|mobile)\./, ""), p = u.pathname, q = (k) => u.searchParams.get(k) || "";
  const is = (site) => h === site || h.endsWith("." + site);
  const rx = (re) => re.test(p);
  if (is("youtube.com") || h === "youtu.be" || is("youtube-nocookie.com")) {
    const video = h === "youtu.be" ? p.length > 1 : (p === "/watch" && !!q("v")) || (rx(/^\/(shorts|live|embed|v)\/[^/]+/i) && !rx(/^\/embed\/videoseries/i));
    const lid = q("list");
    const list = !!lid && !(video && /^(RD|UL|LL|WL)/i.test(lid));   // mixes, "uploads", likes and "watch later" are not lists to take whole
    if (list) return video ? 1 : 2;
    if (video) return 0;
    return rx(/^\/(@[^/]+|channel\/[^/]+|c\/[^/]+|user\/[^/]+)(\/(videos|shorts|streams|playlists|featured))?\/?$/i) ? 2 : 0;
  }
  if (is("vimeo.com"))
    return rx(/^\/(showcase|album)\/\d+\/?$/i) || rx(/^\/channels\/[^/]+\/?$/i) || rx(/^\/groups\/[^/]+(\/videos)?\/?$/i) || rx(/^\/[^/]+\/videos\/?$/i) ? 2 : 0;
  if (is("dailymotion.com")) {
    if (rx(/^\/playlist\/[^/]+/i)) return 2;
    return rx(/^\/video\/[^/]+/i) && q("playlist") ? 1 : 0;
  }
  if (is("twitch.tv")) return rx(/^\/collections\/[^/]+/i) || rx(/^\/[^/]+\/(videos|clips)\/?$/i) ? 2 : 0;
  if (is("tiktok.com")) return rx(/^\/@[^/]+\/?$/i) || rx(/^\/@[^/]+\/(playlist|collection)\//i) ? 2 : 0;
  if (is("rumble.com")) return rx(/^\/(c|user)\/[^/]+\/?$/i) ? 2 : 0;
  if (is("odysee.com")) return rx(/^\/@[^/]+\/?$/i) || rx(/^\/\$\/playlist\//i) ? 2 : 0;
  return rx(/(^|\/)playlists?\/[^/]+/i) || rx(/^\/w\/p\/[^/]+/i) ? 2 : 0;   // any other site: an address that names a playlist
}
