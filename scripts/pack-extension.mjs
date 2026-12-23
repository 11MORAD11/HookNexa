// The browser packages of the extension, made from the one extension/ folder:
//   node scripts/pack-extension.mjs [outDir]   ->  outDir/chromium/  (Microsoft Edge Add-ons / Chrome Web Store)
//                                                  outDir/firefox/   (addons.mozilla.org, signed as self-distributed)
// scripts/pack-extension.ps1 zips the two folders; tests/pack.test.mjs checks them (and runs Mozilla's web-ext lint).
// The unpacked copy HookNexa's setup writes for Chrome, Brave, Opera, Vivaldi is extension/ itself (its "key" fixes its id).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

// The id HookNexa's setup names in Firefox's native-messaging host file (Setup.FirefoxId in src/HookNexa.cs).
export const FIREFOX_ID = "hooknexa@11morad11.github.io";
// Firefox 140: the first with data_collection_permissions, which AMO requires of new add-ons (and the ESR line since
// mid-2025). Everything else used is older: chrome.* promises in MV3 (106), storage.session (115), scripting (102).
export const FIREFOX_MIN = "140.0";
// Firefox asks this file for new versions of the self-distributed add-on. It lives in one fixed (pre-)release,
// "firefox-updates", which the release workflow rewrites with every signed release; it never points at
// releases/latest, so a release made without the add-on can't leave Firefox users without updates.
const UPDATES = "https://github.com/11MORAD11/HookNexa/releases/download/firefox-updates/updates.json";

export function manifestFor(base, target) {
  const m = JSON.parse(JSON.stringify(base));
  delete m.key;   // the stores (and Mozilla) give the extension its own id; the key is only for the unpacked copy
  delete m.version_name;
  if (target === "chromium") return m;
  if (target !== "firefox") throw new Error("unknown target: " + target);
  delete m.minimum_chrome_version;   // Chromium's key; Firefox has strict_min_version
  m.background = { scripts: ["background.js"] };   // Firefox runs the background as an event page, not a service worker
  m.browser_specific_settings = {
    gecko: {
      id: FIREFOX_ID,
      strict_min_version: FIREFOX_MIN,
      update_url: UPDATES,
      // HookNexa sends nothing anywhere: links go only to the HookNexa app on this PC
      data_collection_permissions: { required: ["none"] },
    },
  };
  return m;
}

// Mozilla's web-ext for the tests: the version pinned in .github/ci/package-lock.json (installed with npm ci), run as
// `node web-ext.js` - Node 22 won't spawn the .cmd shim on Windows without a shell (CVE-2024-27980) - else, off Windows,
// one already on PATH. Never fetched at test time (an unpinned download would run another version, install scripts included).
// Returns { cmd, args }.
export function webExtCommand(root, exists, onPath, platform = process.platform) {
  const js = path.join(root, ".github", "ci", "node_modules", "web-ext", "bin", "web-ext.js");
  if (exists(js)) return { cmd: process.execPath, args: [js] };
  if (platform !== "win32" && onPath()) return { cmd: "web-ext", args: [] };
  throw new Error("web-ext not found: run  npm ci --prefix .github/ci --ignore-scripts --no-audit --no-fund  (the pinned CI tools) first");
}

// Copies the extension folder to outDir/<target> with that browser's manifest. Returns the folder.
export function pack(srcDir, outDir, target) {
  const dir = path.join(outDir, target);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.cpSync(srcDir, dir, { recursive: true });
  for (const f of ["LICENSE", "THIRD_PARTY_NOTICES.md"]) fs.copyFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "..", f), path.join(dir, f));
  const base = JSON.parse(fs.readFileSync(path.join(srcDir, "manifest.json"), "utf8"));
  fs.writeFileSync(path.join(dir, "manifest.json"), JSON.stringify(manifestFor(base, target), null, 2) + "\n");
  return dir;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
  const out = path.resolve(process.argv[2] || path.join(root, "dist", "pack"));
  for (const t of ["chromium", "firefox"]) console.log("Made " + pack(path.join(root, "extension"), out, t));
}
