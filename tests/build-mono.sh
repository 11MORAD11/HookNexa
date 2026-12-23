#!/bin/sh
# Linux mirror of scripts/build.ps1 (mono's mcs, C# 5) -> tests/out/HookNexa.exe. Used by the Linux tests and CI.
set -e
cd "$(dirname "$0")/.."
OUT=tests/out; mkdir -p "$OUT"
R="-resource:src/icon.ico,HookNexa.ico -resource:docs/icon.png,logo.png"
R="$R -resource:src/fonts/IBMPlexSansArabic-Regular.ttf,PlexArabic-Regular.ttf -resource:src/fonts/IBMPlexSansArabic-Bold.ttf,PlexArabic-Bold.ttf -resource:src/fonts/ReadexPro-SemiBold.ttf,ReadexPro-SemiBold.ttf"
for f in manifest.json background.js content.js stub.js popup.html popup.js icon16.png icon32.png icon48.png icon128.png fonts/plex-arabic-400.woff2 fonts/plex-arabic-700.woff2 fonts/OFL.txt _locales/ar/messages.json _locales/en/messages.json; do R="$R -resource:extension/$f,ext.$f"; done
R="$R -resource:LICENSE,licence.LICENSE.txt -resource:THIRD_PARTY_NOTICES.md,licence.THIRD_PARTY_NOTICES.md -resource:src/fonts/OFL.txt,licence.OFL-IBM-Plex-Sans-Arabic.txt -resource:src/fonts/ReadexPro-OFL.txt,licence.OFL-Readex-Pro.txt"
mcs -langversion:5 -nologo -target:winexe -optimize+ -warn:4 -warnaserror+ -out:"$OUT/HookNexa.exe" -win32icon:src/icon.ico $R \
  -r:System.Windows.Forms.dll -r:System.Drawing.dll -r:System.Web.Extensions.dll -r:System.IO.Compression.dll -r:System.IO.Compression.FileSystem.dll -r:Accessibility.dll src/HookNexa.cs
# engines for the end-to-end tests: the real yt-dlp and ffmpeg of this machine
mkdir -p "$OUT/engine"
# absolute path: HookNexa builds PATH with Windows' ";" separator, which a Linux shell would not split
printf '#!/bin/sh\nexec "%s" "$@"\n' "$(command -v yt-dlp)" > "$OUT/engine/yt-dlp.exe"; chmod +x "$OUT/engine/yt-dlp.exe"
# FFMPEG_DIR: a recent ffmpeg "master" build (CI pins one from yt-dlp/FFmpeg-Builds, see test.yml; older ones can't read
# animated WebP). It is not the Windows build: HookNexa installs Gyan's FFmpeg 9.1 shared build there.
FF="${FFMPEG_DIR:-$(dirname "$(command -v ffmpeg)")}"
ln -sf "$FF/ffmpeg" "$OUT/engine/ffmpeg"; ln -sf "$FF/ffprobe" "$OUT/engine/ffprobe"
# QPDF_DIR: qpdf's own Linux build of the version the app pins (CI: test.yml); otherwise this machine's qpdf. The app calls
# it the same way as qpdf.exe on Windows.
QP="${QPDF_DIR:+$QPDF_DIR/bin/qpdf}"; QP="${QP:-$(command -v qpdf || true)}"
if [ -n "$QP" ]; then printf '#!/bin/sh\nexec "%s" "$@"\n' "$QP" > "$OUT/engine/qpdf"; chmod +x "$OUT/engine/qpdf"; fi
# mono's GDI+ can't use the fonts embedded in the exe (private collections): install the same files for this user,
# so the Arabic layout checks (--uitest) measure IBM Plex Sans Arabic and Readex Pro, not a fallback font
FD="${XDG_DATA_HOME:-$HOME/.local/share}/fonts/hooknexa-test"; mkdir -p "$FD"
cp src/fonts/IBMPlexSansArabic-Regular.ttf src/fonts/IBMPlexSansArabic-Bold.ttf src/fonts/ReadexPro-SemiBold.ttf "$FD/"
fc-cache -f "$FD" >/dev/null 2>&1 || true
echo "Built $OUT/HookNexa.exe"
