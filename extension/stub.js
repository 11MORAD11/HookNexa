// HookNexa's small page script, on every page: it only notes the user's own right-click (what and where), so the full
// page script (content.js), put in by the extension when it is needed, knows what was clicked. Nothing else runs here.
(() => {
  if (window.__hooknexaStub) return;
  window.__hooknexaStub = true;
  document.addEventListener("contextmenu", (e) => {
    if (!e.isTrusted) return;   // only the user's own right-click
    window.__hooknexaLast = { target: e.target, point: [e.clientX, e.clientY], at: Date.now() };
  }, true);
})();
