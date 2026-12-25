<h1 align="center">
  <picture><source media="(min-resolution: 1.2dppx), (-webkit-min-device-pixel-ratio: 1.2)" srcset="docs/icon.png"><img src="docs/icon-96.png" width="96" align="absmiddle" alt=""></picture>
  HookNexa
</h1>

<h3 align="center">Download what you see</h3>

<p align="center">
  Right-click a video, photo, post or story in your browser, and HookNexa saves it to your PC.<br>
  Free and open source, for Windows 10 and 11.
</p>

<p align="center">
  <a href="https://github.com/11MORAD11/HookNexa/releases/latest/download/HookNexa-Setup.exe"><img src="docs/download-en.svg" alt="Download HookNexa for Windows"></a>
</p>

<p align="center">
  <sub><b>Beta</b> · one file of about 2 MB, then about 200 MB of engines, once · <a href="SECURITY.md#check-your-download">Check your download</a> · <a href="#install">Install</a></sub>
</p>

<p align="center">
  <img src="docs/demo-en.webp" width="720" alt="Right-click a video, choose HookNexa, then Download: a card on the page shows the progress, then Open file and Show in folder.">
</p>

<p align="center">
  <a href="README.ar.md"><b>العربية</b></a> &nbsp;·&nbsp; English
</p>

<p align="center">
  <a href="https://github.com/11MORAD11/HookNexa/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/11MORAD11/HookNexa?color=5ef2b0&label=release"></a>
  <a href="https://github.com/11MORAD11/HookNexa/actions/workflows/build.yml"><img alt="Build" src="https://github.com/11MORAD11/HookNexa/actions/workflows/build.yml/badge.svg"></a>
  <img alt="Windows 10/11 (64-bit)" src="https://img.shields.io/badge/Windows-10%20%7C%2011%20(64--bit)-1d212e?logo=windows&logoColor=white">
  <a href="LICENSE"><img alt="License: GPL-3.0-or-later" src="https://img.shields.io/badge/license-GPL--3.0--or--later-5ef2b0"></a>
</p>

## What it does

- **Download** a video, photo, post or story: right-click it → **HookNexa** → **Download**. Videos come in the **Best quality** the site has. Paste a link in the app instead, and it asks: every quality of that video, from the best to the lowest, with its size.
- **Choose** from the same menu: **Part of the video…**, **Animated GIF…**, **Pick from the page…** or **Audio only**.
- **Save a whole playlist** in one click: numbered files in one folder, skipping what you already have.
- **Fetch large files** over several connections, with **Pause** and **Continue**: click **+** and paste as many links as you like. Browser downloads of 1 MB or more come to HookNexa too, unless you choose their folder yourself; one switch turns that off.
- **Convert** videos, audio and pictures, and Office files to PDF (with Microsoft Office or LibreOffice).
- **Compress** files at the same quality, as small as possible, or to fit 25 or 10 MB.
- **Merge** videos into one video, audio files into one, or PDFs and pictures into one PDF, in the order you choose.

No extension? Copy a link and switch to HookNexa: it pastes it for you. **[All features and settings](docs/FEATURES.md)**

<p align="center">
  <img src="docs/playlist-en.webp" width="720" alt="Download the whole playlist, in the toolbar menu: HookNexa saves the videos as numbered files in one folder and passes over a private one.">
</p>

**Works with** Instagram, TikTok, YouTube, X, Reddit, Pinterest, Facebook, Threads, Twitch, Vimeo and [over a thousand more sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).

| Download | Convert |
|:---:|:---:|
| <img src="docs/shots/en-download.png" width="380" alt="Download page: paste a link, then download the video or the audio"> | <img src="docs/shots/en-convert.png" width="380" alt="Convert page: files and a target format"> |
| **Compress** | **Merge** |
| <img src="docs/shots/en-compress.png" width="380" alt="Compress page: files and a size level"> | <img src="docs/shots/en-merge.png" width="380" alt="Merge page: videos in the order you want, joined into one file"> |

## Install

1. Download **[HookNexa-Setup.exe](https://github.com/11MORAD11/HookNexa/releases/latest/download/HookNexa-Setup.exe)**, open it, choose your language and click **Install**. It installs for your account only, without admin rights, and downloads its engines once, each checked against a pinned SHA-256 sum.
2. Pick your browser, and a small guide helps you add the extension: four steps in Chrome and similar browsers, including **Developer mode**; one click on **Add** in Firefox, when the release has its add-on.

> [!NOTE]
> Windows may say *"Windows protected your PC"* because HookNexa isn't code-signed. [Check your download](SECURITY.md#check-your-download), then click **More info → Run anyway**. Some antivirus programs also flag the download engines by mistake. Where **Smart App Control** is on, Windows 11 blocks unsigned apps it doesn't know, without offering **Run anyway**.

**Browsers:** Chrome, which HookNexa was tried with. Edge, Brave, Opera, Opera GX, Vivaldi and Chromium should work the same way; that isn't confirmed yet. Firefox 140 or newer, not tried yet either, needs the add-on signed by Mozilla: Setup offers it when the release has it, and tells you when it doesn't. Without the extension, copying links works with any browser. **Windows:** 10 and 11, 64-bit; tried on Windows 11.

## If something goes wrong

- **A site stops working:** sites change. HookNexa offers **Check for updates**; newer engines come with a newer HookNexa, never by themselves.
- **Setup can't finish:** it says why (no connection, the antivirus, a full disk) and what to do; **Try again** goes on from where the download stopped.
- **Anything else:** click **Report a problem** in HookNexa, or open an [issue](https://github.com/11MORAD11/HookNexa/issues/new/choose). HookNexa's report leaves out your username, your folders and file names, and everything in links but the site and the kind of page or file. A line of its log can still name something, such as a title, so read the report first; nothing is sent until you send it.
- **A security problem:** report it privately, as [SECURITY.md](SECURITY.md) explains.

## Privacy

No ads, no accounts, no tracking, no servers of its own. HookNexa talks only to the site you download from and to GitHub (its engines, the Firefox add-on and the new-version check). After you close it, only a download you started keeps running, unless you choose otherwise in Settings. Details: [privacy policy](docs/PRIVACY.md).

## Uninstall

Windows **Settings → Apps → Installed apps → HookNexa → Uninstall**, then remove the extension from your browser. Your downloaded files stay. The last screen asks why; answering is optional, and HookNexa sends nothing itself.

## Contribute

[CONTRIBUTING.md](CONTRIBUTING.md) shows how to build and test HookNexa; please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Its code was written by an AI assistant (Claude), directed and tested by 11MORAD11.

## License

[GNU GPL v3.0 or later](LICENSE) © 2026 Morad. You may use, study, share and change HookNexa; a changed version you share must stay open source under the same license. The name and logo are trademarks: a modified version must use its own ([TRADEMARKS.md](TRADEMARKS.md)).

Built on [yt-dlp](https://github.com/yt-dlp/yt-dlp), [gallery-dl](https://github.com/mikf/gallery-dl), [FFmpeg](https://ffmpeg.org) and [Deno](https://deno.com); fonts and licenses are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
