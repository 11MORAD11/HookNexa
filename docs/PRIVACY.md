# HookNexa privacy policy

_Last updated: December 2026_ · [العربية](PRIVACY.ar.md)

HookNexa is a Windows app with a browser extension. Everything it does happens on your computer.

## What the extension does with your data

- **The link or file you choose to download.** When you pick **HookNexa** in the right-click menu (or the toolbar menu), the extension passes that address
  (and the address of the page it came from) to the HookNexa app on your computer through the browser's native messaging.
  Nothing is sent to us or to anyone else.
- **Cookies only when a site needs your account.** Every link goes to HookNexa with no cookies, on every site
  (Instagram and Facebook included). Only when the download engine reports that the site needs your account (a private or
  members-only post, a sign-in page, an age check) does the app ask the extension, and the extension hands over the cookies
  your browser has **for that one site only**: the same site as the download, never another one (in Firefox, from the tab's
  container). Only a download started from the browser can get them, and only for that download's own site. YouTube's
  "confirm you're not a bot" check never uses your account by itself: HookNexa offers one button, **Use my YouTube sign-in for
  this download**, and asks the extension only if you click it. HookNexa writes the cookies to a temporary file with a random name
  (`hooknexa_ck_<random>.txt`) in its own private folder, `%LOCALAPPDATA%\HookNexa\private`, which only your Windows account can
  open. It uses them for that one link only: never for another link you paste or that waits in the queue. The file is deleted as
  soon as that download is done or cancelled, when you start a different link, or when HookNexa exits (after a failure it
  stays until then, so **Retry** still works); a left-over file older than 12 hours is removed the next time HookNexa starts.
- **Send browser downloads to HookNexa (on from the start; one click in the extension's menu turns it off).** The browser shows
  the "downloads" permission when you add the extension. A file the browser starts downloading (from 1 MB, or the size you chose)
  is paused and handed to the HookNexa app: its link, the page it came from, the file name and the folder the browser chose for it, its size if the browser knows it, and
  your browser's own name and version (its User-Agent), so the server is asked the same way the browser asked. That browser name
  is used for that one file only. If the server refuses without your account,
  HookNexa asks for the cookies of **that file's site only**; it keeps them in memory, deletes the temporary file at once, drops
  them when the file is saved or removed from the list, and never writes them to `files.json`. HookNexa never continues a
  handed-over file after it restarts: if HookNexa closed before saving it, the browser takes the download back, so at the next
  start its row reads "returned to the browser; continue it there.", its unfinished pieces are deleted, and it has no **Retry**.
  `files.json` notes only that the file came from the browser; your browser's name (User-Agent) and the size it expected are never
  written there. Web pages, private windows, files a page makes itself, files
  that come from a form you sent, anything the browser warns about, and every type Chromium itself treats as dangerous on
  Windows (programs, installers, shortcuts and scripts, for example `.exe`, `.msi`, `.bat`, `.ps1`, `.py`, `.lnk`) always stay in
  the browser, and so do shell, AutoHotkey and AutoIt scripts and other types that can carry a program: disk images,
  macro-enabled Office files, OneNote and help files, remote-desktop files, Access databases, cabinets (`.cab`) and certificates
  (the whole list: [scripts/risky-types.txt](../scripts/risky-types.txt)).
  HookNexa checks the same list itself, by the file's final name, its type and its content, and leaves to the browser any file
  that turns out to be one of them. To know which downloads came from a form, the extension remembers the
  addresses of the last 50 page requests that were not plain GETs (form submissions, POST) in the browser's memory only; they are never sent or saved.
  The browser's paused copy is removed only after HookNexa has saved the whole file: exactly the size the browser expected, or,
  when the size was unknown, a non-empty file of the same type, or when you press **Cancel** for that file (on the page card or in
  HookNexa): then the browser's copy is cancelled too, and if the browser refuses, the card says the browser may still finish it.
  Closing the card with ✕ only hides it. Until a handed-over download ends, the extension keeps three things in the browser's own
  extension storage (its own number for that download, the browser's number for it, and the time the browser started it), with no
  link, so that it can still find that download and finish this after the browser or the extension restarts.
  If HookNexa fails, loses the download or stops answering, the browser simply continues its own copy (so a **Cancel** pressed
  after HookNexa lost touch with the extension stops only HookNexa's copy). When the switch is off, the extension doesn't touch your downloads.
- **A picture that exists only inside the page.** Some sites (for example WhatsApp Web stickers) keep a picture only in
  the page's memory, with no address to download from. When you choose to download one, the extension reads that one
  picture and hands its bytes to the HookNexa app on your computer. Nothing else on the page is read.
- **The page script.** On every page a small script only notes your own right-click (what and where), so HookNexa knows
  what you clicked. The full page script (what finds the real post, the progress card and the picker) runs from the start on
  a few feed sites (Instagram, X, Reddit, TikTok, YouTube, Pinterest, Facebook, Threads) and is put into other pages only
  when you use HookNexa there.
- **Pick from the page.** While you pick, the page script only looks at what is under the pointer; nothing is sent
  anywhere until you click something.
- **Media the page plays.** To download videos from sites that have no link to copy, the extension notes the addresses
  of video and audio files a tab loads. This list stays in the browser's memory, is cleared when you leave the page, and
  is only used when you choose to download.

## What HookNexa does not do

- No accounts, no analytics, no tracking, no ads.
- No servers of ours: HookNexa talks only to the site you download from, to GitHub to fetch its download engines
  (yt-dlp, gallery-dl, FFmpeg, Deno; the exact versions pinned in its source) and to check for a new version. Merging PDFs needs one more engine, qpdf (14 MB, also
  from GitHub and pinned): it is downloaded only when you click **Get the PDF tool** on the **Merge** page.
- The Firefox add-on: Setup asks GitHub once whether this version's release has the Firefox add-on when
  Firefox is your default browser or the one you pick there. Each time you ask for the add-on in Firefox - at the end of
  Setup, with the extension button in Settings, with "Add now" on the main window, or with "Ask in Firefox again" -
  HookNexa downloads it and `SHA256SUMS.txt` from that release. Firefox itself checks
  `github.com/11MORAD11/HookNexa/releases/download/firefox-updates/updates.json` for add-on updates, like any self-distributed
  add-on. To know whether the add-on is installed and on, HookNexa reads (never writes) Firefox's `profiles.ini` and each
  profile's `extensions.json`, as it reads the Chromium browsers' settings files (`Preferences` and `Secure Preferences`).
- What runs by itself: when HookNexa starts, it asks the GitHub API for the latest HookNexa version at most once a day, and it
  compares its engine files with the pinned versions (on your PC; it downloads from GitHub only a file that differs). The
  engines never update themselves; newer engines come with a newer HookNexa. None of these requests carries anything about you
  or what you download.
- Nothing stays running after you close the window, except a download you started (Settings: **Keep working when closed**) or, if you
  turned it on, **Stay in the system tray**, which keeps HookNexa next to the clock until you choose **Exit** from its icon. HookNexa never
  installs a service or a scheduled task.
- Nothing you download, and no browsing history, ever leaves your computer.
- **Large files (+).** The window asks each link's server for the file's name and size when you paste the link, before you press Download.
  That is one small request to that server, without cookies. It is filled in from the clipboard only with links to files.
- **The clipboard.** While **Paste a copied link by itself** is on in Settings (it is on unless you turn it off), HookNexa reads
  the clipboard's text when its window opens without a link and each time you switch to the window, and fills in any link it finds,
  so you don't have to paste it. Only the links are used, and nothing is sent anywhere. Whatever the switch, it also reads the
  clipboard's links when you use something made for a copied link: the **Paste** button, File Explorer's **HookNexa: Download
  the copied link here**, and the tray icon's menu (each time it opens, to know whether **Download the copied link** has a link to take).

## Stored on your computer

Settings, a local log and a list of unfinished downloads (`jobs.json`: an id, the link, the page it came from, the kind of download
(video, audio…), the download folder, whether it is a playlist, the chosen part of the video, the time, the number its page card knows it by, and which running HookNexa has it (its process number and start time) — no cookies), the list of
file downloads (`files.json`: an id, the link, the page it came from, the folder, the suggested name, the file name and where it
was saved, the size, the time it was last active (set when it is added, when its download first connects, and whenever a run of it stops or ends), the state, the last error message (it can name the site), whether it continues at the
next start, whether it needed your sign-in (the cookies themselves are never written), whether the browser handed it over, and which running HookNexa has it, as above), the files the last 30 downloads saved (`done.json`: where each file is, so a page card's
**Open file** opens its own download)
in `%APPDATA%\HookNexa`, and the app in `%LOCALAPPDATA%\HookNexa`. Unfinished pieces of a download stay in a hidden
`.hooknexa-temp` folder inside your download folder until the download finishes, you delete it, or 7 days pass. For an ordinary file,
that folder also holds the file's full link and how far the download got, so that it can continue; the link may contain an access
code. If your download folder is shared or synced (OneDrive, for example), this goes with it. While yt-dlp downloads a video or its audio, the link is also in
a small file in your temp folder (`hooknexa_<random>.txt`), deleted when yt-dlp ends; one left by a crash is deleted when you uninstall.
Also in `%APPDATA%\HookNexa`:

- **One small progress file per browser download handed over** (`handoff\<number>.json`): what that download's page card shows
  (its state, the file name, the bytes on disk, the percentage, the speed, the time left, the folder and, when it is
  done, where it was saved), and which running HookNexa wrote it (its process number and start time, never passed to the browser).
  While HookNexa asks the extension for your sign-in (at most 20 seconds), the file holds the download's **link** instead, which
  can contain an access code of that site; the next state replaces it. HookNexa's bridge to the browser reads the file for that
  one download, and HookNexa itself looks through these files when it starts. A file is deleted 2 minutes after its download
  ends; one HookNexa left behind when it closed is deleted at a later start once it is a day old.
- **The progress of the latest other download** (`progress.json`): what the page card shows for a video, a picture or a file you
  sent from the page's menu or started in the window: its state, percentage, bytes on disk (a file), speed and time left, its title or file name, the
  folder, where it was saved, how many downloads wait, the interface language, and which running HookNexa wrote it (never passed to the browser). As above, it holds that download's **link**
  while HookNexa asks for your sign-in. There is only one: the next download replaces it; the last one stays until you uninstall.

- **The engines' caches** (`cache\`): what yt-dlp, gallery-dl and Deno keep between runs to work faster, for example a site's
  player code or a session the site handed gallery-dl. They stay on your PC and are removed with the rest when you uninstall.
- **A short log of the page card's buttons** (`host.log`), written by HookNexa's browser bridge (the native host) when you press
  one of them (Pause, Cancel, Undo, Resume or Continue, Open file, Show in folder or Open folder, Open HookNexa; the toolbar menu's Open HookNexa too): the time,
  the button's name (any other request is written as `other`) and whether it worked. Nothing else: no links, no file names, no
  cookies. At 256 KB it is renamed `host.log.old` (replacing the older copy) and a new one starts, so at most two such files exist.

**Each saved file says where it came from.** Like a browser, HookNexa marks every file it saves as coming from the internet
(the Mark of the Web), so Windows SmartScreen and Office's Protected View still check it. That mark, a small hidden part of the
file that Windows reads, holds the full address of the file and of the page it came from (when HookNexa knows it), exactly as you downloaded them
(including anything after `?` in the address; a user name or password written into the address is left out). It stays with the
file wherever you move it on an NTFS drive, and anyone who can open the file can read it. Windows' **Unblock** in the file's
Properties removes it.

To spot a switched-off extension, HookNexa reads (never changes) the extension's on/off state from your browser's settings file. To leave in the browser what you send to a folder of your own choice,
it also reads (never changes) the browser's download folder and whether it asks where to save each file: in `Preferences` for Chromium browsers,
in `prefs.js` for Firefox. It compares them and keeps nothing of it.
Setup writes what it did to the same local log (`hooknexa.log`), without your user name or folders.
Right after a download, HookNexa may note in that local log which program (for example Explorer) still had the new file open — program names only, and only on your PC. The log is only shared if you press
**Report a problem**, which opens a GitHub issue you can read and edit before sending. HookNexa first removes your user name, your
folders and file names, and what comes after the site's name in links: only the site, the kind of page (such as `/p/`) and the kind
of file (such as `.zip`) stay. A line of the log can still name something, such as a title or an account, so read the report before you send it. HookNexa adds a **HookNexa** entry to the right-click menu of video, audio, picture and document files (and of a folder's background) (for your Windows user only; it
can be switched off in Settings). If you turn on **Start with Windows** (shown while HookNexa stays in the system tray), HookNexa adds one value,
`HookNexa`, to `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` for your Windows user only: `"<path to HookNexa.exe>" --tray`, nothing else. While it runs, it only reads
(never changes) whether you switched that start off in Task Manager (Windows' `StartupApproved\Run` key), and removes the value when you turn either switch off.
Settings (`settings.ini`), `files.json`, `jobs.json`, `done.json` and `merge.json` are saved through a temporary copy next to them (`<name>.<process number>-<random id>.tmp`).
It is normally deleted right away; if a save fails, one copy may stay until a later save removes it (another HookNexa's copy is left alone for
2 minutes, as it may still be in use). Each save keeps the previous version as `<name>.bak`, so a crash or a power cut doesn't leave these files
empty. So a link you remove from the list can stay in the `.bak` until the next save replaces it; uninstalling deletes these copies too. Convert, Compress and Merge run entirely on your computer, and open only the files you give them (a document converted with Microsoft Office is opened by Office itself, which may load pictures the document links to).
While a merge runs, it works in a hidden folder beside the first file (`~hooknexa-<random id>`), and `merge.json` in `%APPDATA%\HookNexa` holds that
folder's path; both go when the merge ends, or at the next start (or when you uninstall) if HookNexa or the PC stopped half-way.
When HookNexa uses LibreOffice to convert a document, LibreOffice keeps its settings for HookNexa in `%TEMP%\hooknexa-libreoffice`, apart from your own.
For PDFs whose path is very long, a small file in your temp folder (`hooknexa-pdf-<random>`) holds their paths while the PDF tool reads
them. It is deleted at once; one left by a crash is deleted at a later start, or when you uninstall.

**Uninstalling** deletes `%APPDATA%\HookNexa` (settings, lists, logs, caches), the app in `%LOCALAPPDATA%\HookNexa` with its private
folder, the Run value, HookNexa's own entry in Windows' `StartupApproved\Run` key (nothing else there), HookNexa's own files and
folders in your temp folder (LibreOffice's settings for it among them), and the hidden unfinished pieces in every folder it downloaded to. The files you downloaded stay, with their Mark of the Web. The small helper that
removes the app folder after HookNexa has closed is a copy of `HookNexa.exe` in your temp folder
(`%TEMP%\HookNexa-uninstall-<random>`); it holds none of your data. When it has finished, it starts a hidden Command Prompt
(`cmd`) that waits about two seconds, deletes that folder, and tries once more a few seconds later if something still held it.
If the folder is still there, you may delete it yourself; a later HookNexa uninstall deletes it too, and so does HookNexa's next
start if you install it again (only a folder of that name that holds nothing but the helper). The last screen asks, optionally, why you removed it: a reason you pick opens a filled-in GitHub issue
(the reason and the HookNexa version, nothing else) in your browser, which you can read, then send or close. HookNexa itself sends nothing.

## Contact

Open an issue at <https://github.com/11MORAD11/HookNexa/issues>, or report a security problem privately as described in
[SECURITY.md](../SECURITY.md).
