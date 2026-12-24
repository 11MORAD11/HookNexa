// HookNexa: remembers what you right-clicked and, when asked, finds the real post/video behind it.
// Feeds (Instagram, X, Reddit, TikTok, YouTube, Pinterest, Facebook) hide the post link away from
// the media itself, and stories have no link you can copy - this finds it for you.
(() => {
// After HookNexa updates the extension, this file is injected again into open tabs. A live copy is never doubled;
// a dead one (its extension was reloaded) is replaced, and its leftover cards are removed.
const rt = chrome.runtime;
try { if (typeof window.__hooknexaAlive === "function" && window.__hooknexaAlive()) return; } catch (e) { /* replace it */ }
window.__hooknexaAlive = () => { try { return !!rt.id; } catch (e) { return false; } };
for (const old of document.querySelectorAll("hooknexa-progress")) old.remove();

let lastTarget = null, lastPoint = null, snap = null;
// put in on demand (after the right-click): take what the small page script (stub.js) noted
try {
  const l = window.__hooknexaLast;
  if (l && l.target && Date.now() - l.at < 60000) { lastTarget = l.target; lastPoint = l.point; }
} catch (e) { /* nothing noted */ }
document.addEventListener("contextmenu", (e) => {
  if (!e.isTrusted) return;   // only the user's own right-click (a page can make up another one right after it)
  lastTarget = e.target; lastPoint = [e.clientX, e.clientY];
  // Decide right now what was clicked: a story or a carousel can move on while the menu is open.
  let url = null, media = null;
  try { url = findTarget(); } catch (err) { url = null; }
  try { media = mediaUnder(); } catch (err) { media = null; }
  snap = { url, media, at: Date.now() };
}, true);

// ---- What is really under the cursor. Sites often lay a transparent layer over photos and videos,
// so the right-clicked element is a plain <div>; we look through every layer at that point.
function under(x, y, root, depth) {
  const out = [];
  for (const e of (root || document).elementsFromPoint(x, y)) {
    out.push(e);
    if (e.shadowRoot && (depth || 0) < 3) out.push(...under(x, y, e.shadowRoot, (depth || 0) + 1));
  }
  return out;
}

// The biggest version of an image the page offers (srcset / <picture>).
function biggest(img) {
  let best = img.currentSrc || img.src, bw = 0;
  const sets = [img.srcset || ""];
  if (img.parentElement && img.parentElement.tagName === "PICTURE")
    img.parentElement.querySelectorAll("source").forEach((s) => sets.push(s.srcset || ""));
  for (const set of sets)
    for (const part of set.split(/,\s+(?=\S)/)) {
      const [u, w] = part.trim().split(/\s+/);
      const n = parseFloat(w) * (/x$/.test(w || "") ? 1000 : 1) || 0;
      if (u && n > bw) { bw = n; best = abs(u); }
    }
  return best;
}

// A link that leads to another page (a post, a video page) - then the link is what you meant, not its thumbnail.
function pageLink(el) {
  const a = el.closest && el.closest("a[href]");
  if (!a) return false;
  const href = abs(a.getAttribute("href")) || "";
  if (!/^https?:/.test(href) || href.split("#")[0] === location.href.split("#")[0]) return false;
  if (/\.(jpe?g|png|gif|webp|avif|mp4|webm)(\?|$)/i.test(href) || /\/photo\/\d+/.test(href)) return false;
  return true;
}

function mediaUnder() {
  if (!lastPoint) return null;
  let video = null, image = null;
  for (const e of under(lastPoint[0], lastPoint[1])) {
    if (!video && e.tagName === "VIDEO") video = e;
    if (!image && e.tagName === "IMG") {
      const r = e.getBoundingClientRect();
      if (r.width >= 120 && r.height >= 120) image = e;   // not avatars or icons
    }
  }
  if (video) {   // a video beats its own poster picture
    const src = video.currentSrc || video.src || ((video.querySelector("source") || {}).src) || "";
    return { kind: "video", url: /^https?:/.test(src) ? src : null, dur: isFinite(video.duration) ? video.duration : 0, cur: video.currentTime || 0 };
  }
  if (image && !pageLink(image)) return { kind: "image", url: biggest(image) };
  return null;
}

function abs(href) {
  try { return new URL(href, location.href).href; } catch (e) { return null; }
}

// Walk up from the clicked element and look for a matching link inside each ancestor.
function nearby(el, selector, levels) {
  for (let n = el, i = 0; n && n !== document.body && i < (levels || 12); n = n.parentElement, i++) {
    if (n.matches && n.matches(selector)) return n;
    const a = n.querySelector && n.querySelector(selector);
    if (a) return a;
  }
  return null;
}

// Instagram story: make sure the link names THIS story (…/stories/user/<id>/), otherwise the
// engines download every story of that account. The id is also inside the story image's
// address (ig_cache_key = base64 of the id), which we use when the page address lacks it.
function storyIdFromMedia(el) {
  const imgs = [];
  if (el && el.tagName === "IMG") imgs.push(el);
  const box = el && el.closest ? el.closest("section, div[role=dialog]") : null;
  (box || document).querySelectorAll("img[src*='ig_cache_key'], video[poster*='ig_cache_key']").forEach((i) => imgs.push(i));
  for (const i of imgs) {
    const r = i.getBoundingClientRect();
    if (r.width < 200 || r.height < 200) continue;   // skip avatars
    try {
      const key = new URL(i.src || i.poster).searchParams.get("ig_cache_key");
      const id = atob(decodeURIComponent(key).split(".")[0]);
      if (/^\d{10,}$/.test(id)) return id;
    } catch (e) { /* next */ }
  }
  return null;
}

// The thin bars across the top of the story viewer: one per story of this account. The partly filled one is the
// story on screen (if none is partly filled: the first empty one). 1-based; null if the bars can't be read.
function storyIndex(el) {
  const er = el && el.getBoundingClientRect ? el.getBoundingClientRect() : null;
  const cx = er && er.width ? er.left + er.width / 2 : innerWidth / 2;
  let best = null, bestScore = Infinity;
  for (const row of document.querySelectorAll("div")) {
    const n = row.childElementCount;
    if (n < 1 || n > 100) continue;
    const rr = row.getBoundingClientRect();
    if (rr.height <= 0 || rr.height > 12 || rr.width < 120 || rr.top > innerHeight * 0.5) continue;   // a thin row near the top
    const segs = [...row.children], rects = segs.map((x) => x.getBoundingClientRect());
    if (!rects.every((r) => r.height > 0 && r.height <= 6 && r.width >= 3)) continue;
    if (!rects.every((r, i) => i === 0 || (r.left > rects[i - 1].left && Math.abs(r.top - rects[0].top) <= 2))) continue;
    const left = rects[0].left, right = rects[n - 1].right;
    if (er && er.width && (cx < left - 40 || cx > right + 40)) continue;   // the story you clicked, not a neighbour's preview
    const fill = segs.map((x, i) => {   // how much of each bar is filled (width, scale or slide-in all work)
      const f = x.firstElementChild;
      if (!f) return null;
      const fr = f.getBoundingClientRect(), r = rects[i];
      return Math.max(0, Math.min(fr.right, r.right) - Math.max(fr.left, r.left)) / r.width;
    });
    if (fill.some((x) => x === null)) continue;
    let idx = fill.findIndex((x) => x > 0.02 && x < 0.98) + 1;
    if (!idx) {
      const full = fill.filter((x) => x >= 0.98).length;
      if (n > 1 && full === n) continue;   // all look full: can't tell which one
      idx = Math.min(n, full + 1);
    }
    const score = Math.abs((left + right) / 2 - cx);
    if (score < bestScore) { bestScore = score; best = idx; }
  }
  return best;
}

function storyUrl(el, path) {
  const n = storyIndex(el);
  let m = path.match(/^\/stories\/highlights\/(\d+)\/?(\d+)?/);
  if (m) {
    if (n) return "https://www.instagram.com/stories/highlights/" + m[1] + "/#hooknexa-item=" + n;
    const id = m[2] || storyIdFromMedia(el);
    return id ? "https://www.instagram.com/s/" + btoa("highlight:" + m[1]) + "?story_media_id=" + id
              : "https://www.instagram.com/stories/highlights/" + m[1] + "/";
  }
  m = path.match(/^\/stories\/([^/]+)\/?(\d+)?/);
  if (!m) return location.href.split("?")[0];
  // the Nth story of this account = exactly the one on screen (the id in the address can be missing or stale)
  if (n) return "https://www.instagram.com/stories/" + m[1] + "/#hooknexa-item=" + n;
  const id = m[2] || storyIdFromMedia(el);
  return "https://www.instagram.com/stories/" + m[1] + "/" + (id ? id + "/" : "");
}

// X: which media of the post was clicked (1-based, photos and videos counted together, like X does).
function xMediaNumber(el, art) {
  const cells = [...art.querySelectorAll('[data-testid="tweetPhoto"], [data-testid="videoPlayer"], [data-testid="videoComponent"]')]
    .filter((c) => !c.parentElement.closest('[data-testid="tweetPhoto"], [data-testid="videoPlayer"], [data-testid="videoComponent"]'))
    .filter((c) => !c.closest('div[role="link"]'));   // skip a quoted post's media
  if (cells.length < 2) return null;
  const i = cells.findIndex((c) => c.contains(el));
  return i >= 0 ? i + 1 : null;
}

// Instagram: which slide of a carousel post is showing (1-based). The post page keeps it in the address;
// in the feed we read the little dots under the post - the lit one is the slide you are on.
function igSlide(el) {
  const q = new URL(location.href).searchParams.get("img_index");
  if (q && /^\d+$/.test(q)) return +q;
  const post = el && el.closest && (el.closest("article") || el.closest("div[role=presentation]")
    || el.closest("div[role=dialog]") || el.closest("main"));
  return post ? litDot(post) : null;
}

function litDot(post) {
  for (const row of post.querySelectorAll("div")) {
    const dots = [...row.children];
    if (dots.length < 2 || dots.length > 20) continue;
    const small = dots.every((d) => { const r = d.getBoundingClientRect(); return r.width > 0 && r.width <= 12 && r.height <= 12; });
    if (!small) continue;
    // all dots share one look except the lit one
    const looks = dots.map((d) => d.className + "|" + getComputedStyle(d).opacity + "|" + getComputedStyle(d).backgroundColor);
    const odd = looks.filter((l) => looks.indexOf(l) === looks.lastIndexOf(l));
    if (dots.length > 2 && odd.length === 1) return looks.indexOf(odd[0]) + 1;
    if (dots.length === 2 && looks[0] !== looks[1]) {   // two dots: the lit one is more opaque / more colourful
      const score = (d) => { const c = getComputedStyle(d), m = (c.backgroundColor.match(/[\d.]+/g) || [0, 0, 0, 1]).map(Number);
        const sat = Math.max(m[0], m[1], m[2]) - Math.min(m[0], m[1], m[2]);
        return (+c.opacity) * (m[3] === undefined ? 1 : m[3]) * (40 + sat); };
      const s0 = score(dots[0]), s1 = score(dots[1]);
      if (s0 !== s1) return s0 > s1 ? 1 : 2;
    }
  }
  return null;
}

// Instagram: the photo you right-clicked, at the largest size the page offers (the original upload size).
function igPhoto(el) {
  if (!el || el.tagName !== "IMG") return null;
  const r = el.getBoundingClientRect();
  if (r.width < 250 || r.height < 250) return null;   // avatars, icons
  let best = el.currentSrc || el.src, bw = 0;
  for (const part of (el.srcset || "").split(",")) {
    const [u, w] = part.trim().split(/\s+/);
    const n = parseInt(w, 10) || 0;
    if (u && n > bw) { bw = n; best = u; }
  }
  return /^https:\/\/[^/]*(cdninstagram\.com|fbcdn\.net)\//.test(best) ? best : null;
}

const igPost = (p) => p.replace(/^\/[^/]+\/(?=(p|reel|reels|tv)\/)/, "/");   // newer links: /<user>/p/<code>/ -> /p/<code>/

function findTarget(elArg) {
  const el = elArg === undefined ? lastTarget : elArg;
  const host = location.hostname.replace(/^www\./, "");
  const path = location.pathname;

  // Instagram: an open story / reel / post page IS the target; in the feed, use the post link
  if (/(^|\.)instagram\.com$/.test(host)) {
    const ip = igPost(path);
    if (/^\/stories\//.test(ip)) return storyUrl(el, ip);
    if (/^\/(p|reel|reels|tv)\//.test(ip)) {
      const photo = igPhoto(el);
      if (photo) return photo;
      const n = /^\/p\//.test(ip) ? igSlide(el) : null;
      return location.origin + (ip.match(/^\/(?:p|reel|reels|tv)\/[^/?#]+/) || [ip])[0] + "/" + (n ? "#hooknexa-item=" + n : "");
    }
    const a = el && nearby(el, 'a[href*="/p/"], a[href*="/reel/"]', 15);
    const photo = igPhoto(el);
    if (photo) return photo;   // a photo in the feed: exactly that photo, even inside a carousel
    if (a) {
      const u = new URL(abs(a.getAttribute("href")));
      const url = u.origin + igPost(u.pathname), n = /\/p\//.test(url) ? igSlide(el) : null;
      return url + (n ? "#hooknexa-item=" + n : "");   // a carousel in the feed: only the slide you are on
    }
    return null;
  }
  // X / Twitter: the tweet (its timestamp links to /status/ID)
  if (/(^|\.)(x|twitter)\.com$/.test(host)) {
    const art = el && el.closest && el.closest("article");
    const a = art && (art.querySelector('a[href*="/status/"] time') || {}).parentElement || (art && art.querySelector('a[href*="/status/"]'));
    if (a && a.getAttribute) {
      const tweet = abs(a.getAttribute("href")).replace(/\/(photo|video|analytics)(\/\d+)?$/, "");
      const n = xMediaNumber(el, art);
      return n ? tweet + "/video/" + n : tweet;   // a post with several videos: only the one you clicked
    }
    if (/\/status\//.test(path)) return location.href.split("?")[0];
    return null;
  }
  // Reddit: the post permalink
  if (/(^|\.)reddit\.com$/.test(host)) {
    const post = el && el.closest && el.closest("shreddit-post");
    if (post && post.getAttribute("permalink")) return abs(post.getAttribute("permalink"));
    if (/\/comments\//.test(path)) return location.href.split("?")[0];
    return null;
  }
  // TikTok: the video / photo post
  if (/(^|\.)tiktok\.com$/.test(host)) {
    if (/\/(video|photo)\//.test(path)) return location.href.split("?")[0];
    const a = el && nearby(el, 'a[href*="/video/"], a[href*="/photo/"]', 15);
    return a ? abs(a.getAttribute("href")) : null;
  }
  // YouTube: the watch / shorts link under the cursor, else the page
  if (/(^|\.)youtube\.com$/.test(host)) {
    const a = el && nearby(el, 'a[href*="/watch"], a[href*="/shorts/"]', 8);
    if (a) return abs(a.getAttribute("href"));
    if (/^\/(watch|shorts\/)/.test(path)) return location.href;
    return null;
  }
  // Pinterest: the pin
  if (/(^|\.)pinterest\./.test(host)) {
    const a = el && nearby(el, 'a[href*="/pin/"]', 8);
    if (a) return abs(a.getAttribute("href"));
    if (/\/pin\//.test(path)) return location.href.split("?")[0];
    return null;
  }
  // Threads / Bluesky: the post
  if (/(^|\.)(threads\.net|threads\.com|bsky\.app)$/.test(host)) {
    const a = el && nearby(el, 'a[href*="/post/"]', 12);
    if (a) return abs(a.getAttribute("href")).split("?")[0];
    if (/\/post\//.test(path)) return location.href.split("?")[0];
    return null;
  }
  // LinkedIn: the feed update
  if (/(^|\.)linkedin\.com$/.test(host)) {
    const box = el && el.closest && el.closest("[data-urn*='activity'], [data-id*='activity']");
    const urn = box && (box.getAttribute("data-urn") || box.getAttribute("data-id"));
    if (urn) return "https://www.linkedin.com/feed/update/" + urn + "/";
    if (/\/(feed\/update|posts)\//.test(path)) return location.href.split("?")[0];
    return null;
  }
  // Tumblr: the post
  if (/(^|\.)tumblr\.com$/.test(host)) {
    const art = el && el.closest && el.closest("article");
    const a = art && art.querySelector('a[href*="/post/"], a[href*=".tumblr.com/"][href*="/"]');
    if (a) return abs(a.getAttribute("href")).split("?")[0];
    return null;
  }
  // Facebook: video / reel / photo links
  if (/(^|\.)facebook\.com$/.test(host)) {
    const a = el && nearby(el, 'a[href*="/videos/"], a[href*="/reel/"], a[href*="/watch"], a[href*="/photo"]', 15);
    if (a) return abs(a.getAttribute("href"));
    if (/\/(videos|reel|watch)/.test(path)) return location.href;
    return null;
  }
  return null;
}

// ---- Progress popup (beta): a small card in the corner while HookNexa downloads.
const cards = {};
let lastLang = null;
let shadow = null, hostEl = null;
const LOGO = () => '<img alt="" width="28" height="28" src="' + rt.getURL("icon48.png") + '">';   // the brand icon itself
const CHECK = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7"/></svg>';

// The Arabic font goes to the card through the page's font list (a shadow root can't load fonts of its own); the
// name is HookNexa's own and it covers Arabic letters only, so nothing on the page changes.
let fontAdded = false;
function arabicFont() {
  if (fontAdded || typeof FontFace !== "function" || !document.fonts) return;
  fontAdded = true;
  for (const [w, f] of [["400", "plex-arabic-400.woff2"], ["700", "plex-arabic-700.woff2"]])
    try {
      const face = new FontFace("HookNexa Arabic", "url(" + rt.getURL("fonts/" + f) + ")",
                                { weight: w, unicodeRange: "U+0600-06FF, U+0750-077F, U+08A0-08FF, U+FB50-FDFF, U+FE70-FEFF, U+200C-200F" });
      document.fonts.add(face); face.load().catch(() => {});
    } catch (e) { /* the system's Arabic font then */ }
}

function ui() {
  if (shadow && hostEl && hostEl.isConnected) return shadow;
  if (shadow && hostEl) { (document.body || document.documentElement).appendChild(hostEl); return shadow; }   // the page removed it: back
  const host = hostEl = document.createElement("hooknexa-progress");
  host.style.cssText = "all:initial;position:fixed;z-index:2147483647;bottom:20px;right:20px;";
  shadow = host.attachShadow({ mode: "closed" });
  shadow.innerHTML = `<style>
    :host{all:initial}
    .stack{display:flex;flex-direction:column;gap:10px;align-items:flex-end;max-height:calc(100vh - 40px);overflow-x:hidden;overflow-y:auto;
      scrollbar-width:thin;padding:2px}
    .card{width:300px;flex:none;box-sizing:border-box;padding:14px 16px 14px;border-radius:18px;background:#11141d;color:#eef1f7;
      font:13px/1.4 "Segoe UI",system-ui,sans-serif;box-shadow:0 12px 40px rgba(0,0,0,.45),0 0 0 1px #2f3547 inset;
      transform:translateY(16px);opacity:0;transition:transform .35s cubic-bezier(.2,.9,.3,1.2),opacity .3s}
    .card.rtl{font-family:"HookNexa Arabic","Segoe UI",system-ui,sans-serif}
    .card.in{transform:none;opacity:1}
    .card.out{transform:translateY(16px);opacity:0;pointer-events:none;transition-duration:.18s}
    .top{display:flex;align-items:center;gap:10px}
    .logo{width:28px;height:28px;display:grid;flex:none}
    .t{flex:1;min-width:0}
    .name{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .sub{color:#8e95a8;font-size:12px;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;line-height:1.45}
    .pct{font-weight:700;font-size:18px;color:#5ef2b0;font-variant-numeric:tabular-nums;direction:ltr}
    .x{all:unset;cursor:pointer;flex:none;width:28px;height:28px;border-radius:9px;display:grid;place-items:center;
      color:#8e95a8;font-size:15px;line-height:1;transition:background .15s,color .15s}
    .x:hover{color:#eef1f7;background:#1d212e}
    .x:focus-visible,.btn:focus-visible,.range input:focus-visible{outline:2px solid #5ef2b0;outline-offset:2px}
    .track{margin-top:12px;height:6px;border-radius:6px;background:#262b3a;overflow:hidden;position:relative}
    .track[hidden]{display:none}
    .fill{height:100%;width:0;border-radius:6px;background:linear-gradient(90deg,#5ef2b0,#8092ff);transition:width .45s linear}
    .rtl .fill{background:linear-gradient(270deg,#5ef2b0,#8092ff);margin-left:auto}
    .glide{position:absolute;top:0;bottom:0;width:35%;border-radius:6px;background:linear-gradient(90deg,transparent,#5ef2b0,transparent);
      opacity:0;animation:slide 1.3s cubic-bezier(.45,0,.55,1) infinite;animation-play-state:paused}
    .busy .glide{opacity:1;animation-play-state:running}
    .busy .fill{opacity:0}
    @keyframes slide{0%{left:-35%}100%{left:100%}}
    .rtl .glide{animation-direction:reverse}
    .done .fill{background:#2fbf71}.done .pct{color:#2fbf71}
    .pct svg{display:block}
    .err .fill{background:#e5484d;width:100%!important}.err .pct{color:#e5484d}
    .act{margin-top:10px;display:flex;gap:8px;justify-content:flex-end}
    .act[hidden]{display:none}
    .btn{all:unset;cursor:pointer;font-family:inherit;font-weight:600;font-size:12px;line-height:1;color:#eef1f7;background:#1d212e;white-space:nowrap;
      padding:8px 14px;border-radius:999px;box-shadow:0 0 0 1px #2f3547 inset;transition:background .15s}
    .btn:hover{background:#262b3a}
    .btn.main{background:#5ef2b0;color:#0a1c16;box-shadow:none}
    .btn.main:hover{background:#7af5c0}
    .btn:disabled{opacity:.6;cursor:default}
    .btn[hidden]{display:none}
    .rtl .act{justify-content:flex-start}
    .rtl{direction:rtl}
    @media (prefers-reduced-motion: reduce){.card,.card *{transition:none!important;animation:none!important}}
    .choose .act{justify-content:stretch}.choose .act .btn{flex:1;text-align:center;padding:10px 8px}
    .range{display:flex;gap:10px;margin-top:12px}.range[hidden]{display:none}
    .range label{flex:1;display:flex;flex-direction:column;gap:4px;color:#8e95a8;font-size:12px}
    .range input{all:unset;box-sizing:border-box;background:#1d212e;color:#eef1f7;border-radius:10px;padding:9px 10px;
      font-family:inherit;font-weight:600;font-size:14px;line-height:1;box-shadow:0 0 0 1px #2f3547 inset;direction:ltr;text-align:center}
    .range input:focus{box-shadow:0 0 0 2px #5ef2b0 inset}
    .choose .msg{color:#e5484d;font-size:12px;margin-top:6px;min-height:0}
    .name,.sub{unicode-bidi:plaintext}

    .rtl .name,.rtl .sub{text-align:right}
  </style><div class="stack" role="status" aria-live="polite"></div>`;
  (document.body || document.documentElement).appendChild(host);
  return shadow;
}


const dismissed = new Set();   // cards closed with ✕ stay closed for that download

function card(id) {
  if (cards[id]) return cards[id];
  const c = document.createElement("div");
  c.className = "card busy";
  c.innerHTML = `<div class="top"><div class="logo">${LOGO()}</div><div class="t"><div class="name"></div><div class="sub"></div></div>
    <div class="pct"></div><button class="x">✕</button></div><div class="track" role="progressbar" aria-valuemin="0" aria-valuemax="100"><div class="fill"></div><div class="glide"></div></div>
    <div class="act" hidden><button class="btn b1"></button><button class="btn b2"></button></div>`;
  c.querySelector(".x").addEventListener("click", (e) => {   // closes at once and does not come back
    e.stopPropagation();
    dismissed.add(id);
    drop(id, 0);
    chrome.runtime.sendMessage({ q: "hooknexa-dismiss", id }).catch(() => {});
  });
  for (const b of c.querySelectorAll(".btn")) b.addEventListener("click", () => press(id, c, b));
  // auto-close pauses while the pointer is on the card
  c.addEventListener("mouseenter", () => { c._hover = true; clearTimeout(c._t); });
  c.addEventListener("mouseleave", () => { c._hover = false; if (c._close) c._t = setTimeout(() => drop(id, 0), 4000); });
  ui().querySelector(".stack").appendChild(c);
  requestAnimationFrame(() => requestAnimationFrame(() => c.classList.add("in")));
  return (cards[id] = c);
}

async function press(id, c, btn) {
  const cmd = btn.dataset.cmd, ar = lastLang !== "en";
  if (!cmd || btn.disabled) return;
  btn.disabled = true;
  const paused = c._state === "paused";   // nobody follows a paused download: its Cancel is shown here
  if (cmd === "cancel") btn.textContent = ar ? "جارٍ الإلغاء…" : "Cancelling…";
  if (cmd === "undo" || cmd === "resume") { clearTimeout(c._t); c._close = 0; btn.textContent = "…"; }
  let res = null;
  try { res = await chrome.runtime.sendMessage(c._job ? { q: "hooknexa-cmd", cmd, id, job: c._job } : { q: "hooknexa-cmd", cmd, id }); }
  catch (e) {   // the extension was reloaded while this tab stayed open
    c.querySelector(".sub").textContent = ar ? "أعد تحميل الصفحة، ثم حاول مجددًا" : "Reload the page and try again";
  }
  btn.disabled = false;
  if (res && res.ok && cmd === "cancel" && paused) showProgress(id, { state: "cancelled", lang: lastLang, title: c.querySelector(".name").textContent });
  else if (res && res.ok) { if (cmd === "folder" || cmd === "open" || cmd === "play") drop(id, 0); }
  else if (res) {   // the app answered but couldn't, or didn't answer, or isn't installed: say which
    const why = res.why === "missing" ? (ar ? "تطبيق HookNexa غير مثبّت على هذا الجهاز" : "The HookNexa app is not installed on this PC")
      : res.why === "forbidden" ? (ar ? "حدّث HookNexa إلى أحدث إصدار" : "Update HookNexa to the latest version")
      : res.why === "noanswer" ? (ar ? "لم يستجب HookNexa. حاول مرة أخرى." : "HookNexa didn't answer. Try again.")
      : (ar ? "تعذّر على HookNexa تنفيذ هذا الطلب" : "HookNexa couldn't do that");
    c.querySelector(".sub").textContent = why;
  }
}

function drop(id, after) {
  const c = cards[id];
  if (!c) return;
  clearTimeout(c._t);
  const go = () => { c.classList.add("out"); setTimeout(() => c.remove(), 200); };
  if (after > 0) { c._t = setTimeout(() => drop(id, 0), after); return; }
  delete cards[id];
  go();
}

// close by itself after `ms` (paused while hovered)
function closeLater(id, c, ms) {
  clearTimeout(c._t);
  c._close = ms;
  if (!c._hover) c._t = setTimeout(() => drop(id, 0), ms);
}

const MEDIA_FILE = /\.(mp4|m4v|mkv|webm|mov|avi|flv|3gp|ts|mp3|m4a|opus|ogg|oga|wav|flac|aac|wma|jpe?g|png|webp|gif|avif|heic|bmp|tiff?)$/i;

function showProgress(id, p) {
  if (p.state === "off" || dismissed.has(id)) return;
  if (p.lang) lastLang = p.lang;
  const ar = (lastLang || (navigator.language.startsWith("ar") ? "ar" : "en")) === "ar";
  const T = (a, e) => (ar ? a : e);
  const c = card(id);
  if (Number.isSafeInteger(p.job) && p.job > 0) c._job = p.job;   // the app's id of this download (for the buttons)
  c._state = p.state;
  clearTimeout(c._t);   // a newer state: forget a pending close
  c._close = 0;
  c.classList.toggle("rtl", ar);
  if (ar) arabicFont();
  const xb = c.querySelector(".x");
  xb.title = T("إغلاق", "Close"); xb.setAttribute("aria-label", T("إغلاق", "Close"));
  const name = c.querySelector(".name"), sub = c.querySelector(".sub"), pct = c.querySelector(".pct"), fill = c.querySelector(".fill");
  const track = c.querySelector(".track");
  const bar = (v) => { track.hidden = v === null; if (v === null) track.removeAttribute("aria-valuenow"); else track.setAttribute("aria-valuenow", String(Math.floor(v))); };
  bar(0);
  const title = p.title || "HookNexa";
  const act = c.querySelector(".act"), b1 = c.querySelector(".b1"), b2 = c.querySelector(".b2");
  // up to two buttons: [main action] [second action]
  const action = (cmd, label, cmd2, label2) => {
    b1.dataset.cmd = cmd || ""; b1.textContent = label || ""; b1.hidden = !cmd; b1.classList.toggle("main", !!cmd2);
    b2.dataset.cmd = cmd2 || ""; b2.textContent = label2 || ""; b2.hidden = !cmd2;
    act.hidden = !cmd && !cmd2;
  };
  const mode = (busy) => { c.classList.toggle("busy", busy); c.classList.remove("done", "err"); };
  switch (p.state) {
    case "sent":
    case "reading":
      mode(true);
      name.textContent = T("جارٍ التحضير…", "Getting ready…");
      sub.textContent = p.queued ? T("بالانتظار", "Queued") : T("يقرأ الرابط", "Reading the link");
      pct.textContent = "";
      action(p.state === "reading" ? "cancel" : "", T("إلغاء", "Cancel"));
      break;
    case "downloading":
      name.textContent = title;
      if (p.pct >= 0) {
        mode(false);
        const v = Math.max(c._v || 0, Math.min(100, p.pct));   // never jumps back
        c._v = v;
        fill.style.width = v + "%";
        pct.textContent = Math.floor(v) + "%";
        bar(v);
      } else { mode(true); pct.textContent = ""; }   // photos & stories: no size known in advance
      if (p.wait) sub.textContent = p.wait === "paused" ? T("متوقف مؤقتًا", "Paused") : T("بالانتظار", "Queued");   // a file that waits or is paused in HookNexa
      else sub.textContent = [p.speed, p.eta && T("يتبقّى ", "") + p.eta + T("", " left")].filter(Boolean).join("  ·  ") || T("جارٍ التنزيل", "Downloading");
      if (p.canpause) action("pause", T("إيقاف مؤقت", "Pause"), "cancel", T("إلغاء", "Cancel"));
      else action("cancel", T("إلغاء", "Cancel"));
      break;
    case "paused": {   // the part that is there stays; no time limit, and Continue starts HookNexa again if it has closed
      mode(false);
      const v = Math.max(c._v || 0, Math.min(100, p.pct || 0));
      fill.style.width = v + "%";
      name.textContent = title;
      sub.textContent = T("متوقف مؤقتًا", "Paused");
      pct.textContent = Math.floor(v) + "%";
      bar(v);
      action("resume", T("متابعة", "Continue"), "cancel", T("إلغاء", "Cancel"));
      break;
    }
    case "finishing":
      mode(false);
      fill.style.width = "100%";
      name.textContent = title;
      sub.textContent = T("جارٍ تجهيز الملف…", "Finishing the file…");
      pct.textContent = "100%";
      bar(100);
      action("cancel", T("إلغاء", "Cancel"));
      break;
    case "compressing": {   // Compress (Settings): the finished video is being made smaller
      mode(false);
      const v = Math.max(0, Math.min(100, p.pct || 0));
      fill.style.width = v + "%";
      name.textContent = title;
      sub.textContent = T("جارٍ ضغط الفيديو…", "Compressing the video…");
      pct.textContent = Math.floor(v) + "%";
      bar(v);
      action("cancel", T("تخطّي الضغط", "Skip compressing"));
      break;
    }
    case "done": {
      mode(false);
      c.classList.add("done");
      fill.style.width = "100%";
      name.textContent = title;
      // the video came without the subtitles that were asked for: said here, not found out later
      sub.textContent = p.subs === "refused" ? T("تمّ التنزيل بلا ترجمة: لم يسمح الموقع بها الآن", "Downloaded without subtitles: the site refused them")
        : p.subs === "none" ? T("تمّ التنزيل، ولا ترجمة له باللغة المختارة", "Downloaded; it has no subtitles in your language") : T("تمّ التنزيل", "Downloaded");
      pct.innerHTML = CHECK;   // our own constant, no page data
      bar(100);
      const one = p.file && (p.files || 1) <= 1 && MEDIA_FILE.test(p.file);
      if (one) action("play", T("فتح الملف", "Open file"), "folder", T("إظهار في المجلد", "Show in folder"));
      else action(p.file || p.dir ? "folder" : "", T("فتح المجلد", "Open folder"));
      closeLater(id, c, 12000);
      break;
    }
    case "hint":   // the right-click found nothing HookNexa can download (e.g. Instagram's home page)
      mode(false);
      if (p.why === "selection") {
        name.textContent = T("لا يوجد رابط في النص المحدد", "The selected text is not a link");
        sub.textContent = T("حدّد رابطًا، أو انقر بالزر الأيمن على الفيديو أو الصورة نفسها", "Select a link, or right-click the video or picture itself");
      } else {
        name.textContent = T("لا يوجد هنا ما يمكن تنزيله", "Nothing to download here");
        sub.textContent = T("افتح المنشور أو القصة، ثم انقر عليها بالزر الأيمن", "Open the post or story, then right-click it");
      }
      pct.textContent = "";
      bar(null);
      action("", "");
      closeLater(id, c, 6000);
      break;
    case "retrying":   // the connection dropped; HookNexa tries again by itself and this card follows it
      mode(true);
      name.textContent = T("انقطع الاتصال", "Connection lost");
      sub.textContent = T("ستُعاد المحاولة تلقائيًا", "Retrying automatically") + (p.eta ? T(" بعد ", " in ") + p.eta : "") + "…";
      pct.textContent = "";
      action("resume", T("استئناف الآن", "Resume now"), "cancel", T("إلغاء", "Cancel"));
      break;
    case "ask":   // HookNexa asks something in its window first (a very long list, a one-time component): no time limit
      mode(false);
      name.textContent = T("بانتظار إجابتك", "Waiting for your answer");
      sub.textContent = T("في نافذة HookNexa", "In the HookNexa window");
      pct.textContent = "";
      bar(null);
      action("open", T("فتح HookNexa", "Open HookNexa"));
      break;
    case "cancelled":
      mode(false);
      fill.style.width = "0%";
      name.textContent = title;
      // a hand-off whose browser copy couldn't be stopped: say so, never a plain "Cancelled" (L-2)
      sub.textContent = p.kept ? T("أُلغي هنا، وقد يُكمل متصفحك نسخته", "Cancelled here; your browser may still finish its own copy") : T("أُلغي التنزيل", "Cancelled");
      pct.textContent = "";
      bar(null);
      if (p.act === "undo") {   // 5 seconds to change your mind; then HookNexa deletes this download's files
        action("undo", T("تراجع", "Undo"));
        closeLater(id, c, 5500);
      } else { action("", ""); closeLater(id, c, 2500); }
      break;
    default:   // error, lost
      mode(false);
      c.classList.add("err");
      name.textContent = p.state === "lost" ? T("لم يصل ردّ من HookNexa", "No answer from HookNexa") : T("تعذّر التنزيل", "Download failed");
      pct.textContent = "!";
      if (p.act === "resume") {   // the unfinished part is kept: continue where it stopped
        sub.textContent = T("الجزء المنزَّل محفوظ", "The downloaded part is saved");
        action("resume", T("استئناف", "Resume"), "open", T("فتح HookNexa", "Open HookNexa"));
        closeLater(id, c, 30000);
      } else {
        sub.textContent = T("افتح HookNexa لمعرفة التفاصيل", "Open HookNexa for details");
        action("open", T("فتح HookNexa", "Open HookNexa"));
        closeLater(id, c, 12000);
      }
  }
}


// ---- Pick from the page (toolbar button or Alt+Shift+S): the pointer becomes a picker. Hovering shows what would be
// downloaded (through transparent layers, like right-click); a click picks it; Esc leaves. Every frame runs its own
// copy, so videos inside embedded players can be picked too. While picking, clicks never reach the page.
let picking = false, pickUi = null, pickLang = "ar", pickMove = null, pickRaf = 0;
const PICK_BLOCK = ["mousedown", "mouseup", "click", "dblclick", "pointerdown", "pointerup", "auxclick", "contextmenu"];

function pickAt(x, y) {
  const list = under(x, y).filter((e) => !(e.closest && e.closest("hooknexa-pick, hooknexa-progress")));
  for (const e of list) {
    const t = e.tagName;
    if (t === "VIDEO") return { el: e, kind: "video" };
    if (t === "AUDIO") return { el: e, kind: "audio" };
    if (t === "IMG") { const r = e.getBoundingClientRect(); if (r.width >= 40 && r.height >= 40) return { el: e, kind: "image" }; }
    if (t === "IFRAME") return null;   // that frame's own copy of this script shows what is inside it
  }
  const top = list[0];
  const a = top && top.closest && top.closest("a[href]");
  if (a && /^https?:/.test(a.href)) return { el: a, kind: "link" };
  return top ? { el: top, kind: "page" } : null;
}

function pickLabel(kind) {
  const ar = pickLang !== "en";
  return ({ video: ar ? "فيديو" : "Video", audio: ar ? "صوت" : "Audio", image: ar ? "صورة" : "Image",
            link: ar ? "رابط" : "Link", page: ar ? "الصفحة كلها" : "This page" })[kind] || "";
}

function startPick(lang) {
  if (picking) return;
  picking = true; pickLang = lang === "en" ? "en" : "ar";
  const host = document.createElement("hooknexa-pick");
  // HookNexa's own layer takes the pointer (crosshair) and the clicks: nothing is added to the page's styles
  host.style.cssText = "all:initial;position:fixed;inset:0;z-index:2147483647;pointer-events:auto;cursor:crosshair;";
  const sh = host.attachShadow({ mode: "closed" });
  sh.innerHTML = `<style>
    .box{position:fixed;display:none;border:2px solid #5ef2b0;border-radius:10px;box-shadow:0 0 0 4px rgba(94,242,176,.28);transition:all .08s ease-out}
    @media (prefers-reduced-motion: reduce){.box{transition:none}}
    .tag,.bar{position:fixed;font:600 12px/1.2 "IBM Plex Sans Arabic","Segoe UI",system-ui,sans-serif;white-space:nowrap}
    .tag{display:none;color:#0a1c16;background:#5ef2b0;padding:6px 10px;border-radius:999px}
    .bar{top:14px;left:50%;transform:translateX(-50%);color:#eef1f7;background:#11141d;padding:10px 16px;border-radius:999px;
      box-shadow:0 8px 30px rgba(0,0,0,.4),0 0 0 1px #2f3547 inset;font-size:13px}
  </style><div class="box"></div><div class="tag"></div>`;
  if (window.top === window) {   // one hint at the top of the page
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.textContent = pickLang === "en" ? "Point at a video, image or audio and click it  ·  Esc to stop"
                                        : "أشِر إلى فيديو أو صورة أو صوت، ثم انقر عليه  ·  Esc للخروج";
    sh.appendChild(bar);
  }
  (document.body || document.documentElement).appendChild(host);
  pickUi = { host, box: sh.querySelector(".box"), tag: sh.querySelector(".tag") };
  window.addEventListener("mousemove", onPickMove, true);
  window.addEventListener("keydown", onPickKey, true);
  for (const ev of PICK_BLOCK) window.addEventListener(ev, onPickBlock, true);
}

function stopPick(tellOthers) {
  if (!picking) return;
  picking = false;
  window.removeEventListener("mousemove", onPickMove, true);
  window.removeEventListener("keydown", onPickKey, true);
  for (const ev of PICK_BLOCK) window.removeEventListener(ev, onPickBlock, true);
  if (pickUi) pickUi.host.remove();
  pickUi = null;
  if (tellOthers) rt.sendMessage({ q: "hooknexa-pick-end" }).catch(() => {});   // the other frames stop too
}

function onPickMove(e) {
  pickMove = [e.clientX, e.clientY];
  if (!pickRaf) pickRaf = requestAnimationFrame(() => { pickRaf = 0; if (picking && pickMove) showPick(pickMove[0], pickMove[1]); });
}

function showPick(x, y) {
  const h = pickAt(x, y), ui = pickUi;
  if (!ui) return;
  if (h && h.kind !== "page") {
    const r = h.el.getBoundingClientRect();
    Object.assign(ui.box.style, { display: "block", left: r.left - 3 + "px", top: r.top - 3 + "px", width: r.width + 2 + "px", height: r.height + 2 + "px" });
  } else ui.box.style.display = "none";
  ui.tag.textContent = h ? pickLabel(h.kind) : "";
  Object.assign(ui.tag.style, { display: h ? "block" : "none", left: Math.min(x + 16, innerWidth - 120) + "px", top: Math.min(y + 18, innerHeight - 34) + "px" });
}

function onPickBlock(e) {
  e.preventDefault(); e.stopImmediatePropagation();
  if (e.type === "click" && e.button === 0 && e.isTrusted) pickNow(e.clientX, e.clientY);   // the user's click only
}

function onPickKey(e) {
  if (e.key !== "Escape") return;
  e.preventDefault(); e.stopImmediatePropagation();
  stopPick(true);
}

function pickNow(x, y) {
  const h = pickAt(x, y);
  stopPick(true);
  if (!h) return;
  lastTarget = h.el; lastPoint = [x, y];   // the same logic as a right-click on it
  let url = null, media = null;
  try { url = findTarget(); } catch (e) { url = null; }
  try { media = mediaUnder(); } catch (e) { media = null; }
  const v = h.kind === "video" || h.kind === "audio" ? h.el : null;
  const link = h.kind === "link" ? h.el.href : ((h.el.closest && h.el.closest("a[href]")) || {}).href || "";
  rt.sendMessage({ q: "hooknexa-picked", kind: h.kind, url, media, src: h.el.currentSrc || h.el.src || "", link,
                   duration: v && isFinite(v.duration) ? v.duration : 0, at: v ? v.currentTime || 0 : 0, title: document.title }).catch(() => {});
}

// ---- After a pick: "Video or audio?" then "All of it or a part?" (part: from / to). Shown in the page's corner card.
const parseTime = (t) => {
  t = String(t).trim();
  if (!/^\d+(:\d{1,2}){0,2}(\.\d+)?$/.test(t)) return NaN;
  return t.split(":").reduce((a, x) => a * 60 + parseFloat(x), 0);
};
const showTime = (v) => {
  v = Math.max(0, Math.floor(v));
  const h = Math.floor(v / 3600), m = Math.floor(v / 60) % 60, sec = v % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : String(m)) + ":" + String(sec).padStart(2, "0");
};

function chooser(id, p) {
  const ar = (p.lang || lastLang || "ar") !== "en";
  const T = (a, e) => (ar ? a : e);
  const c = document.createElement("div");
  c.className = "card choose" + (ar ? " rtl" : "");
  if (ar) arabicFont();
  c.innerHTML = `<div class="top"><div class="logo">${LOGO()}</div><div class="t"><div class="name"></div><div class="sub"></div></div>
    <button class="x">✕</button></div>
    <div class="act q"><button class="btn main a"></button><button class="btn b"></button><button class="btn c" hidden></button></div>
    <div class="range" hidden><label><span class="l1"></span><input class="from" spellcheck="false"></label><label><span class="l2"></span><input class="to" spellcheck="false"></label></div>
    <div class="act go" hidden><button class="btn main ok"></button></div><div class="msg"></div>`;
  c.querySelector(".x").title = T("إغلاق", "Close"); c.querySelector(".x").setAttribute("aria-label", T("إغلاق", "Close"));
  const $ = (q) => c.querySelector(q);
  const close = () => { c.classList.add("out"); setTimeout(() => c.remove(), 200); };
  const go = (kind, section) => { rt.sendMessage({ q: "hooknexa-go", id, kind, section }).catch(() => {}); close(); };
  $(".x").addEventListener("click", close);
  $(".sub").textContent = p.title || "";
  $(".sub").dir = "auto";   // an Arabic title reads right-to-left, an English one left-to-right, each cut at its own end
  let kind = p.gif ? "gif" : p.audioOnly ? "audio" : null;
  const ask = (title, a, b, onA, onB, c, onC) => {
    $(".name").textContent = title; $(".a").textContent = a; $(".b").textContent = b;
    $(".a").onclick = onA; $(".b").onclick = onB;
    $(".c").hidden = !c; $(".c").textContent = c || ""; $(".c").onclick = onC || null;
  };
  const range = () => {   // from / to, starting where the video is playing (a GIF: 5 seconds, a part: 30)
    const dur = p.duration > 0 ? p.duration : 0, from = Math.min(p.at > 0 ? p.at : 0, dur || Infinity);
    const span = kind === "gif" ? 5 : 30, to = dur ? Math.min(dur, from + span) : from + span;
    $(".q").hidden = true; $(".range").hidden = false; $(".go").hidden = false;
    $(".name").textContent = kind === "gif" ? T("أيّ جزء يصبح صورة GIF؟", "Which part becomes the GIF?") : T("أيّ جزء؟", "Which part?");
    $(".l1").textContent = T("من", "From"); $(".l2").textContent = T("إلى", "To");
    $(".from").value = showTime(from); $(".to").value = showTime(to);
    $(".ok").textContent = kind === "gif" ? T("صنع GIF", "Make the GIF") : T("تنزيل", "Download");
    $(".from").focus();
  };
  const whole = () => (p.part || kind === "gif") ? range()
    : ask(T("كاملًا أم جزءًا منه؟", "All of it or a part?"), T("كاملًا", "All of it"), T("جزءًا منه", "A part"), () => go(kind, null), range);
  const submit = () => {
    const a = parseTime($(".from").value), b = parseTime($(".to").value), dur = p.duration > 0 ? p.duration : 0;
    if (!(a >= 0) || !(b > a) || (dur && a >= dur)) { $(".msg").textContent = T("الوقت غير صحيح (مثال: 1:05)", "Check the times (e.g. 1:05)"); return; }
    go(kind, { start: a, end: dur ? Math.min(b, dur) : b });
  };
  $(".ok").addEventListener("click", submit);
  c.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !$(".range").hidden) submit();
    if (e.key === "Escape") close();
    e.stopPropagation();   // typing here is not for the page's shortcuts
  });
  if (kind) whole();
  else ask(T("ماذا تريد أن تنزّل؟", "What do you want to download?"), T("فيديو", "Video"), T("الصوت فقط", "Audio only"),
    () => { kind = "video"; whole(); }, () => { kind = "audio"; whole(); }, "GIF", () => { kind = "gif"; whole(); });
  ui().querySelector(".stack").appendChild(c);
  requestAnimationFrame(() => requestAnimationFrame(() => c.classList.add("in")));
  if (!$(".q").hidden) $(".a").focus();   // the first answer has the keyboard (Esc closes)
  return c;
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (msg && msg.q === "hooknexa-pick") { startPick(msg.lang); reply({ ok: true }); return; }
  if (msg && msg.q === "hooknexa-pick-stop") { stopPick(false); return; }
  if (msg && msg.q === "hooknexa-choose") { if (window.top === window) chooser(msg.id, msg.p || {}); return; }
  if (msg && msg.q === "hooknexa-progress") {
    if (window.top === window) showProgress(msg.id, msg.p || {});
    return;
  }
  if (msg && msg.q === "hooknexa-blob") {   // a picture this page holds in memory (blob:/data:), e.g. a sticker
    (async () => {
      try {
        if (!/^(blob|data):/.test(msg.url || "")) throw new Error("not a page picture");
        const b = await (await fetch(msg.url)).blob();
        if (!/^image\//.test(b.type) || b.size > 20 * 1024 * 1024) throw new Error("not a picture, or too big");
        const data = await new Promise((ok, no) => { const fr = new FileReader(); fr.onload = () => ok(String(fr.result).split(",")[1] || ""); fr.onerror = no; fr.readAsDataURL(b); });
        reply({ data });
      } catch (e) { reply({}); }
    })();
    return true;
  }
  if (msg && msg.q === "hooknexa-target") {
    // from the right-click menu: what was under the pointer at the moment of the right-click
    if (msg.from !== "page" && snap && Date.now() - snap.at < 60000) { reply({ url: snap.url, media: snap.media }); return; }
    let url = null, media = null;
    try { url = msg.from === "page" ? findTarget(null) : findTarget(); } catch (e) { url = null; }   // toolbar: the page itself
    try { media = msg.from === "page" ? null : mediaUnder(); } catch (e) { media = null; }
    reply({ url, media });
  }
});

if (typeof window.__hooknexaTestHook === "function") window.__hooknexaTestHook({ findTarget, storyIndex, igSlide, pickAt });   // tests only (page scripts can't see this world)
})();
