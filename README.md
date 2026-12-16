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
