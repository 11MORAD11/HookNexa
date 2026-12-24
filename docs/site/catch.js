// The page's own catches: right-click (or tap) a picture or a loop, choose, and its real file waits on the shelf.
// Nothing is downloaded until the visitor clicks Keep it.
(function () {
  var W = window.HOOK, rtl = document.documentElement.dir === "rtl", still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var $ = function (s, r) { return (r || document).querySelector(s); }, all = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };

  // a phone can't run a Windows program: its button sends the page to the PC instead
  var ua = navigator.userAgent;
  if (/Android|iPhone|iPad|Mobile/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) all(".get").forEach(function (a) {
    a.textContent = W.send; a.href = location.href;
    a.addEventListener("click", function (e) {
      e.preventDefault();
      var copy = function () { navigator.clipboard && navigator.clipboard.writeText(location.href).then(function () { a.textContent = W.copied; }); };
      if (navigator.share) navigator.share({ title: "HookNexa", url: location.href }).catch(function () {}); else copy();
    });
  });

  var menu = $(".menu"), shelf = $(".shelf"), said = $(".said"), line = $("#line path"); if (!menu) return;
  var from = null, native = null, caught = {}, told = 0;
  $("#play").hidden = false;
  all(".hint .mouse, .hint .touch, .hint button").forEach(function (h) { h.hidden = false; });
  var vids = all("video"), stop = $("#stop");
  function play(on) { vids.forEach(function (v) { on ? v.play().catch(function () {}) : v.pause(); }); stop.textContent = on ? W.stop : W.play; stop.dataset.on = on ? 1 : ""; }
  stop.addEventListener("click", function () { play(!stop.dataset.on); }); play(!still);

  function under(e) { // the item under the pointer, also through the layer on top of it
    return document.elementsFromPoint(e.clientX, e.clientY).map(function (n) { return n.closest(".catch"); }).filter(Boolean)[0];
  }
  function shut(back) { if (menu.hidden) return; menu.hidden = true; from && from.classList.remove("on"); if (back && from) from.focus({ preventScroll: true }); }
  function fill(list) {
    all("button", menu).forEach(function (b) { b.remove(); });
    list.forEach(function (o) { var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "menuitem"); b.textContent = o.t; b.onclick = function () { o.of ? (fill(o.of), $("button", menu).focus()) : hook(o); }; menu.appendChild(b); });
  }
  function open(item, x, y) {
    shut(); from = item; item.classList.add("on"); fill(W.items[item.dataset.hook]); menu.hidden = false;
    menu.classList.toggle("sheet", innerWidth <= 704);
    var w = menu.offsetWidth, h = menu.offsetHeight;
    menu.style.left = Math.max(8, Math.min(rtl ? x - w : x, innerWidth - w - 8)) + "px"; menu.style.top = Math.max(8, Math.min(y, innerHeight - h - 8)) + "px";
    $("button", menu).focus({ preventScroll: true });
  }
  function start(e) {
    var t = e.target.closest && e.target.closest(".catch, .glass"); if (!t) return;
    var r = t.getBoundingClientRect(), key = !e.clientX && !e.clientY, item = key ? t : under(e) || (t.matches(".catch") && t); if (!item) return;
    if (e.type === "contextmenu" && native === item && !menu.hidden) { shut(); return; } // a second right-click: the browser's own menu
    e.preventDefault(); native = item; open(item, key ? r.left + r.width / 2 : e.clientX, key ? r.top + r.height / 2 : e.clientY);
  }
  document.addEventListener("contextmenu", start); document.addEventListener("click", start);
  document.addEventListener("pointerdown", function (e) { if (!menu.contains(e.target) && !(e.target.closest && e.target.closest(".catch, .glass"))) shut(); });
  addEventListener("scroll", function () { shut(); }, { passive: true });
  menu.addEventListener("focusout", function (e) { if (e.relatedTarget && !menu.contains(e.relatedTarget)) shut(); });
  menu.addEventListener("contextmenu", function (e) { e.preventDefault(); });
  menu.addEventListener("keydown", function (e) {
    var b = all("button", menu), i = b.indexOf(document.activeElement), to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: b.length - 1 }[e.key];
    if (to !== undefined) { e.preventDefault(); b[(to + b.length) % b.length].focus(); } else if (e.key === "Escape") shut(true);
  });

  function put(o, src, what) {
    $("img", shelf).src = src; $("b", shelf).textContent = "\u2068" + o.n + "\u2069"; $("p span", shelf).textContent = o.s + (told ? "" : ". " + W.first); told = 1;
    var a = $("a", shelf); a.href = W.base + o.f; a.download = o.n; shelf.hidden = false; a.focus({ preventScroll: true });
    said.textContent = o.n + (rtl ? "، " : ", ") + o.s; caught[what] = 1;
    $("#end").textContent = W.many.replace("#", Object.keys(caught).length);
  }
  function hook(o) {
    var item = from, m = $("img, video", item), r = m.getBoundingClientRect(), src = m.poster || m.currentSrc || m.src; shut();
    if (still || !m.animate) return put(o, src, item.dataset.hook);
    var x = r.left + r.width / 2, y = r.top + r.height / 2;
    line.setAttribute("d", "M" + x + " 0 C" + (x + 26) + " " + y * .35 + " " + (x - 26) + " " + y * .7 + " " + x + " " + y);
    var len = line.getTotalLength(); line.style.strokeDasharray = len;
    line.animate([{ strokeDashoffset: len }, { strokeDashoffset: 0 }], { duration: 320, easing: "ease-in", fill: "forwards" }).onfinish = function () {
      line.animate([{ strokeDashoffset: 0 }, { strokeDashoffset: len }], { duration: 300, easing: "ease-out", fill: "forwards" });
      var c = new Image(), q = Math.min($(".shelf .in").getBoundingClientRect().width || 1e4, Math.min(1120, innerWidth - 40)), sx = rtl ? innerWidth / 2 + q / 2 - 64 : innerWidth / 2 - q / 2;
      c.src = src; c.className = "fly"; c.style.cssText = "left:" + r.left + "px;top:" + r.top + "px;width:" + r.width + "px;height:" + r.height + "px"; document.body.appendChild(c);
      c.animate([{ transform: "none", transformOrigin: "0 0" }, { transform: "translate(" + (sx - r.left) + "px," + (innerHeight - 62 - r.top) + "px) scale(" + 64 / r.width + "," + 48 / r.height + ")", transformOrigin: "0 0" }], { duration: 480, easing: "cubic-bezier(.5,0,.2,1)" }).onfinish = function () { c.remove(); put(o, src, item.dataset.hook); };
    };
  }
  function away() { shelf.hidden = true; from && from.focus({ preventScroll: true }); }
  $("button", shelf).addEventListener("click", away); shelf.addEventListener("keydown", function (e) { if (e.key === "Escape") away(); });
})();
