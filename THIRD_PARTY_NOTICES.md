# Third-party software

HookNexa does not bundle these programs in this repository. The installer downloads
them onto your computer from their release pages (qpdf only when you ask for it on the Merge
page), and HookNexa runs them. yt-dlp, gallery-dl, FFmpeg, Deno and qpdf are fixed versions, each checked against a SHA-256 written in the source.

| Program | What it does here | License |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Downloads video and audio | GPL-3.0-or-later for `yt-dlp.exe` as a whole, which contains GPL code; yt-dlp's own source is under the Unlicense ([the parts and their licenses](https://github.com/yt-dlp/yt-dlp/blob/master/THIRD_PARTY_LICENSES.txt)) |
| [gallery-dl](https://github.com/mikf/gallery-dl) (1.32.22, [Windows build of 2026-12-05](https://github.com/gdl-org/builds/releases/tag/2026.12.05) from the gallery-dl project's build repository, not the author's own release; the program is not signed. Details: [SECURITY.md](SECURITY.md#what-hooknexa-checks-for-you). HookNexa accepts only the file with the SHA-256 in its source) | Downloads photos, galleries and stories | GPL-2.0; the program also contains Python, yt-dlp and other libraries under their own licenses |
| [FFmpeg](https://ffmpeg.org) ([Gyan's 9.1 full shared build](https://github.com/GyanD/codexffmpeg/releases/tag/9.1)) | Merges, converts and compresses media | GPL-3.0 (this build) |
| [Deno](https://github.com/denoland/deno) | JavaScript runtime yt-dlp needs for YouTube | MIT |
| [qpdf](https://github.com/qpdf/qpdf) ([12.4.4, MinGW build](https://github.com/qpdf/qpdf/releases/tag/v12.4.4)) | Merges PDF files | Apache-2.0. Its build contains OpenSSL (Apache-2.0), zlib © Jean-loup Gailly and Mark Adler (zlib license) and libjpeg-turbo (IJG and BSD-3-Clause licenses; this software is based in part on the work of the Independent JPEG Group), and comes with the GCC runtime libraries (GPL-3.0 with the GCC Runtime Library Exception) and winpthreads (MIT) |

Each program keeps its own license and copyright.

## Bundled with HookNexa

| Font | Use | License |
|---|---|---|
| [IBM Plex Sans Arabic](https://github.com/IBM/plex) © 2017 IBM Corp. | Arabic interface text, embedded in HookNexa.exe; its Arabic letters, cut out, made WOFF2 and renamed "HookNexa Arabic", in the browser extension (`extension/fonts/`) | [SIL Open Font License 1.1](src/fonts/OFL.txt) |
| [IBM Plex Sans](https://github.com/IBM/plex) © IBM Corp. | Latin letters on the website (`docs/site/fonts/`), beside the renamed Arabic ones; not in the app | [SIL Open Font License 1.1](docs/site/fonts/OFL.txt) |
| [Readex Pro](https://github.com/ThomasJockin/readexpro) © 2018 The Readex Pro Project Authors | The Arabic tagline of the Setup window; a static SemiBold (wght 600) instance of the variable font, renamed "Readex Pro SemiBold", embedded in HookNexa.exe | [SIL Open Font License 1.1](src/fonts/ReadexPro-OFL.txt) |

Setup puts these notices, HookNexa's license and both fonts' licenses into `%LOCALAPPDATA%\HookNexa\licences`.

## File types from Chromium

The list of file types that can harm a computer (`scripts/risky-types.txt`, and the copies of it in the app and the extension) takes 168 of them from [Chromium](https://chromium.googlesource.com/chromium/src/)'s own list, under this license:

> Copyright 2015 The Chromium Authors
>
> Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:
>
> - Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
> - Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
> - Neither the name of Google LLC nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
