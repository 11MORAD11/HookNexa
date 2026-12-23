// node --test tests/   — the per-browser extension packages made from the one extension/ folder (scripts/pack-extension.mjs)
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { manifestFor, pack, webExtCommand, FIREFOX_ID, FIREFOX_MIN } from "../scripts/pack-extension.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, "..");
const base = JSON.parse(fs.readFileSync(path.join(root, "extension", "manifest.json"), "utf8"));
const appSrc = fs.readFileSync(path.join(root, "src", "HookNexa.cs"), "utf8");

test("Firefox package: its own id (the one HookNexa's setup registers), an event page, Mozilla's signing fields", () => {
  const m = manifestFor(base, "firefox");
  const g = m.browser_specific_settings.gecko;
  assert.equal(g.id, FIREFOX_ID);
  assert.ok(appSrc.includes('FirefoxId = "' + FIREFOX_ID + '"'), "the app's FirefoxId and the package's id are the same");
  assert.equal(g.strict_min_version, FIREFOX_MIN);
  // 140: data_collection_permissions (required by AMO for new add-ons); chrome.* promises in MV3 need 106, storage.session 115
  assert.ok(parseFloat(FIREFOX_MIN) >= 140);
  assert.ok(appSrc.includes("public const int MinMajor = " + parseInt(FIREFOX_MIN, 10) + ";"), "the app says 'too old' below the same version");
  assert.deepEqual(g.data_collection_permissions, { required: ["none"] });
  // a fixed place the release workflow rewrites with every signed release: a later release without the add-on
  // (releases/latest then has no updates.json) never cuts Firefox users off from updates
  assert.equal(g.update_url, "https://github.com/11MORAD11/HookNexa/releases/download/firefox-updates/updates.json");
  assert.deepEqual(m.background, { scripts: ["background.js"] });   // Firefox has no service workers for extensions
  for (const k of ["key", "minimum_chrome_version", "version_name"]) assert.ok(!(k in m), k + " is a Chromium-only key");
  assert.ok(m.permissions.includes("nativeMessaging") && m.permissions.includes("downloads"));
});

test("Chromium store package: same extension without the unpacked key (the store gives its own id); the source manifest is untouched", () => {
  const before = JSON.stringify(base);
  const m = manifestFor(base, "chromium");
  assert.ok(!("key" in m) && !("browser_specific_settings" in m));
  assert.deepEqual(m.background, { service_worker: "background.js" });
  assert.equal(m.minimum_chrome_version, base.minimum_chrome_version);
  assert.equal(JSON.stringify(base), before);
  assert.throws(() => manifestFor(base, "safari"));
});

test("both packages hold every file their manifest names", () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "hooknexa-pack-"));
  try {
    for (const t of ["chromium", "firefox"]) {
      const dir = pack(path.join(root, "extension"), out, t);
      const m = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json"), "utf8"));
      const files = [...(m.background.scripts || [m.background.service_worker]), m.action.default_popup, ...Object.values(m.icons),
        ...m.content_scripts.flatMap((c) => c.js), ...m.web_accessible_resources.flatMap((w) => w.resources),
        "_locales/en/messages.json", "_locales/ar/messages.json", "popup.js"];
      for (const f of files) assert.ok(fs.existsSync(path.join(dir, f)), t + ": " + f);
    }
  } finally { fs.rmSync(out, { recursive: true, force: true }); }
});

test("web-ext comes from the pinned CI tools (.github/ci, npm ci) run by node itself (no .cmd, which Node won't spawn on Windows), else one on PATH (not on Windows); never downloaded", () => {
  const js = path.join(root, ".github", "ci", "node_modules", "web-ext", "bin", "web-ext.js");
  assert.deepEqual(webExtCommand(root, (p) => p === js, () => true), { cmd: process.execPath, args: [js] });
  assert.deepEqual(webExtCommand(root, () => false, () => true, "linux"), { cmd: "web-ext", args: [] });
  assert.throws(() => webExtCommand(root, () => false, () => true, "win32"), /npm ci --prefix \.github\/ci/);
  assert.throws(() => webExtCommand(root, () => false, () => false), /npm ci --prefix \.github\/ci/);
  assert.doesNotMatch(fs.readFileSync(fileURLToPath(import.meta.url), "utf8").replace(/doesNotMatch.*$/m, ""), /npx/);
});

// Mozilla's own checker (the one AMO runs before signing): no errors, and no warnings either except the ones listed with a reason.
function webExt(args) {
  const onPath = () => { try { execFileSync("web-ext", ["--version"], { stdio: "ignore" }); return true; } catch (e) { return false; } };
  const w = webExtCommand(root, fs.existsSync, onPath);   // throws, with what to run, when there is none
  try { return execFileSync(w.cmd, [...w.args, ...args], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], maxBuffer: 64 << 20 }); }
  catch (e) {   // lint exits non-zero when it finds errors and still prints its JSON; anything else is a failure to say plainly
    if (e.stdout && e.stdout.includes("{")) return e.stdout;
    throw new Error("web-ext didn't run (" + (e.code || e.status) + "): " + String(e.stderr || e.message).slice(0, 2000));
  }
}
test("web-ext lint: the Firefox package has no errors and no unexplained warnings", { timeout: 300000 }, () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "hooknexa-lint-"));
  try {
    const dir = pack(path.join(root, "extension"), out, "firefox");
    // --self-hosted: the add-on is signed "on your own" (unlisted), so its update_url is allowed - as in the release workflow
    const text = webExt(["lint", "--self-hosted", "--source-dir", dir, "--output", "json", "--no-config-discovery"]);
    const r = JSON.parse(text.slice(text.indexOf("{")));
    assert.deepEqual(r.errors.map((e) => e.code + ": " + e.message), []);
    // UNSAFE_VAR_ASSIGNMENT: content.js builds the card with innerHTML from its own constant templates (never page data;
    // AGENTS.md, Security checklist) - the linter cannot tell the two apart.
    // KEY_FIREFOX_ANDROID_UNSUPPORTED_BY_MIN_VERSION: data_collection_permissions came to Firefox for Android in 142; HookNexa
    // is a Windows app (Android has no native messaging), so the add-on is never meant for Android.
    const allowed = new Set(["UNSAFE_VAR_ASSIGNMENT", "KEY_FIREFOX_ANDROID_UNSUPPORTED_BY_MIN_VERSION"]);
    assert.deepEqual(r.warnings.filter((w) => !allowed.has(w.code)).map((w) => w.code + ": " + w.message + " " + (w.file || "")), []);
  } finally { fs.rmSync(out, { recursive: true, force: true }); }
});
