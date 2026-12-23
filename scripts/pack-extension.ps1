# Makes the browser-store packages of the extension in dist\:
#   hooknexa-extension-chromium.zip  -> Microsoft Edge Add-ons / Chrome Web Store
#   hooknexa-extension-firefox.zip   -> addons.mozilla.org (Firefox, signed as self-distributed by the release workflow)
# One source: scripts\pack-extension.mjs (Node.js) writes each browser's manifest from extension\manifest.json
# (tests\pack.test.mjs checks both and runs Mozilla's web-ext lint); this script only zips the two folders.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$dist = Join-Path $root 'dist'
$work = Join-Path ([IO.Path]::GetTempPath()) ("hooknexa_pack_" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $dist | Out-Null
try {
    & node (Join-Path $PSScriptRoot 'pack-extension.mjs') $work
    if ($LASTEXITCODE -ne 0) { throw 'pack-extension.mjs failed' }
    foreach ($t in 'chromium', 'firefox') {
        $zip = Join-Path $dist "hooknexa-extension-$t.zip"
        if (Test-Path $zip) { Remove-Item $zip }
        Compress-Archive -Path (Join-Path (Join-Path $work $t) '*') -DestinationPath $zip
        Write-Host "Made $zip" -ForegroundColor Green
    }
}
finally { Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue }
