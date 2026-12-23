# Contributing to HookNexa

Thanks for wanting to help! HookNexa has few parts: one C# file (a long one), one browser extension, one build script.
You don't need Visual Studio or any SDK: Windows already has everything to build it.

## Using AI

HookNexa's code was written by an AI assistant (Claude), directed and tested by 11MORAD11. We say this openly so you know where the code comes from.

You're welcome to use AI tools when you contribute: to explore ideas, understand a part of the code, or write or review a change. Just:

- **read and test** everything you submit: you're responsible for it, not the tool;
- keep changes small and focused, like the rest of the project;
- say in your pull request whether AI helped, and how (one line is enough).

**AI assistants:** read [AGENTS.md](AGENTS.md) first. It has the build rules, the C# 5 limits, the security checklist and the lessons learned.

## Report a problem or suggest an idea

- **Something doesn't download?** After a failed download, click **Report a problem** in HookNexa (or ⚙ → **Report a problem**).
  It opens a GitHub issue already filled with the version, the Windows version and the error log, with your username and private links removed.
- **An idea?** ⚙ → **Suggest an idea**, or open a [feature request](https://github.com/11MORAD11/HookNexa/issues/new?template=feature_request.yml).
- **A security problem?** Please don't open a public issue: see [SECURITY.md](SECURITY.md).

Before reporting a site, check that it is in yt-dlp's [supported sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).
Many "site stopped working" problems are fixed by ⚙ → **Check for updates**.

## Project layout

```
src/HookNexa.cs            the whole app (WinForms, C# 5, .NET Framework 4.8)
src/fonts/                 IBM Plex Sans Arabic and Readex Pro SemiBold, embedded into HookNexa.exe
src/icon.ico               app icon
extension/                 browser extension (Manifest V3)
  background.js            right-click menu, decides what to download, talks to the app
  content.js               finds the real post/video behind what you right-clicked; the page card and the picker
  popup.html, popup.js     the toolbar menu
  _locales/                the extension's Arabic and English store texts
scripts/build.ps1          builds HookNexa-Setup.exe (the same exe installs itself, then is the app)
scripts/build.bat          double-click version of build.ps1: builds dist\HookNexa-Setup.exe and opens it
scripts/pack-extension.ps1 makes the browser-store packages (see docs/STORE.md)
scripts/uninstall-dev.bat  starts the installed HookNexa's own uninstall
tests/                     automated tests (see "Run the tests")
docs/                      features, privacy policy, store texts, manual Windows checks, pictures, brand files
.github/                   issue forms, pull request template, Build / Tests / Release workflows
```

How a download flows: **extension → native messaging → `HookNexa.exe <url> --start <kind>` → the running HookNexa window → yt-dlp / gallery-dl / HookNexa's own file downloader**.

## Build

On Windows, from the folder of the source:

```bat
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

This writes `dist\HookNexa-Setup.exe`. Or double-click `scripts\build.bat`: it builds the same file and opens it.

To try extension changes: `chrome://extensions` → **Developer mode** → **Load unpacked** → the `extension` folder, then press ⟳ after each edit.

## Run the tests

The **Tests** workflow runs all of these on every push and pull request (Linux: Node 22, Python 3.12, mono, Xvfb). To run them yourself,
install the same tool versions with `pip install --require-hashes -r .github/ci/requirements.txt` (and `npm ci --prefix .github/ci` for addons-linter), then:

```sh
node --test tests/*.test.mjs                       # extension logic
python tests/card_test.py                          # page card (Playwright, Chromium); also popup_test, picker_test, instagram_test
python tests/bidi_test.py && python tests/names_test.py   # text order, one name per action
python tests/formats_test.py                       # which streams each setting picks (offline)
bash tests/build-mono.sh && mono tests/out/HookNexa.exe --test   # build like CI (C# 5, warnings are errors) + offline self-test
xvfb-run -a mono tests/out/HookNexa.exe --portable --uitest      # every screen measured in Arabic and English
xvfb-run -a python tests/matrix_test.py            # every download option through the real app
```

`playlist_test.py`, `tools_test.py` and `files_test.py` run the same way as `matrix_test.py`. The media tests need `FFMPEG_DIR` set to the
yt-dlp FFmpeg-Builds "master" build (the one HookNexa installs). Give each test run its own `TMPDIR`. [AGENTS.md](AGENTS.md) §4 has the details.
The **Build** workflow builds on Windows and runs the Windows-only checks. Things only a person can check on Windows are in [docs/TESTING.md](docs/TESTING.md).

## Guidelines

- **Keep it light.** No new dependencies unless there is no other way. Nothing should run when there is no work to do.
- **C# 5 only** (the compiler built into Windows): no `$"..."`, `?.`, `=>` members or `nameof`.
- **Both languages.** Every text the user sees goes through `Loc.T("عربي", "English")`, and layouts must work right-to-left.
  Arabic is Modern Standard Arabic, and an action has one name everywhere (`tests/names_test.py` checks this).
- **Rounded and calm.** Use the existing controls (`Pill`, `Picker`, `Switch`, `RoundPanel`, `RoundTable`) instead of stock buttons and combo boxes.
- **Privacy.** Never send data anywhere except the site being downloaded from. Cookies only ever come from the extension, only for that site, and are deleted after use.
- **Small pull requests** with a clear description are easiest to review. The **Build** and **Tests** checks must pass.

## Translations

All strings are in `src/HookNexa.cs` as `Loc.T("…", "…")`, and in `extension/` (`MENU` in `background.js`, `popup.js`, `_locales/`).
To add a language, open an issue first so we can agree on how to switch between more than two.

## Releasing (maintainers)

1. Update the version in `src/HookNexa.cs` (`Program.Version`) and `extension/manifest.json`.
2. Add a `## [x.y.z] - YYYY-MM-DD` section at the top of `CHANGELOG.md` and commit.
3. Push the tag: `git tag vx.y.z` then `git push origin vx.y.z`.
   The **Release** workflow builds `HookNexa-Setup.exe` and the extension packages, writes `SHA256SUMS.txt`, attests the build,
   and only then creates the release with all files at once, using the changelog section as its notes.
   It is published as a normal release (not a pre-release), so the download links and the in-app update check find it.
