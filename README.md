# PixelMon Craft 方塊馴龍師
English vocabulary game.

## Old Safari compatibility (iPad4,1)

`index.html` is a single self-contained file that also runs on
Safari 10 (iPad 4th generation `iPad4,1`, max iOS 10.3.3):

- Tailwind utilities are inlined as static CSS instead of the
  Tailwind Play CDN script, which needs a modern browser and left
  Safari 10 unstyled. The CSS is rewritten to Safari 10 syntax
  (`rgba()`, `inset` longhands, `grid-gap`, `-webkit-` prefixes,
  a flex-gap fallback).
- The game script is transpiled to Safari 10.1 syntax (no `?.`,
  `??`, or object spread, which are parse errors there) and a
  small polyfill shim covers `Object.values`/`entries`,
  `padStart`, `Array.find`/`includes`, canvas `roundRect`,
  `classList.toggle`'s force argument, and Pointer Events
  (translated from touch/mouse for the joystick and buttons).

After editing `index.html` - especially after adding new Tailwind
utility classes or modern JS syntax - regenerate it and commit
the result:

```sh
npm install
npm run build:compat
```

## Performance modes / old iPad

- **流暢模式** (default on iPad/iPhone/Android, including iPadOS desktop UA):
  30 FPS target, 75% canvas scale; automatically downshifts to 60% and then
  50% after sustained rendering below 26 FPS. World coordinates, camera view,
  monster count, combat and learning rules are unchanged. Expensive decorative
  effects are reduced and the capture overlay freezes background rendering.
- **高畫質** (default on desktop): 60 FPS target, 100% canvas scale and
  animated water, fireflies and vignette. Both modes use terrain/sprite caches
  and visible-area culling. Toggle using the button under the adventure HUD.
- The mode preference is saved independently of the existing game save.
  The FPS display is an estimate of rendered frame cadence, not GPU telemetry.
- The card dex is paginated at 48 cards, with controls above and below the grid.

The supplied `index.html` can be deployed directly, with its existing inline CSS
and Safari compatibility shim. No runtime npm dependencies were added.
For the compatibility build, use a Node version supported by the existing
Babel 8 dependencies (22.18+ on the 22.x line, or 24.11+).

See `PERFORMANCE.md` for the review, benchmark results and real-iPad checklist.
The optional Chromium comparison test can be rerun with:

```sh
pip install playwright
playwright install chromium
python tools/perf-smoke.py /path/to/original/index.html index.html
```

Use `--chromium /path/to/chromium` to use an installed Chromium executable.

## Infinite chunk streaming / 無限地圖

The new world has no fixed 1600 × 1600 boundary. Signed 640 × 640 chunks
are generated from the adventure seed as the player approaches, and retired
when far away. Terrain, rivers and bridges remain deterministic; trees/rocks
and letter monsters refresh off-screen. Local quest letters are replenished,
and chests opened in the current adventure cannot be reopened by leaving and
returning. The minimap follows the player and displays chunk coordinates.
Metadata and terrain texture caches are bounded by the viewport; the lite
mode normally keeps at most 10 320 × 320 terrain canvases. No new runtime
libraries or persistent save format were introduced.

See [CHUNK-STREAMING.md](CHUNK-STREAMING.md) for implementation, raw test
results, caveats, and real-iPad acceptance checklist. Prior reports are retained
as historical baselines. Run the new regression suite with:

```sh
pip install playwright
playwright install chromium
python tools/chunk-streaming-smoke.py index.html --baseline /path/to/dynamic-world/index.html
```

The baseline is optional. Chromium verification is not Safari/device verification.
