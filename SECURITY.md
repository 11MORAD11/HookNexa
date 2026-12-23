# Security Policy

## Reporting a vulnerability

Please **don't open a public issue** for security problems.
Report them privately here: **[Report a vulnerability](https://github.com/11MORAD11/HookNexa/security/advisories/new)**.

Include what you found, how to reproduce it and which version you used. You'll get an answer as soon as possible,
and credit in the release notes if you'd like.

## Check your download

Download HookNexa only from this repository's [Releases](https://github.com/11MORAD11/HookNexa/releases) — copies on other sites may have been changed.
Every release is built by GitHub Actions from the tagged code (see `.github/workflows/release.yml`). The build job has no
secrets and no write access. The Firefox package of every release, signed or not, is checked by Mozilla's linter in a job
without secrets, and a release whose package fails it is not published; Mozilla's signing
keys exist only in the signing job, which waits for a maintainer's approval. A separate job attests the files, and only the
publish job, which also waits for a maintainer's approval, creates the release. Every action the workflows use is pinned to a
commit, and the npm and Python tools to exact versions. Each release comes with:

- **`SHA256SUMS.txt`** — in PowerShell, `Get-FileHash .\HookNexa-Setup.exe -Algorithm SHA256` must show the same value as the line for `HookNexa-Setup.exe`.
- **Build provenance** — with the [GitHub CLI](https://cli.github.com): `gh attestation verify HookNexa-Setup.exe --repo 11MORAD11/HookNexa`
  proves the file was built by this repository's release workflow, from this code, and not changed since.
- **The Firefox add-on** (`hooknexa-firefox.xpi`, in releases that carry it) is signed by Mozilla. HookNexa checks it against
  `SHA256SUMS.txt` (complete, and the file the release lists) and that it carries Mozilla's signature files and HookNexa's
  add-on id; Firefox verifies Mozilla's signature itself before it installs anything. A broken add-on is fixed by a release with
  a higher version, never by pointing Firefox back to an older one.

## What HookNexa checks for you

- **Engines.** yt-dlp, gallery-dl, Deno and FFmpeg (Gyan's 9.1 shared build) are pinned in HookNexa's source to exact
  releases on GitHub and to the SHA-256 sum of the download and of every file installed from it. Setup downloads them over HTTPS
  and deletes anything that doesn't match (Setup then stops). At every start HookNexa compares the installed engine files with
  the pins and replaces any that differ. The engines never update themselves: newer versions come only with a newer HookNexa,
  whose pins are written by `scripts/pin-engines.py` (it checks yt-dlp's and qpdf's GPG-signed checksum lists before anything is pinned). qpdf, for merging PDFs, is pinned and checked the same way, but downloaded only when you ask for it on the Merge page.
- **gallery-dl's program is not signed.** It comes from the gallery-dl project's build repository
  ([gdl-org/builds](https://github.com/gdl-org/builds)), not from the author's own release. HookNexa accepts only the one file
  whose SHA-256 is written in its source. Before a version is pinned, `scripts/pin-engines.py` compares its contents with what
  their makers publish; nobody has read all of that code.
- **What a site sends is not trusted to be a video.** yt-dlp and gallery-dl don't start FFmpeg themselves: they start a copy of HookNexa in its
  place (`engine\guard\ffmpeg.exe` and `ffprobe.exe`), which starts the real one with limits. A downloaded file is read only as one
  of the media formats, so a list that calls itself a video opens nothing. A live stream, or one you take a part of, may list addresses, but never a file on your PC.
- **Files you download.** Every file HookNexa saves is marked as coming from the internet (the Mark of the Web, as browsers
  set it), so Windows SmartScreen and Office's Protected View still check it. HookNexa opens a downloaded file only if it is a
  video, an audio file or a picture; anything else is only shown in its folder.
- **Browser downloads.** No type that Chromium itself treats as dangerous on Windows is ever taken from the browser: programs,
  installers, shortcuts and scripts (for example `.exe`, `.msi`, `.bat`, `.ps1`, `.js`, `.vbs`, `.py`, `.pyw`, `.lnk`). Nor are
  shell, AutoHotkey and AutoIt scripts, or other types that can carry a program (disk images, macro-enabled Office files, OneNote
  and help files, remote-desktop files, Access databases, cabinets such as `.cab`, certificates): they stay with the browser and
  its own download checks. The whole list, with the Chromium revision it was taken from, is
  [scripts/risky-types.txt](scripts/risky-types.txt); the extension's list and the app's are generated from it, and the tests fail
  when either misses a type. The app checks a handed-over file again by its final name, its type and its content before saving
  it; a file that turns out to be one of these is left to the browser.
  Archives (`.zip`, `.7z`, `.rar`, `.apk` and the like) are handed over. HookNexa marks them with the Mark of the Web and refuses
  one whose content is really a program or a disk image, but the browser's own checks for archives (Safe Browsing's archive scan,
  an administrator's download rules) never see them.
  If HookNexa closes before a handed-over file is saved, the browser takes it back: HookNexa never continues it after a restart.
- **Other programs.** HookNexa's copies talk to each other over a named pipe that only your own Windows account can open.
  Through it HookNexa accepts only links that start with `http(s)://`, a download folder and the paths of files you chose to convert, compress or merge (both sent by its own File Explorer menu),
  and only the temporary cookie and picture files its own browser bridge wrote (random names in HookNexa's private folder,
  `%LOCALAPPDATA%\HookNexa\private`, which only your Windows account can open). Picture bytes from a page are checked: only PNG,
  JPG, GIF, WebP and AVIF are accepted, by their content, not by what the page calls them.
- **No administrator rights needed.** HookNexa installs for your account only. It refuses to start with **Run as administrator**;
  on a PC with UAC turned off, or in the built-in Administrator account, Windows starts every program with full rights, so
  HookNexa runs with them there too. Nothing HookNexa does asks Windows for administrator rights.
- Convert, Compress and Merge never change the original file: the result is always a new file next to it.
- **Files you open with HookNexa.** FFmpeg may read a file only as one of the media formats HookNexa offers, so a text that calls itself
  a video can't make it open other files, network shares or addresses. LibreOffice runs with a profile of HookNexa's own, set to follow
  no links in a document and to run none of its macros; Microsoft Office opens a document by its own rules, with macros off.

## Supported versions

Only the [latest release](https://github.com/11MORAD11/HookNexa/releases/latest) receives fixes.

## How HookNexa handles your data

- HookNexa has no servers, accounts or analytics. It talks only to the site you download from, to GitHub to fetch its pinned engines and check for a new version (at most once a day, when it starts).
- The browser extension can only talk to the HookNexa app on your PC, through the browser's native messaging. HookNexa registers
  its native host for the Chromium-based browsers (locked to the extension's ID) and for Firefox (locked to the add-on's ID);
  no other extension may use it.
- Cookies are used only when a site needs your account: every link goes without any, on every site. Only when the download engine reports that the site wants the account (for a download started from the browser) does the app ask the extension, which passes the cookies your browser already has **for that one site**, the download's own; YouTube's "not a bot" check uses them only after you click **Use my YouTube sign-in for this download**. They are written to a temporary file with a random name in HookNexa's private folder (`%LOCALAPPDATA%\HookNexa\private`, your Windows account only), used only for that one link, and deleted when that download is done or cancelled, when another link starts, or when HookNexa exits (leftovers older than 12 hours are removed at the next start). For a browser download handed to HookNexa, they are read into memory and the file is deleted at once.
- While **Paste a copied link by itself** is on in Settings (the default), HookNexa reads links from the clipboard when its window opens or comes forward, to fill them in; nothing is sent.
- To catch players with no link to copy, the extension notes the video/audio files a tab loads; that list stays in the browser's memory and is cleared when you leave the page.
- **Pictures that exist only inside a page** (for example a sticker on WhatsApp Web): when you choose to download one, the extension reads that one picture from the page and hands its bytes to HookNexa on your PC. Nothing else on the page is read.
- Convert, Compress and Merge work offline, on your PC only (merging PDFs needs one pinned engine more, downloaded once when you ask for it).
- HookNexa keeps a local log (`%APPDATA%\HookNexa\hooknexa.log`, about 1 MB) so a failed download can be reported later, and `host.log` in the same folder: a note of the page card's buttons (the time, the button's name, or `other`, and whether it worked; at 256 KB it becomes `host.log.old`, one older copy). They stay on your PC.
- Every saved file's Mark of the Web holds the full address of the file and of its page (see the [privacy policy](docs/PRIVACY.md#stored-on-your-computer)); anyone who can open the file can read it.
- **Report a problem** builds the GitHub issue in your browser; your Windows username, folders and file names, and everything in links but the site and the kind of page or file, are removed first (a line of the log can still name something, such as a title, so read it), and nothing is sent until you send it yourself on GitHub.
