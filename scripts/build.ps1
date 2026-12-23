# Builds HookNexa-Setup.exe from src\HookNexa.cs with the C# compiler that ships with Windows.
# The same exe installs HookNexa (run from anywhere) and is the app (once installed).
param([string]$Out = (Join-Path (Split-Path $PSScriptRoot -Parent) 'dist\HookNexa-Setup.exe'))
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe' }
if (-not (Test-Path $csc)) { throw '.NET Framework 4 compiler (csc.exe) not found.' }
$dir = Split-Path $Out -Parent   # empty for a bare file name (build.yml)
if ($dir) { New-Item -ItemType Directory -Force $dir | Out-Null }

$res = @('src\icon.ico,HookNexa.ico', 'docs\icon.png,logo.png',
         'src\fonts\IBMPlexSansArabic-Regular.ttf,PlexArabic-Regular.ttf',
         'src\fonts\IBMPlexSansArabic-Bold.ttf,PlexArabic-Bold.ttf',
         'src\fonts\ReadexPro-SemiBold.ttf,ReadexPro-SemiBold.ttf',
         'LICENSE,licence.LICENSE.txt', 'THIRD_PARTY_NOTICES.md,licence.THIRD_PARTY_NOTICES.md',
         'src\fonts\OFL.txt,licence.OFL-IBM-Plex-Sans-Arabic.txt', 'src\fonts\ReadexPro-OFL.txt,licence.OFL-Readex-Pro.txt')
foreach ($f in 'manifest.json', 'background.js', 'content.js', 'stub.js', 'popup.html', 'popup.js', 'icon16.png', 'icon32.png', 'icon48.png', 'icon128.png',
            'fonts/plex-arabic-400.woff2', 'fonts/plex-arabic-700.woff2', 'fonts/OFL.txt',
            '_locales/ar/messages.json', '_locales/en/messages.json') {
    $res += "extension\$f,ext.$f"
}
$cscArgs = @('/nologo', '/target:winexe', '/optimize+', '/codepage:65001', "/out:$Out", "/win32icon:$root\src\icon.ico", "/win32manifest:$root\src\app.manifest")
$cscArgs += $res | ForEach-Object { "/resource:$root\$_" }
$cscArgs += '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:System.Web.Extensions.dll',
         '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', '/r:Accessibility.dll', "$root\src\HookNexa.cs"
& $csc @cscArgs
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $Out)) { throw 'Build failed.' }
Write-Host "Built $Out" -ForegroundColor Green
