# HookNexa: all features

[العربية](FEATURES.ar.md) · English · [Back to the README](../README.md)

## Download from the browser

- **Right-click → HookNexa → Download.** Right-click a video, photo, post or story in your browser (which ones: below).
  A picture is saved at the largest size the page offers (on X, Pinterest, Reddit and GIPHY, HookNexa asks for the original file), a video in the **Best quality** the site has
  (another one can be set in Settings), a post with all its photos and videos.
  In posts with several photos or videos, HookNexa takes the one under your pointer, even through invisible layers.
- **Browsers:** Chrome, which HookNexa was tried with. Edge, Brave, Opera, Opera GX, Vivaldi and Chromium should work the same way; that isn't confirmed yet. Firefox 140 or newer, not tried yet either, needs the add-on signed by Mozilla: Setup offers it when the release has it, and tells you when it doesn't. Setup doesn't offer other Chromium-based browsers or pre-release channels.
- **Adding the extension** (once, in Setup or Settings): in the Chromium-based ones a small guide shows four steps, each with
  its own Copy button. In Firefox, HookNexa opens the Mozilla-signed add-on of its own release and Firefox asks
  *"Add HookNexa?"*: click **Add**; Firefox keeps it updated. A Firefox older than 140 is told to update first; Firefox from
  the Microsoft Store isn't supported; a release without the Firefox add-on says so.
- **The same submenu** has **Audio only**, **Part of the video…** (from–to), **Animated GIF…** and **Pick from the page…**.
- **Pick from the page** (toolbar menu or Alt+Shift+S): the pointer becomes a picker, also inside embedded players. Click a video, picture or audio;
  for a video HookNexa asks: video, audio only or GIF, then all of it or a part.
- **Stories:** right-click the story itself. No link needed.
- **Stickers that move:** animated stickers and GIFs (GIPHY, WhatsApp Web…) are saved as GIFs that play everywhere, not as still pictures
  (Settings: **Save animated images as GIF**). Pictures that exist only inside a page can be saved too.
- **Players with no link:** when a page plays a video or audio file in its own player, HookNexa still catches it.
- **A card on the page** shows the real progress, with **Pause**, Cancel (and **Undo** for videos, audio, pictures and posts), then **Open file** and **Show in folder**.
  Close the tab and you get a Windows notification when the download is done.
- **The toolbar menu** saves what the tab shows: **Download this video** or **Download audio only**.

## A whole playlist

On a playlist, a channel, or a video inside a playlist, click **Whole playlist (24)** in HookNexa (the number is the list's size),
or **Download the whole playlist** in the toolbar menu. To take only the video you are on, click **Download video** in HookNexa, or **This video only** in the toolbar menu.

- The items go into one folder named after the list, numbered in its order.
- What is already on disk is skipped, also when you start the list again later.
- A failed item doesn't stop the rest. The end says how many were saved, already there and failed, and why.
- A list of more than 50 items asks first, with its count.

## Large files (+)

Click **+** beside the link field and paste your links, one per line: direct links, or public share links from Google Drive and Dropbox.

- Each file shows its name, its size, and whether it can continue after a cut. A link that is only a page, or a file that is gone, says so before the download starts.
- HookNexa counts what the files need and what the disk has. When it isn't enough, or a FAT32 drive can't hold a file over 4 GB, you know it at the start.
- One part of a split archive (`.part1.rar`, `.7z.001`, `.z01`) is enough: **add the other parts** finds the rest.
- **When all downloads are done:** nothing, sleep, or shut down. A window counts down from 60 seconds first, with **Keep it on**.
- While something downloads, the PC doesn't go to sleep by itself. The screen may still turn off.

## Ordinary files

- A link to an installer, an archive, a disc image or a PDF gets one **Download file** button instead of **Download video** and **Download audio**.
  When the link doesn't say what it is, HookNexa asks the server.
- The file comes down over several connections at once. Its row shows the parts filling in, the speed and the time left.
- **Pause** and **Continue** work, also after HookNexa or the PC was closed (except a file the browser handed over: see below). Before continuing,
  HookNexa checks with the server that the file hasn't changed; if it has, it starts again rather than mix two versions.
- A file is never saved over another one: `name (2).zip`.
- You can set a speed limit at the top of **File downloads** (**Speed:**). **Clear finished** removes the rows that are done.

## Browser downloads go to HookNexa

On from the start. In the extension's toolbar menu, **Send browser downloads to HookNexa** turns it off with one click,
and **Only files of at least:** sets the size: 1 MB (the default), 10 MB, 50 MB or **Any size**.

- Files the browser starts open in HookNexa: their link, the page they came from, the file name, and the browser's own name
  (its User-Agent, used for that file only). If the server refuses without your account, HookNexa asks the extension for that site's cookies only.
- Every type Chromium itself treats as dangerous on Windows (programs, installers, shortcuts and scripts, for example `.exe`, `.msi`, `.bat`, `.ps1`, `.py`, `.lnk`)
  always stays in the browser, so its own safety checks still run; so do shell, AutoHotkey and AutoIt scripts, disk images, macro-enabled Office files,
  OneNote and help files, remote-desktop files, Access databases, cabinets (`.cab`) and certificates (the whole list: [scripts/risky-types.txt](../scripts/risky-types.txt)).
  HookNexa checks the file's final name, type and content again and leaves any such file to the browser.
- The browser's own copy waits, paused, until HookNexa has saved the whole file (the size the browser expected, or a non-empty file of the same type
  when the size is unknown); only then is it removed, also when you closed the card with ✕ (that only hides it). If HookNexa fails or stops answering, the browser continues its own copy by itself.
- **Cancel** on a handed-over file (on the page card or in HookNexa) stops the browser's copy too and removes it from the browser's list.
  If the browser refuses, the card says "Cancelled here; your browser may still finish its own copy". If HookNexa had already lost touch
  with the extension, the browser has taken the download back and continues it.
- If HookNexa closes before saving a handed-over file, the browser takes it back. At the next start its row in **File downloads** reads
  "returned to the browser; continue it there.", with no **Retry**; its unfinished pieces are deleted.
- A file you send to a folder of your own choice (**Save link as…**, or a browser that asks where to save each file) stays in the browser and lands there.
  HookNexa takes only what goes to the browser's usual download folder; when it can't tell, the browser keeps the download.
- Web pages, private windows, files a page makes itself, files from a form you sent and anything the browser warns about stay in the browser.
- A file of unknown size goes to HookNexa only when it is an archive (or an `.apk`), a video or an audio file, or when you chose **Any size**.
- Archives are handed over like other files: HookNexa marks them with the Mark of the Web and refuses one whose content is really a program or a disk image,
  but the browser's own checks for archives (Safe Browsing's archive scan, an administrator's download rules) never see them.

## Video and audio settings (⚙)

<img src="shots/en-quality.png" width="300" alt="Which quality do you want? Each quality of the video with its size">

- **Ask for the quality first** (on unless you turn it off): **Download video** in the app reads the link, then shows every quality the site has for that video, from the best to the
  lowest, with the size of each when the site tells it. The arrow keys choose, Enter downloads. "Don't ask again" keeps the one you chose. For a playlist it asks once.
  Downloads from the browser don't ask: they take the quality set here. A quality that some older phones and TVs can't play (above 1080p, usually) says so.
- **Video:** **Best quality** or a fixed height (2160p (4K) down to 144p); MP4, MKV, WebM, MOV or AVI.
  MP4 prefers H.264 and AAC at the same resolution, so it plays on phones, TVs and editors.
- **Smaller files: AV1 (newer devices):** videos come as AV1, and the **Download video** button then shows "AV1". **No sound**, next to it, saves the video without sound.
- **Audio:** the original as the site has it (AAC in an `.m4a` when there is one, because it plays everywhere), or MP3, M4A, OPUS, WAV, FLAC, AAC or OGG, each a real file of that type.
- **Subtitles** (off unless you turn them on): the video's own language, Arabic, English or one of 20 others, inside the video (AVI gets a separate `.srt`). On YouTube HookNexa takes the best it finds: subtitles written by people, then the captions of a dubbed track, then one machine translation. When YouTube refuses them, the video is saved without them and HookNexa says so.
- **Downloads at once:** 1 to 3 (default 2), videos and files together. Video and audio jobs still run one at a time.
- Files go to your **Downloads** folder (the one Windows uses, also after you move it to another drive). You can choose another folder.

## Convert

Drop files on the **Convert** page, click to choose them, or right-click a file in File Explorer → **HookNexa** → **Convert**.
The original is never changed: the result is a new file next to it.

| From | To |
|---|---|
| Video | MP4, MKV, WebM, MOV, AVI, GIF, or audio (MP3, M4A…) |
| Audio | MP3, M4A, OPUS, OGG, FLAC, WAV, AAC, or an MP4 with its cover or a moving sound wave |
| Pictures | JPG, PNG, WebP, BMP, TIFF; animated GIF/WebP to video and back |
| Several pictures | **PDF · one file with all the pictures** (a TIFF gives all its pages) |
| Word, Excel, PowerPoint | PDF (needs Microsoft Office, or the free LibreOffice) |
| PDF | Word document (needs Microsoft Word) |

## Compress

Drop files on the **Compress** page, or right-click a file in File Explorer → **HookNexa** → **Compress**.
The result is a new file next to the original. It is kept only if it is clearly smaller; if not, HookNexa says why.

| | Same quality (recommended) | As small as possible | Up to 25 MB / Up to 10 MB |
|---|---|---|---|
| Video | AV1 that looks the same (about half the size of H.264) | AV1, 720p at most | H.264 in two passes: fits the size and plays everywhere |
| Audio | WAV → FLAC (no loss); big MP3/AAC → a sensible rate | MP3 / AAC / Opus at a modest rate | MP3 at the rate that fits |
| Pictures | JPG: lighter, date taken kept; screenshots: palette PNG, every pixel the same | 2048 px at most, lighter | smaller until it fits |
| Word, Excel, PowerPoint | the pictures inside, made lighter; text and layout untouched | lighter still | |

AV1 is a very efficient modern format, but old phones and TVs may not play it. For those, choose **Up to 25 MB** or **Up to 10 MB** (H.264).

## Merge

Several files become one, in the order you choose: videos into one video, audio files into one audio file, PDFs and pictures into one PDF.
Drop the files on the **Merge** page, click to choose them, or select up to 15 files in File Explorer, right-click → **HookNexa** → **Merge…**.

- **Order:** files come in the order of their names (part 2 before part 10). Drag a row, use its arrows, or press **Ctrl** with the arrow keys; **Delete** or ✕ removes one, and **Remove them** takes out everything that can't be merged. **Add files**, **Sort by name** and **Clear list** are above the list.
- **Before you start** you see each file's length or page count, the total, and whether it will be **quick** or **slow**, with the reason, and what won't be carried over to the new file.
- The originals are never changed. The result is a new file beside the first one: `Trip (merged).mp4`, never over another file. **Cancel** stops at once and leaves nothing behind.

| | Quick | Slow |
|---|---|---|
| Videos | When they match (same camera or app, same settings), the picture is copied without any loss; only the audio is re-encoded, so it stays with the picture to the end of a long list | Otherwise they are re-encoded to one MP4 (H.264 and AAC) that plays everywhere |
| Audio | Matching MP3 or M4A files are copied; WAV and FLAC lose nothing (24-bit, 32-bit and float too) | Different kinds become one MP3 |
| PDFs and pictures | Pages are copied as they are, never redrawn. Links, forms and attached files keep working, hidden layers stay hidden, and each file gets a bookmark with its own bookmarks under it. A TIFF gives all its pages | |

- **Videos that differ:** the result takes the shape that most of the playing time has, at its largest size, and the highest frame rate (up to 60). No picture is stretched: black bars fill the rest. A video without audio stays silent in its place. HDR becomes standard colour when the videos don't match.
- **The PDF tool:** the first time you merge PDFs, HookNexa asks to download [qpdf](https://github.com/qpdf/qpdf) (free, open source, 14 MB, from GitHub, checked against a pinned SHA-256). Until then the button says **Get the PDF tool**.
- **Not merged:** a video with a PDF (each kind on its own), PDFs that need a password or whose author doesn't allow it, and files that can't be opened or were cut short; HookNexa names the file and the reason. A file with only a damaged spot is merged, and HookNexa names it at the end. Word, Excel and PowerPoint files become PDFs first, on the **Convert** page.
- **Good to know:** copied MP3 or M4A files keep each file's own few hundredths of a second of silence between them. Subtitles, extra audio tracks, chapters and cover pictures are left out, and surround audio becomes stereo when the files differ in it, are WebM videos or become an MP3. A digital signature, or the tags for screen readers in a PDF, doesn't carry over. If a PDF's author forbids printing or copying, that then holds for the whole new file. A cut-short recording that doesn't store its own length (TS, OGG) can't be recognised: check its length in the list.

## File Explorer

- Right-click a file → **HookNexa** → **Convert** (the same formats as the Convert page), **Compress** (the same levels), **Merge…** (opens the page with the selected files), or **More options…**.
  On Windows 11 it is under **Show more options**.
- Right-click inside a folder → **HookNexa: Download the copied link here**.
- Settings: **HookNexa in File Explorer** turns both off.

## Reliable

- **Pause** stops a video, audio, picture or post download and keeps what is there; **Continue** goes on from that point, also after HookNexa or the PC
  was closed. What waits in the queue goes on meanwhile. Not for a part of a video, nor in the last moments while the file is being finished.
- **Cancel** on a video, audio, picture or post download gives you 5 seconds to **Undo**; an ordinary file (from **Download file**
  or handed over by the browser) is cancelled at once, with no Undo. Only that download's own pieces are deleted, never your files.
  Cancel stops only the download it belongs to: what waits in the queue goes on after those seconds.
- If the connection drops, HookNexa tries again by itself and continues where it stopped.
- If the PC turns off, HookNexa offers **Resume** next time. A download that needed your account is started again from the browser.
- When a site changes and downloads start failing, HookNexa says so and offers **Check for updates**, then tries once more.
  **Check for updates** (Settings) tells you when a newer HookNexa is out and puts back any engine file that is missing or isn't the pinned one.
  The engines never update themselves: each HookNexa release pins exact versions, and newer engines come with a newer HookNexa.
- Close the window during a download and HookNexa finishes it in the system tray (next to the clock), then tells you
  (Settings: **Keep working when closed**). Nothing runs in the background except a download you started, unless you turn on **Stay in the system tray**.

## Stays in the system tray (if you want)

- **Stay in the system tray** (Settings, off by default): closing the window leaves HookNexa next to the clock, so links from the browser open at once.
- Its icon: click it to open the window. Its tooltip says what is running. Right-click it for **Open HookNexa**, **Download the copied link**,
  **Pause all** or **Resume all** (file downloads), **Open the download folder**, **Settings**, **Cancel** (while a video downloads, or HookNexa converts, compresses or merges) and **Exit**.
- **Start with Windows** (off by default) shows in the same row while HookNexa stays, in an installed copy: HookNexa starts as its icon when you sign in
  and continues unfinished file downloads. It is one entry in your user's Startup apps (`"<path to HookNexa.exe>" --tray`); no service, no scheduled task,
  no administrator. Turning either switch off, or uninstalling, removes it. If you turn it off in Task Manager › Startup apps, Settings shows that.

## Safe by default

- Every file HookNexa saves is marked as coming from the internet, as the browser marks its downloads,
  so Windows SmartScreen and Office's Protected View still check it.
- Your browser's cookies are used only when the download engine reports that a site needs your account for a download from the browser,
  and then only that site's cookies. No link carries them from the start, on any site. YouTube's "not a bot" check uses them only after you click
  **Use my YouTube sign-in for this download**. YouTube may limit an account used this way, so try again later first if you can.
- HookNexa runs as your normal Windows user and refuses **Run as administrator**; its copies talk to each other over a
  channel that only your Windows account can open.
- **Paste a copied link by itself** (Settings, on by default): when the window opens or comes forward, HookNexa looks at the clipboard and fills in a link you copied.
  It takes only links from it, and nothing leaves your PC.

## Small and in your language

- The app is one file of about 2 MB. Setup downloads its engines (yt-dlp, gallery-dl, FFmpeg, Deno; about 200 MB) once,
  each checked against the exact version and SHA-256 sum written in HookNexa's source; at every start, an engine file that
  differs is replaced with the pinned one.
- If Setup can't finish, it says why: no way to GitHub, a proxy that asks for a sign-in, a file the antivirus removed (named), or a full disk.
  A download that breaks off is tried again and continued, also after **Try again**; **Report a problem** carries Setup's log, without your name or folders.
- Arabic and English, chosen in Setup and switchable in Settings (at first, Windows' own language decides), with a right-to-left layout in Arabic.
- Windows 10 and 11, 64-bit.
