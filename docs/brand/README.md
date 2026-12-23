# HookNexa brand files

Every file named here is in this repository, at the path given.

## Which file to use
| Where | File |
|---|---|
| Windows app icon | `src/icon.ico`: 15 drawn frames, 16–256 px (32-bit DIB below 256, PNG at 256), built into the exe |
| Browser extension (manifest `icons`) | `extension/icon16.png`, `extension/icon32.png`, `extension/icon48.png`, `extension/icon128.png` |
| Chrome Web Store / extensions page | `extension/icon128.png`: the 96 px icon frame, with its keyline, centred on a transparent 128 px canvas (4.7:1 on #202124) |
| README icon | `docs/icon-96.png` (the 96 px frame of `src/icon.ico`) on 1× screens and `docs/icon.png` (the 256 px frame) on screens of 1.2× and up; markup below |
| Icon at 128 px, for other pages | `docs/icon-128.png` (the hand-tuned 128 px frame) |
| README download button | `docs/download-en.svg`, `docs/download-ar.svg`: mint with an ink label and a deep-mint edge, one file for GitHub's light and dark modes; the label is outlines of IBM Plex Sans Arabic Bold, so no font is needed |
| Vector for 28–88 px | `docs/brand/icon-small.svg`: the 64 px frame, the whole artwork with thicker rope and steel than `docs/icon.svg` |
| Large icon / press | `docs/brand/icon-1024.png` |
| Vector master | `docs/icon.svg`: a source. For display use the PNGs (Chrome renders anti-aliased shared edges differently from the PNG's renderer) |
| Social preview (GitHub) | `docs/brand/social-preview.png` (uploaded by hand in the repository's settings), `docs/brand/social-preview.svg`, and the Arabic `docs/brand/social-preview.ar.png`, `docs/brand/social-preview.ar.svg` |
| Logo (lockups) | `docs/brand/lockup-*` (table below) |

### README icon markup
```html
<h1 align="center"><picture><source media="(min-resolution: 1.2dppx), (-webkit-min-device-pixel-ratio: 1.2)" srcset="docs/icon.png"><img src="docs/icon-96.png" width="96" align="absmiddle" alt=""></picture> HookNexa</h1>
```
- At 1× (100 %) the drawn 96 frame shows at its own size. The name is text beside it, so the picture's `alt` is empty.
- From 1.2× up (125, 150, 175, 200 %) the drawn 256 frame shows, downscaled by the browser (96–240 device px up to 3×); it is never upscaled on those.
- GitHub's sanitizer drops `srcset` on `<img>` but keeps it on `<source>`, inside `<picture>`.

## The mark
**One picture at every size:** the hook, the line through its eye, and the line wound round the shank. There is no simplified version without the line or the winding. Small sizes are redrawn for their pixels, not scaled down:
- **16 and 20 px:** two level turns, 1 px each with a dark green row between them; a 1 px line. The turns are 4 px wide, stick out on the right only and are rope grey, not white, so the mint hook stays the main shape (wider white ones read as an "H"). At 16 the plate fills the whole square, which gives the drawing two more pixels each way.
- **24, 30 and 32 px:** three level turns, 1 px each.
- **36, 40 and 48 px:** three slanted turns. The line is 1 px at 36–40 and 2 px at 48.
- **From 60 px:** the master drawing with its rope shading, fitted to the pixel grid. From 192 px the cut end of the line shows above the turns.
- Up to 48 px the line comes out from behind the top of the ring, so the top row of the hole stays dark and the hole reads as one opening.
- The turns always come as a stack: three, or two at 16 and 20 px. **Never draw a single wrap or bar across the shank:** with the ring above it, that reads as an anchor.

## Logo widths that are drawn
| Lockup | 1× | 2× | Files in `docs/brand/` |
|---|---|---|---|
| small | 231 px | 462 px | `docs/brand/lockup-{dark,light}-small.png`, `docs/brand/lockup-{dark,light}-small@2x.png` |
| medium | 410 px | 820 px | `docs/brand/lockup-{dark,light}-medium.png`, `docs/brand/lockup-{dark,light}-medium@2x.png` |
| large, tile | 1080 px | 2160 px | `docs/brand/lockup-{dark,light}-tile{,-transparent}.png`, `docs/brand/lockup-{dark,light}-tile{,-transparent}@2x.png` |
| large, bare mark | 955 px | 1910 px | `docs/brand/lockup-{dark,light}-bare{,-onbg}.png`, `docs/brand/lockup-{dark,light}-bare{,-onbg}@2x.png` |

- **Editing sources:** `docs/brand/lockup-{dark,light}-{small,small@2x,medium,medium@2x,tile,tile-transparent,bare,bare-onbg}.svg`, `docs/icon.svg`, `docs/brand/icon-small.svg`.
- The `-bare-onbg.svg` files are the bare mark plus a background rect, kept for editing; they are not pixel matches of the `-bare-onbg` PNGs (up to 19 levels apart in cairo). Use the PNGs.

- **Display assets are the PNGs.** Every `.svg` in `docs/brand/` and `docs/icon.svg` is an editing source: Chrome renders the shaded mark's anti-aliased shared edges differently from the PNG renderer.

- Use one of these widths; don't scale the small or medium PNGs.
- A lockup shows the same drawing at 1× and 2× (small: the 48 and 96 px frames; medium: the 88 and 176 px frames).
- Dark tile, small and medium lockups have the keyline; light ones don't.

## Colours
| Name | Hex | Use |
|---|---|---|
| Mint | `#5EF2B0` | the hook; "Hook" on dark |
| Deep mint | `#0C9465` | bare mark and "Hook" on light |
| Snow | `#F4F7FF` | "Nexa" on dark |
| Ink | `#1F2229` | "Nexa" on light |
| Plate | `#444B5A` → `#2F3440` (small sizes), graded to `#3A404D` → `#262A33` (96 px and up), + 9 % white sheen | |
| Keyline | `#828B9E` | the plate's outline, opaque |
| Line | `#F6F8FF` | the fishing line at 24–48 px, flat (`#D3D8E2` at 16 and 20 px, with the turns in `#C9CFDB`); from 60 px the rope is shaded from `#C9CFDB` to `#F6F8FF` |
| Hole and gaps | `#1A1E26`, `#12583C` | up to 48 px: the opening of the eye; the shank between the turns (`#1F7350` at 16 and 20 px) |
| UI accent | `#8092FF` | app and extension UI only (audio button, progress gradient); never in the mark or the logo |

## Don'ts
- Don't put mint on a light background outside the plate; use deep mint.
- Don't stretch, rotate, recolour, mirror or re-space the mark or the wordmark.
- Don't add a single wrap, band or bar across the shank.

## Everything in `docs/brand/`
`README.md`, `icon-1024.png`, `icon-small.svg`, `lockup-dark-bare-onbg.png`, `lockup-dark-bare-onbg.svg`, `lockup-dark-bare-onbg@2x.png`, `lockup-dark-bare.png`, `lockup-dark-bare.svg`, `lockup-dark-bare@2x.png`, `lockup-dark-medium.png`, `lockup-dark-medium.svg`, `lockup-dark-medium@2x.png`, `lockup-dark-medium@2x.svg`, `lockup-dark-small.png`, `lockup-dark-small.svg`, `lockup-dark-small@2x.png`, `lockup-dark-small@2x.svg`, `lockup-dark-tile-transparent.png`, `lockup-dark-tile-transparent.svg`, `lockup-dark-tile-transparent@2x.png`, `lockup-dark-tile.png`, `lockup-dark-tile.svg`, `lockup-dark-tile@2x.png`, `lockup-light-bare-onbg.png`, `lockup-light-bare-onbg.svg`, `lockup-light-bare-onbg@2x.png`, `lockup-light-bare.png`, `lockup-light-bare.svg`, `lockup-light-bare@2x.png`, `lockup-light-medium.png`, `lockup-light-medium.svg`, `lockup-light-medium@2x.png`, `lockup-light-medium@2x.svg`, `lockup-light-small.png`, `lockup-light-small.svg`, `lockup-light-small@2x.png`, `lockup-light-small@2x.svg`, `lockup-light-tile-transparent.png`, `lockup-light-tile-transparent.svg`, `lockup-light-tile-transparent@2x.png`, `lockup-light-tile.png`, `lockup-light-tile.svg`, `lockup-light-tile@2x.png`, `social-preview.ar.png`, `social-preview.ar.svg`, `social-preview.png`, `social-preview.svg`
