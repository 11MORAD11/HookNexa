// Toolbar menu: download what this tab shows (video or audio), or open the HookNexa app.
const $ = (id) => document.getElementById(id);

function texts(ar) {
  const T = (a, e) => (ar ? a : e);
  document.documentElement.dir = ar ? "rtl" : "ltr";
  document.documentElement.lang = ar ? "ar" : "en";
  $("video").textContent = T("تنزيل هذا الفيديو", "Download this video");
  $("audio").textContent = T("تنزيل الصوت فقط", "Download audio only");
  $("open").textContent = T("فتح HookNexa", "Open HookNexa");
  $("get").textContent = T("تنزيل HookNexa (مجانًا)", "Get HookNexa (free)");
  $("again").textContent = T("إعادة الفحص", "Check again");
  $("list").textContent = T("تنزيل قائمة التشغيل كاملة", "Download the whole playlist");
  $("pickText").textContent = T("اختيار من الصفحة", "Pick from the page");
  $("handoffText").textContent = T("تحويل تنزيلات المتصفح إلى HookNexa", "Send browser downloads to HookNexa");
  $("minText").textContent = T("للملفات التي لا يقل حجمها عن:", "Only files of at least:");
  for (const o of $("handoffMin").options) o.textContent = o.value === "0" ? T("أي حجم", "Any size") : o.value + T(" ميغابايت", " MB");
  $("hint").textContent = T("أو انقر بالزر الأيمن على أي فيديو أو صورة أو قصة، ثم اختر HookNexa.",
                            "Or right-click any video, photo or story, then choose HookNexa.");
  return T;
}

// This popup is always read fresh from disk, but the background keeps running the code it started with. After HookNexa is
// updated, an older background doesn't know the newer messages: reload the extension once (open the popup again after).
const PROTO = 5;
async function backgroundIsCurrent() {
  const p = await chrome.runtime.sendMessage({ q: "hooknexa-proto" }).catch(() => null);
  if (p && p.proto === PROTO) return true;
  const { reloadedAt = 0 } = await chrome.storage.local.get("reloadedAt");
  if (Date.now() - reloadedAt < 60000) return true;   // just reloaded: never loop
  await chrome.storage.local.set({ reloadedAt: Date.now() });
  chrome.runtime.reload();
  return false;
}

(async () => {
  const { lang } = await chrome.storage.local.get("lang");
  let T = texts(lang !== "en");
  if (!(await backgroundIsCurrent())) { $("state").textContent = T("جارٍ تحديث الإضافة… افتح القائمة مرة أخرى.", "Updating the extension… open this again."); return; }
  const st = await chrome.runtime.sendMessage({ q: "hooknexa-status" }).catch(() => null);
  if (st && st.lang) T = texts(st.lang !== "en");
  const s = $("state");
  if (st && st.ok) { s.textContent = T("متصل", "Connected") + "  ·  v" + st.version; s.className = "state ok"; }
  else {   // say which problem it is, and what to do about it
    const why = (st && st.why) || "missing";
    s.textContent = why === "forbidden" ? T("حدّث HookNexa: النسخة المثبّتة لا تعرف هذه الإضافة بعد.", "Update HookNexa: the installed version doesn't know this extension yet.")
      : why === "noanswer" ? T("لم يستجب HookNexa. حاول مرة أخرى.", "HookNexa didn't answer. Try again.")
      : T("تطبيق HookNexa غير مثبّت", "The HookNexa app is not installed");
    s.className = "state bad";
    $("get").hidden = why === "noanswer";
    $("again").hidden = false;
    $("hint").textContent = why === "missing" ? T("الإضافة تعمل مع تطبيق HookNexa على جهازك: ثبّته، ثم أعد الفحص.", "The extension works with the HookNexa app on your PC: install it, then check again.")
      : why === "forbidden" ? T("نزّل أحدث إصدار من الصفحة نفسها، ثم أعد الفحص.", "Get the latest version from the same page, then check again.") : "";
    ["video", "audio", "open", "pick"].forEach((id) => { $(id).disabled = true; $(id).hidden = true; });   // nothing they could do now
    await handoffShow();   // still switchable: with no app the browser keeps its downloads anyway
    return;
  }
  await handoffShow();
  // a playlist (or a video inside one): one more button, for every item of the list
  const lk = await chrome.runtime.sendMessage({ q: "hooknexa-list" }).catch(() => null);
  if (lk && lk.kind) {
    $("list").hidden = false;
    if (lk.kind === 1) { $("video").textContent = T("هذا الفيديو فقط", "This video only"); only = true; }
    else $("video").hidden = true;   // a playlist or channel page: the list button is the one action
  }
})();

let only = false;   // "This video only": that video alone, whatever the app's playlist setting says
$("video").onclick = () => { chrome.runtime.sendMessage(only ? { q: "hooknexa-page", kind: "video", only: true } : { q: "hooknexa-page", kind: "video" }); window.close(); };
$("list").onclick = () => { chrome.runtime.sendMessage({ q: "hooknexa-page", kind: "list" }); window.close(); };
$("audio").onclick = () => { chrome.runtime.sendMessage({ q: "hooknexa-page", kind: "audio" }); window.close(); };
$("get").onclick = () => { chrome.tabs.create({ url: "https://github.com/11MORAD11/HookNexa/releases/latest" }); window.close(); };
$("again").onclick = () => location.reload();
$("open").onclick = () => { chrome.runtime.sendMessage({ q: "hooknexa-cmd", cmd: "open" }); window.close(); };
// the pointer becomes a picker on the page: point at a video, image or audio and click it
$("pick").onclick = async () => {
  const res = await chrome.runtime.sendMessage({ q: "hooknexa-pick" }).catch(() => null);
  if (res && res.ok) { window.close(); return; }
  const T = (a, e) => (document.documentElement.dir === "rtl" ? a : e), why = res && res.why;
  $("hint").textContent =
    why === "locked" ? T("لا يمكن الاختيار في هذه الصفحة؛ فصفحات المتصفح ومتاجر الإضافات محميّة.", "Picking isn't possible here: browser pages and extension stores are protected.")
    : why === "access" ? (/Firefox\//.test(navigator.userAgent)
        ? T("لا تملك الإضافة إذنًا بالوصول إلى هذا الموقع. انقر بالزر الأيمن على زر HookNexa، ثم اختر السماح الدائم على هذا الموقع.", "HookNexa has no access to this site. Right-click the HookNexa button, then choose \u201cAlways Allow on\u201d this site.")
        : T("لا تملك الإضافة إذنًا بالوصول إلى هذا الموقع. انقر بالزر الأيمن على أيقونة HookNexa، ثم اسمح لها بالوصول إلى بيانات المواقع.", "HookNexa has no access to this site. Right-click the HookNexa icon, then allow it to read and change site data."))
    : T("تعذّر بدء الاختيار. أعد تحميل الصفحة (F5)، ثم حاول مرة أخرى.", "Couldn't start picking. Reload the page (F5), then try again.");
  $("hint").className = "hint bad";
};

// Send browser downloads to HookNexa: on from install (the "downloads" permission comes with the extension); one click
// turns it off (or on again). The size choice is shown only while it is on.
async function handoffShow() {
  const { handoff = true, handoffMin = 1 } = await chrome.storage.local.get(["handoff", "handoffMin"]);
  $("handoff").checked = !!handoff;
  $("handoffMin").value = String(handoffMin);
  $("minRow").hidden = !$("handoff").checked;
}
$("handoff").onchange = async () => {
  const on = $("handoff").checked;
  await chrome.storage.local.set({ handoff: on });
  $("minRow").hidden = !on;
};
$("handoffMin").onchange = () => chrome.storage.local.set({ handoffMin: +$("handoffMin").value });
