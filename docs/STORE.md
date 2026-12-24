# Publishing the extension to the browser stores

Packages: run `scripts\pack-extension.ps1` (or take them from a GitHub Release):
`dist\hooknexa-extension-chromium.zip` (Edge, Chrome) and `dist\hooknexa-extension-firefox.zip` (Firefox).

After a store gives the extension its id, add that id to `Setup.StoreIds` in `src/HookNexa.cs` and release HookNexa again,
so the store version can talk to the app.

| Store | Account | Notes |
|---|---|---|
| Microsoft Edge Add-ons | free — partner.microsoft.com | Start here, once HookNexa has been tried in Edge (then drop the "isn't confirmed yet" line below in both languages). |
| Firefox Add-ons (AMO) | free — addons.mozilla.org | "On your own" (unlisted) only: the release workflow has it signed and attaches the file. The package carries `update_url` (Firefox updates it from `firefox-updates/updates.json`), which AMO doesn't accept for a listed add-on, and a listed copy would compete with it under the same id. |
| Chrome Web Store | one-time $5 | Google does not allow extensions that download from YouTube: a Chrome Web Store version has to leave YouTube out. |

---

## Listing text

**Name:** HookNexa (the manifest's name; the stores show it as written there)

**Short description (≤132 characters; the manifest's own description, `_locales/en`):**
Right-click a video, photo, post or story and save it to your PC with HookNexa.

**Description:**

HookNexa adds a **HookNexa** submenu to your right-click menu: Download · Audio only · Part of the video… · Animated GIF… · Pick from the page….

• Right-click a video, a photo or a post — HookNexa saves exactly the one under your cursor, even in posts with several
  photos or videos.
• Videos in the best quality the site has, or the one you set. Paste a link in the app and it shows every quality with its size. Choose MP4, MKV, WEBM, MOV, AVI, or audio as MP3, M4A, OPUS, FLAC, WAV, AAC, OGG.
• Works on the big platforms and on any site that plays a normal video or audio file.
• A small card in the corner shows the real progress, with Pause, Cancel (and Undo for videos, audio, pictures and posts), then Open and Show in folder when it's done. If the connection drops, it continues by itself.
• Files you download in the browser (1 MB or more) open in HookNexa, which fetches them over several connections (a file you send to a folder of your own choice stays in the browser); one click in the toolbar menu turns this off.
• Arabic and English.

HookNexa needs its free Windows app, which does the downloading: https://github.com/11MORAD11/HookNexa
Tried with Chrome on Windows 11; it should work the same way in Edge and other Chromium-based browsers, which isn't confirmed yet.
Open source (GPL-3.0). No accounts, no tracking, no ads.

### Arabic listing (Edge takes one per language; the self-distributed Firefox add-on has no store listing)

**الوصف القصير** (`_locales/ar`): انقر بالزر الأيمن على فيديو أو صورة أو منشور أو قصة، واحفظه على جهازك عبر HookNexa.

**الوصف:**

يضيف HookNexa قائمة **HookNexa** إلى قائمة الزر الأيمن: تنزيل · الصوت فقط · جزء من الفيديو… · GIF متحرّك… · اختيار من الصفحة….

• انقر بالزر الأيمن على فيديو أو صورة أو منشور، فيحفظ HookNexa ما تحت المؤشر بعينه، ولو كان في منشور يضم عدة صور أو مقاطع.
• الفيديو بأفضل جودة يوفّرها الموقع أو بالجودة التي تحددها، وإذا لصقت الرابط في التطبيق عرض لك كل الجودات مع أحجامها، مع اختيار الصيغة: MP4 أو MKV أو WEBM أو MOV أو AVI، أو الصوت بصيغة MP3 أو M4A أو OPUS أو FLAC أو WAV أو AAC أو OGG.
• يعمل على المنصات الكبيرة وعلى أي موقع يشغّل ملف فيديو أو صوت عاديًا.
• بطاقة صغيرة في زاوية الصفحة تعرض التقدّم الحقيقي، مع الإيقاف المؤقت والإلغاء (والتراجع عنه للفيديو والصوت والصور والمنشورات)، ثم فتح الملف وإظهاره في المجلد عند الانتهاء. وإن انقطع الاتصال تابع التنزيل تلقائيًا.
• الملفات التي تنزّلها في المتصفح (من 1 ميغابايت) تُفتح في HookNexa، فينزّلها عبر عدة اتصالات (ويبقى في المتصفح كل ملف تختار مجلده بنفسك)، ويمكن إيقاف ذلك بنقرة من قائمة الإضافة.
• بالعربية والإنجليزية.

يحتاج HookNexa إلى تطبيقه المجاني لنظام Windows، وهو الذي ينزّل الملفات: https://github.com/11MORAD11/HookNexa
جُرّب مع Chrome على Windows 11، ومن المتوقَّع أن يعمل بالطريقة نفسها في Edge وسائر المتصفحات المبنية على Chromium، ولم يتأكّد ذلك بعد.
مفتوح المصدر (GPL-3.0)، بلا حسابات ولا تتبّع ولا إعلانات.

**Category:** Productivity (Edge)

**Privacy policy URL:** https://github.com/11MORAD11/HookNexa/blob/main/docs/PRIVACY.md

**Support URL:** https://github.com/11MORAD11/HookNexa/issues

## Why each permission is needed (the stores ask for this)

| Permission | Why |
|---|---|
| `contextMenus` | Adds the **HookNexa** submenu to the right-click menu. |
| `nativeMessaging` | Hands the chosen link to the HookNexa app installed on the same computer, which does the download. |
| `cookies` | Never at first: every link goes to the app without cookies, on every site. Only when the app's download engine reports that the site needs the user's account (a private or members-only post, a sign-in page, an age check) does the app ask, and the extension answers with the cookies of **that download's own site only** (in Firefox, from the tab's container); they go to the local HookNexa app, never anywhere else. YouTube's "not a bot" check uses them only after the user clicks a button for it in the app. |
| `webRequest` | Notices the video/audio files a page plays, so players that have no link to copy can still be downloaded, and the addresses of the last 50 page requests that were not plain GETs (form submissions, POST), so a download that came from a form stays in the browser. Kept in the browser's memory only; read-only, nothing is blocked or changed. |
| `storage` | Remembers the interface language, three things for each browser download handed over that hasn't ended yet (the extension's number for it, the browser's own and when it started, no link), a choice waiting to be sent to the app, the video/audio links each open tab played (in session storage, gone when the browser closes), and the "Send browser downloads to HookNexa" switch (on unless you turn it off) with its minimum size. |
| `scripting` | Puts HookNexa's full page script into a page only when it is needed there (the frame the user right-clicked, or the tab for the progress card, the chooser or the picker), and the small right-click stub into tabs that were already open when the extension was added or updated. Nothing else is injected. |
| `activeTab` | Lets the toolbar button and Alt+Shift+S work on the tab you are on, when you press them. |
| `downloads` | **Send browser downloads to HookNexa** (on from install; one click in the extension's menu turns it off): pauses a download the browser started (1 MB or more by default; never web pages, private windows, files a page makes, files the user sends to a folder of their own choice, any type Chromium itself treats as dangerous on Windows (programs, installers, shortcuts and scripts), or other types that can carry a program, such as shell scripts, disk images, macro-enabled Office files and `.cab`), hands its link, page, folder, file name, size and the browser's User-Agent to the local HookNexa app, and removes it from the browser's list only after the app has saved the whole file (the size the browser expected, or a non-empty file of the same type when the size is unknown) or when the user cancels that file; if the app fails, loses it or stops answering, the browser resumes it. Nothing is changed while the switch is off. |
| Host permission `<all_urls>` | The right-click download and the progress card have to work on whatever site you are on. |
| Content scripts | On every page, a small stub that only notes the user's own right-click. The full script (finds what is under the cursor, through transparent layers, and shows the progress card) runs from the start only on Instagram, X, Reddit, TikTok, YouTube, Pinterest, Facebook and Threads. |

## Single purpose (Chrome / Edge)

Download the video, image or audio the user right-clicks, by passing it to the HookNexa desktop app.

## Screenshots

Before submitting to a store, take these from the real app and extension on Windows and put them in `docs/store/`.

Size: 1280×800 PNG (Edge and Chrome). One set in English and one in Arabic (`en-` / `ar-` prefix).

| File | What it shows |
|---|---|
| `1-right-click.png` | A browser page with a video; the right-click menu open on it, with the **HookNexa** submenu: Download · Audio only · Part of the video… · Animated GIF… · Pick from the page… |
| `2-progress.png` | The page card in the corner during a download (progress, speed, time left, Cancel), then a second shot or inset with **Open file** / **Show in folder** |
| `3-toolbar.png` | The toolbar menu on a playlist page: **Download the whole playlist**, **Pick from the page**, and the **Send browser downloads to HookNexa** switch |
| `4-pick.png` | Pick from the page: the picker's outline around a video, and the video / audio only / GIF chooser |
| `5-app.png` | The HookNexa window after a download (Download page, **Downloaded.**, **Open file** / **Show in folder**) |

Use public or Creative Commons content (see `docs/test-urls.txt`), no personal accounts, and no other brands' logos beyond what the page itself shows.
