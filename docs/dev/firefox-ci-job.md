# Firefox CI job (design, not active)

This job is not in `test.yml` yet: it has never been run, and `tests/firefox_test.py`, selenium and geckodriver don't exist yet. Add it back only after it has passed once.

## What it must check (`tests/firefox_test.py`, to write)

The packed Firefox add-on (`node scripts/pack-extension.mjs dist/pack`) is loaded as a temporary add-on through geckodriver
(Selenium `install_addon(path, temporary=True)`: the only way release Firefox runs an unsigned add-on). A stub native host
`com.hooknexa.host` is registered in `~/.mozilla/native-messaging-hosts/com.hooknexa.host.json` (`allowed_extensions`:
`hooknexa@11morad11.github.io`); it logs every message and answers like the app (`ping`, `ok`, a streamed `watch`).

1. On install the add-on pings the host (native messaging through the Mozilla manifest works).
2. The toolbar menu page (`moz-extension://<uuid>/popup.html`) loads and shows "connected".
3. A right-click "Download" on a local test page sends `{url, mode}` to the host, with no cookies at first.
4. A `needcookies` request on the card's port gets that site's cookies only: from the tab's container (`cookieStoreId`), and
   with `privacy.firstparty.isolate` (and `.use_site`) from the page's own jar; record Firefox's real error text.
5. The page card follows a streamed progress over the native port, and the event page stays alive through a long one
   (several minutes) with the port open.
6. The add-on never reloads itself when the host reports a newer app version (`moz-extension:`).
7. A browser download is handed over (Firefox's `DownloadItem`: no `finalUrl`) and the browser's copy is kept until done.
8. Private windows: nothing is offered or sent.

## Before it is turned on
- **Firefox itself:** `SHA512SUMS` comes from the same server as the tarball (complete, not authentic). Verify
  `SHA512SUMS.asc` with Mozilla's release signing key (fingerprint pinned in `.github/ci`), or pin the tarball's SHA-512 in
  `.github/ci` and update it in a reviewed PR.
- **Python tools:** a separate `.github/ci/requirements-firefox.in/.txt` (selenium, with hashes), not the whole
  yt-dlp requirements set.
- **geckodriver:** a pinned release, checked by its SHA-256 from `.github/ci`.
- **FX_VERSION:** bumped by Dependabot or a scheduled reviewed PR (the current ESR, at least the add-on's
  `strict_min_version`, 140).
- Run it once on a branch and only then add it to `test.yml`.

```yaml
  firefox:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      FX_VERSION: '140.6.0esr'
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0
        with:
          persist-credentials: false
      - uses: actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 # v4.4.0
        with:
          node-version: '22'
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0
        with:
          python-version: '3.12'
      - name: Firefox ESR (checked against Mozilla's SHA512SUMS) and geckodriver
        run: |
          base="https://archive.mozilla.org/pub/firefox/releases/$FX_VERSION"
          curl -sSfL -o /tmp/ff.tar.xz "$base/linux-x86_64/en-US/firefox-$FX_VERSION.tar.xz"
          curl -sSfL -o /tmp/ff.sums "$base/SHA512SUMS"
          want=$(grep " linux-x86_64/en-US/firefox-$FX_VERSION.tar.xz$" /tmp/ff.sums | cut -d' ' -f1)
          echo "$want  /tmp/ff.tar.xz" | sha512sum -c -
          sudo tar xf /tmp/ff.tar.xz -C /opt && echo "FIREFOX_BIN=/opt/firefox/firefox" >> "$GITHUB_ENV"
          pip install -q --require-hashes -r .github/ci/requirements.txt   # add selenium (+ hashes) there first
          # geckodriver: a pinned release, checked by its SHA-256 (add the version and hash to .github/ci)
      - name: Pack the Firefox add-on
        run: node scripts/pack-extension.mjs dist/pack
      - name: The add-on in Firefox with a stub native host
        run: python tests/firefox_test.py dist/pack/firefox   # to write: see "What it must check" above
```
