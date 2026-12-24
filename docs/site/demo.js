// The try-it panel: right-click (or tap) the picture, choose, watch the card. Nothing is downloaded.
(function () {
  var box = document.querySelector(".try"); if (!box) return;
  var scene = box.querySelector(".scene"), hint = box.querySelector(".hint"), menu = box.querySelector(".menu"), job = box.querySelector(".job");
  var t = box.dataset, timer = 0, rtl = document.documentElement.dir === "rtl";
  function shut() { menu.hidden = true; }
  function open(x, y) {
    clearInterval(timer); job.hidden = true; hint.hidden = true; menu.hidden = false;
    var w = box.clientWidth, h = box.clientHeight, mw = menu.offsetWidth, mh = menu.offsetHeight;
    menu.style.left = Math.max(8, Math.min(rtl ? x - mw : x, w - mw - 8)) + "px";
    menu.style.top = Math.max(8, Math.min(y, h - mh - 8)) + "px";
    menu.querySelector("button").focus({ preventScroll: true });
  }
  function at(e) { var r = box.getBoundingClientRect(); return e.clientX || e.clientY ? [e.clientX - r.left, e.clientY - r.top] : [r.width / 2, r.height / 4]; }
  box.addEventListener("contextmenu", function (e) { e.preventDefault(); var p = at(e); open(p[0], p[1]); });
  scene.addEventListener("click", function (e) { if (!menu.hidden) { shut(); hint.hidden = !job.hidden; return; } var p = at(e); open(p[0], p[1]); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !menu.hidden) { shut(); hint.hidden = false; scene.focus(); } });
  function say(title, sub, p, links) {
    job.hidden = false; job.style.setProperty("--p", p);
    job.querySelector("b").textContent = title; job.querySelector("span").textContent = sub;
    var row = job.querySelector("div"); if (row.dataset.now !== links.join()) {
      row.dataset.now = links.join(); row.textContent = "";
      links.forEach(function (l) { var b = document.createElement("button"); b.type = "button"; b.textContent = l; b.onclick = function () { clearInterval(timer); job.hidden = true; hint.hidden = false; }; row.appendChild(b); });
    }
  }
  menu.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    var p = 0, name = b.dataset.file; shut();
    (function step() {
      say(name, p < 100 ? t.busy + " " + p + "%" : t.done, p, p < 100 ? [t.cancel] : [t.open, t.folder]);
    })();
    clearInterval(timer);
    timer = setInterval(function () { p = Math.min(100, p + 4); say(name, p < 100 ? t.busy + " " + p + "%" : t.done, p, p < 100 ? [t.cancel] : [t.open, t.folder]); if (p === 100) clearInterval(timer); }, 90);
  });
})();
