# Checking HookNexa by hand on Windows

The automated tests (`tests/` and GitHub Actions) cover the logic, converting, compressing and downloading, and click every button in the window.
This list is for what can only be seen on Windows itself. Use public or Creative Commons clips (examples in `docs/test-urls.txt`).
The Arabic version of this list follows below.

| # | Step | Expected result |
|---|---|---|
| 1 | Paste a video link on **Download**, then click **Download video** | A real progress bar, then **Open file** and **Show in folder**. Delete the file in Explorer right away: it goes at once |
| 2 | In the browser: right-click a video → HookNexa → **Part of the video…** from 0:10 to 0:20 | A ten-second file |
| 3 | HookNexa toolbar button → **Pick from the page** on YouTube | A green outline around the video; clicking offers video, audio only or GIF |
| 4 | WhatsApp Web or GIPHY: right-click an animated sticker → **Download** | A GIF file that moves |
| 5 | **Convert**: two pictures → **PDF · one file with all the pictures** | One PDF with two pages; a phone photo stands upright |
| 6 | **Convert**: a Word document → PDF | A PDF file (needs Office or LibreOffice) |
| 7 | **Compress**: a phone video → **Up to 10 MB** | A "(compressed)" file under 10 MB that plays on the phone |
| 8 | **Compress**: a phone photo, then a PowerPoint file with pictures | Two smaller files; the photo keeps its date taken, the slides open with their text unchanged |
| 9 | Settings: turn **HookNexa in File Explorer** off, then on | A message confirms it; right-click a video (on Windows 11: **Show more options**) and the HookNexa menu is there |
| 10 | Settings: **Check for updates** | "Everything is up to date" or a link to the new version |
| 11 | Start a big download, then close the window | An icon in the system tray (next to the clock), then a notification when it's done |
| 12 | In the browser, download an archive of 1 MB or more (.zip), then an installer (.exe) | The archive opens in HookNexa's file list and the installer stays in the browser; the browser's copy disappears once HookNexa has saved the whole file. **Save link as…** into another folder: the file stays in the browser and lands there. With **Send browser downloads to HookNexa** off in the toolbar menu, the browser keeps it |
| 13 | Windows Settings → Apps → Installed apps → HookNexa → Uninstall | **Remove HookNexa** / **Keep it**; the last screen offers reasons and **Skip**; a reason opens a filled-in GitHub issue page that sends nothing by itself |
| 14 | **Merge**: select five phone videos in File Explorer, right-click → HookNexa → **Merge…** | The page opens with all five by name; drag one, use Ctrl with the arrow keys; **Merge** makes one file whose sound fits the picture to its end |
| 15 | **Merge**: two PDFs, the first time | The button says **Get the PDF tool** (14 MB); then page counts show, and the merged PDF opens with a bookmark for each file |
| 16 | In File Explorer, right-click a file HookNexa downloaded → Properties | *This file came from another computer…* with **Unblock** (the Mark of the Web) |

---

<div dir="rtl" align="right">

# فحص HookNexa يدويًا على ويندوز

تغطّي الفحوص الآلية (`tests/` وGitHub Actions) المنطقَ والتحويلَ والضغطَ والتنزيلَ، وتنقر كل زر في النافذة.
أما هذه القائمة فللأمور التي لا تُرى إلا على ويندوز نفسه. استعمل مقاطع عامة أو بترخيص Creative Commons (أمثلة في `docs/test-urls.txt`).

| # | الخطوة | النتيجة المتوقَّعة |
|---|---|---|
| 1 | الصق رابط فيديو في «تنزيل»، ثم انقر «تنزيل الفيديو» | شريط تقدّم حقيقي، ثم «فتح الملف» و«إظهار في المجلد». احذف الملف فورًا من المستكشف: يُحذف دون تأخير |
| 2 | في المتصفح: انقر بالزر الأيمن على فيديو، ثم HookNexa، ثم «جزء من الفيديو…» من 0:10 إلى 0:20 | ملف مدته عشر ثوانٍ |
| 3 | زر HookNexa في شريط الأدوات، ثم «اختيار من الصفحة» على يوتيوب | يظهر إطار أخضر حول الفيديو، والنقر يعرض: فيديو أم صوت أم GIF |
| 4 | واتساب ويب أو GIPHY: انقر بالزر الأيمن على ملصق متحرك، ثم «تنزيل» | ملف GIF يتحرك |
| 5 | «تحويل»: صورتان، ثم «PDF · ملف واحد يضمّ الصور كلها» | ملف PDF واحد بصفحتين، والصورة المأخوذة بالهاتف قائمة غير مقلوبة |
| 6 | «تحويل»: مستند Word، ثم PDF | ملف PDF (يحتاج Office أو LibreOffice) |
| 7 | «ضغط»: فيديو من الهاتف، ثم «لا يتجاوز 10 ميغابايت» | ملف «(مضغوط)» أقل من 10 ميغابايت، يعمل على الهاتف |
| 8 | «ضغط»: صورة من الهاتف، ثم ملف PowerPoint فيه صور | ملفان أصغر؛ الصورة بتاريخ تصويرها، والعرض يفتح بنصّه كما هو |
| 9 | الإعدادات: أطفئ «HookNexa في مستكشف الملفات» ثم شغّله | رسالة تؤكد ذلك؛ ثم انقر بالزر الأيمن على فيديو (في ويندوز 11: «إظهار المزيد من الخيارات») فتظهر قائمة HookNexa |
| 10 | الإعدادات: «تحقّق من التحديثات» | رسالة «كل شيء محدّث» أو رابط الإصدار الجديد |
| 11 | ابدأ تنزيلًا كبيرًا ثم أغلق النافذة | أيقونة في علبة النظام بجوار الساعة، ثم إشعار عند الانتهاء |
| 12 | في المتصفح: نزّل ملفًا مضغوطًا (.zip) حجمه 1 ميغابايت أو أكثر، ثم برنامج تثبيت (.exe) | يُفتح الملف المضغوط في HookNexa ويبقى برنامج التثبيت في المتصفح، وتختفي نسخة المتصفح حين يحفظ HookNexa الملف كاملًا. وعند «حفظ الرابط باسم…» في مجلد آخر يبقى الملف في المتصفح ويُحفظ هناك. وإذا أوقفت **تحويل تنزيلات المتصفح إلى HookNexa** من قائمة الإضافة أبقاه المتصفح عنده |
| 13 | ويندوز: الإعدادات ← التطبيقات ← HookNexa ← إلغاء التثبيت | «إزالة HookNexa» / «الإبقاء عليه»، ثم شاشة أخيرة فيها أسباب وزر «تجاوز»؛ والسبب يفتح صفحة بلاغ معبّأة في GitHub لا ترسل شيئًا وحدها |
| 14 | «دمج»: حدّد خمسة مقاطع من الهاتف في مستكشف الملفات، ثم انقر بالزر الأيمن، ثم HookNexa، ثم «دمج…» | تفتح الصفحة بالمقاطع الخمسة مرتّبة بأسمائها؛ اسحب أحدها، واستعمل Ctrl مع السهمين؛ ثم يصنع «دمج» ملفًا واحدًا يبقى صوته مع الصورة إلى آخره |
| 15 | «دمج»: ملفّا PDF، أول مرة | يظهر على الزر «تنزيل أداة PDF» (14 ميغابايت)، ثم تظهر أعداد الصفحات، ويفتح الملف المدموج بإشارة مرجعية لكل ملف |
| 16 | في مستكشف الملفات: انقر بالزر الأيمن على ملف نزّله HookNexa، ثم «خصائص» | عبارة «This file came from another computer…» مع خيار **Unblock** (علامة الويب) |

</div>
