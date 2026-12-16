#!/usr/bin/env node
/*
 * Regenerates index.html so it runs on old Safari, in particular
 * iPad4,1 (iPad 4th generation, max iOS 10.3.3 / Safari 10):
 *
 *  1. Replaces the Tailwind Play CDN script (which itself needs a
 *     modern browser, so Safari 10 was left completely unstyled)
 *     with static CSS generated from every utility class in the
 *     file, rewritten to Safari 10 syntax (rgba() instead of
 *     rgb(r g b / a), inset longhands, grid-gap, -webkit- prefixes,
 *     a flex-gap margin fallback, no :where()).
 *  2. Transpiles the game script to Safari 10.1 syntax with Babel
 *     (removes ?. / ?? / object spread, which are parse errors
 *     that kill the whole script on Safari 10).
 *  3. Prepends a small ES5 polyfill shim (Object.values/entries,
 *     padStart, Array.find/includes, canvas roundRect,
 *     classList.toggle force argument, and Pointer Events
 *     translated from touch/mouse for the joystick and buttons).
 *  4. Adds CSS fallbacks (100vh before 100dvh, height/max-height
 *     before height:min(...), -webkit-user-select/filter, ...)
 *     and guards fullscreen / AudioContext.resume() promises.
 *
 * Usage:  npm install && npm run build:compat
 * The script is idempotent: run it again after editing index.html
 * (especially after adding new Tailwind utility classes or modern
 * JS syntax) and commit the result.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const babel = require('@babel/core');
const postcss = require('postcss');
const tailwindcss = require('tailwindcss');

const POLYFILL = `/* Old Safari (iPad4,1 / iOS 10.3) compatibility shim. ES5 syntax only. */
(function () {
  'use strict';
  function def(obj, name, fn) {
    if (obj && !obj[name]) {
      try { Object.defineProperty(obj, name, { value: fn, writable: true, configurable: true }); }
      catch (e) { obj[name] = fn; }
    }
  }
  def(Object, 'assign', function (target) {
    if (target === null || target === undefined) throw new TypeError('Object.assign target');
    var to = Object(target);
    for (var i = 1; i < arguments.length; i++) {
      var src = arguments[i]; if (src === null || src === undefined) continue;
      for (var k in src) if (Object.prototype.hasOwnProperty.call(src, k)) to[k] = src[k];
    }
    return to;
  });
  def(Object, 'values', function (o) { var r = [], k; for (k in o) if (Object.prototype.hasOwnProperty.call(o, k)) r.push(o[k]); return r; });
  def(Object, 'entries', function (o) { var r = [], k; for (k in o) if (Object.prototype.hasOwnProperty.call(o, k)) r.push([k, o[k]]); return r; });
  def(Object, 'fromEntries', function (it) { var o = {}; for (var i = 0; i < it.length; i++) o[it[i][0]] = it[i][1]; return o; });
  def(Array, 'from', function (src, mapFn, thisArg) {
    var r = [], i, v;
    if (src === null || src === undefined) return r;
    if (typeof Symbol !== 'undefined' && src[Symbol.iterator]) {
      var iter = src[Symbol.iterator](), step;
      while (!(step = iter.next()).done) { v = step.value; r.push(mapFn ? mapFn.call(thisArg, v, r.length) : v); }
      return r;
    }
    var len = src.length >>> 0;
    for (i = 0; i < len; i++) { v = src[i]; r.push(mapFn ? mapFn.call(thisArg, v, i) : v); }
    return r;
  });
  def(Array, 'of', function () { return Array.prototype.slice.call(arguments); });
  def(Array.prototype, 'find', function (fn, thisArg) {
    for (var i = 0; i < this.length; i++) if (fn.call(thisArg, this[i], i, this)) return this[i];
    return undefined;
  });
  def(Array.prototype, 'findIndex', function (fn, thisArg) {
    for (var i = 0; i < this.length; i++) if (fn.call(thisArg, this[i], i, this)) return i;
    return -1;
  });
  def(Array.prototype, 'includes', function (v, from) {
    var i = from ? (from < 0 ? Math.max(0, this.length + from) : from) : 0;
    for (; i < this.length; i++) if (this[i] === v || (this[i] !== this[i] && v !== v)) return true;
    return false;
  });
  def(Array.prototype, 'fill', function (v, start, end) {
    var len = this.length, s = start < 0 ? Math.max(0, len + start) : (start || 0);
    var e = end === undefined ? len : (end < 0 ? len + end : Math.min(len, end));
    for (var i = s; i < e; i++) this[i] = v;
    return this;
  });
  def(String.prototype, 'includes', function (s, pos) { return this.indexOf(s, pos || 0) !== -1; });
  def(String.prototype, 'startsWith', function (s, pos) { return this.substr(pos || 0, s.length) === s; });
  def(String.prototype, 'endsWith', function (s, len) {
    var end = len === undefined ? this.length : Math.min(len, this.length);
    return this.substring(end - s.length, end) === s;
  });
  def(String.prototype, 'repeat', function (n) {
    var r = '', s = String(this); n = Math.floor(n);
    while (n > 0) { if (n % 2) r += s; n = Math.floor(n / 2); if (n) s += s; }
    return r;
  });
  function pad(s, len, fill, atStart) {
    s = String(s); if (s.length >= len) return s;
    fill = fill === undefined ? ' ' : String(fill); if (!fill) return s;
    var need = len - s.length, p = '';
    while (p.length < need) p += fill;
    p = p.slice(0, need);
    return atStart ? p + s : s + p;
  }
  def(String.prototype, 'padStart', function (len, fill) { return pad(this, len, fill, true); });
  def(String.prototype, 'padEnd', function (len, fill) { return pad(this, len, fill, false); });
  def(Number, 'isFinite', function (v) { return typeof v === 'number' && isFinite(v); });
  def(Number, 'isNaN', function (v) { return typeof v === 'number' && v !== v; });
  def(Number, 'isInteger', function (v) { return typeof v === 'number' && isFinite(v) && Math.floor(v) === v; });
  def(Math, 'trunc', function (v) { return v < 0 ? Math.ceil(v) : Math.floor(v); });
  def(Math, 'sign', function (v) { v = +v; return v === 0 || v !== v ? v : (v > 0 ? 1 : -1); });
  def(Math, 'hypot', function () {
    var s = 0; for (var i = 0; i < arguments.length; i++) s += arguments[i] * arguments[i];
    return Math.sqrt(s);
  });
  if (window.Element) {
    var EP = Element.prototype;
    if (!EP.matches) EP.matches = EP.webkitMatchesSelector || EP.msMatchesSelector;
    def(EP, 'closest', function (sel) {
      var el = this;
      while (el && el.nodeType === 1) { if (el.matches(sel)) return el; el = el.parentElement; }
      return null;
    });
    def(EP, 'remove', function () { if (this.parentNode) this.parentNode.removeChild(this); });
    function toNode(x) { return typeof x === 'string' ? document.createTextNode(x) : x; }
    def(EP, 'append', function () { for (var i = 0; i < arguments.length; i++) this.appendChild(toNode(arguments[i])); });
    def(EP, 'prepend', function () {
      var first = this.firstChild;
      for (var i = 0; i < arguments.length; i++) this.insertBefore(toNode(arguments[i]), first);
    });
  }
  if (window.NodeList && !NodeList.prototype.forEach) NodeList.prototype.forEach = Array.prototype.forEach;
  if (window.HTMLCollection && !HTMLCollection.prototype.forEach) HTMLCollection.prototype.forEach = Array.prototype.forEach;
  /* classList.toggle(name, force): old WebKit ignored the force argument. */
  try {
    var probe = document.createElement('div');
    probe.classList.toggle('__probe__', false);
    if (probe.classList.contains('__probe__') && window.DOMTokenList) {
      var origToggle = DOMTokenList.prototype.toggle;
      DOMTokenList.prototype.toggle = function (name, force) {
        if (force === undefined) return origToggle.call(this, name);
        if (force) { this.add(name); return true; }
        this.remove(name); return false;
      };
    }
  } catch (e) {}
  /* Canvas roundRect (Safari 16+). */
  if (window.CanvasRenderingContext2D && !CanvasRenderingContext2D.prototype.roundRect) {
    CanvasRenderingContext2D.prototype.roundRect = function (x, y, w, h, r) {
      if (typeof r === 'object' && r !== null) r = r[0] || 0;
      r = Math.max(0, Math.min(r || 0, Math.abs(w) / 2, Math.abs(h) / 2));
      this.moveTo(x + r, y);
      this.arcTo(x + w, y, x + w, y + h, r);
      this.arcTo(x + w, y + h, x, y + h, r);
      this.arcTo(x, y + h, x, y, r);
      this.arcTo(x, y, x + w, y, r);
      this.closePath();
      return this;
    };
  }
  /* Pointer Events (Safari 13+): translate touch/mouse so the joystick,
     attack button and swipe zones work on iOS 10. Only when missing, so
     modern browsers keep native pointer events and never double-fire. */
  if (!window.PointerEvent) {
    var activeTouch = {};
    function fire(type, target, x, y, id, orig) {
      if (!target || !target.dispatchEvent) return false;
      var ev;
      try { ev = new Event(type, { bubbles: true, cancelable: true }); }
      catch (e) { ev = document.createEvent('Event'); ev.initEvent(type, true, true); }
      ev.clientX = x; ev.clientY = y; ev.pageX = x + (window.pageXOffset || 0); ev.pageY = y + (window.pageYOffset || 0);
      ev.pointerId = id; ev.pointerType = orig && orig.type && orig.type.indexOf('touch') === 0 ? 'touch' : 'mouse';
      ev.isPrimary = true; ev.button = 0; ev.buttons = type === 'pointerup' || type === 'pointercancel' ? 0 : 1;
      target.dispatchEvent(ev);
      return ev.defaultPrevented;
    }
    function onTouch(type, pointerType) {
      document.addEventListener(type, function (e) {
        for (var i = 0; i < e.changedTouches.length; i++) {
          var t = e.changedTouches[i];
          var target = activeTouch[t.identifier] || e.target;
          if (pointerType === 'pointerdown') activeTouch[t.identifier] = e.target;
          var prevented = fire(pointerType, target, t.clientX, t.clientY, t.identifier + 2, e);
          if (prevented && e.cancelable) e.preventDefault();
          if (pointerType === 'pointerup' || pointerType === 'pointercancel') delete activeTouch[t.identifier];
        }
      }, { passive: false, capture: true });
    }
    onTouch('touchstart', 'pointerdown');
    onTouch('touchmove', 'pointermove');
    onTouch('touchend', 'pointerup');
    onTouch('touchcancel', 'pointercancel');
    var mouseTarget = null, mouseDown = false;
    document.addEventListener('mousedown', function (e) {
      mouseDown = true; mouseTarget = e.target;
      fire('pointerdown', e.target, e.clientX, e.clientY, 1, e);
    }, true);
    document.addEventListener('mousemove', function (e) {
      if (mouseDown) fire('pointermove', mouseTarget || e.target, e.clientX, e.clientY, 1, e);
    }, true);
    document.addEventListener('mouseup', function (e) {
      if (mouseDown) fire('pointerup', mouseTarget || e.target, e.clientX, e.clientY, 1, e);
      mouseDown = false; mouseTarget = null;
    }, true);
  }
})();
`;

function sanitizeCss(css){
  css=css.replace(/\/\*[\s\S]*?\*\//,''); // tailwind banner
  css=css.replace(/rgb\((\d+) (\d+) (\d+) \/ ([^)]+)\)/g,'rgba($1,$2,$3,$4)');
  css=css.replace(/rgb\((\d+) (\d+) (\d+)\)/g,'rgb($1,$2,$3)');
  css=css.replace(/hsl\(([^ )]+) ([^ )]+) ([^ )]+) \/ ([^)]+)\)/g,'hsla($1,$2,$3,$4)');
  css=css.replace(/\[hidden\]:where\(:not\(\[hidden="until-found"\]\)\)/g,'[hidden]');
  css=css.replace(/:where\((\[[^\]]+\])\)/g,'$1');
  // ::placeholder unknown in Safari 10 would drop the whole rule: separate webkit rule
  css=css.replace(/input::placeholder,\s*textarea::placeholder \{([^}]*)\}/,
    'input::-webkit-input-placeholder, textarea::-webkit-input-placeholder {$1}\ninput::placeholder, textarea::placeholder {$1}');
  // inset shorthand (Safari 14.1+) -> longhands
  css=css.replace(/^(\s*)inset: ([^;]+);/gm,(m,ind,v)=>{
    const p=v.trim().split(/\s+/);
    const t=p[0],r=p[1]||p[0],b=p[2]||p[0],l=p[3]||r;
    return ind+'top: '+t+';\n'+ind+'right: '+r+';\n'+ind+'bottom: '+b+';\n'+ind+'left: '+l+';';
  });
  // gap: Safari 10.3 knows grid-gap, not gap; flex gap fallback below
  css=css.replace(/^(\s*)gap: ([^;]+);/gm,'$1grid-gap: $2;\n$1gap: $2;');
  css=css.replace(/^(\s*)row-gap: ([^;]+);/gm,'$1grid-row-gap: $2;\n$1row-gap: $2;');
  css=css.replace(/^(\s*)column-gap: ([^;]+);/gm,'$1grid-column-gap: $2;\n$1column-gap: $2;');
  css=css.replace(/^(\s*)backdrop-filter: ([^;]+);/gm,'$1-webkit-backdrop-filter: $2;\n$1backdrop-filter: $2;');
  css=css.replace(/^(\s*)filter: ([^;]+);/gm,'$1-webkit-filter: $2;\n$1filter: $2;');
  css=css.replace(/position: sticky;/g,'position: -webkit-sticky;\n  position: sticky;');
  css=css.replace(/^(\s*)(overflow(?:-[xy])?: (?:auto|scroll);)/gm,'$1$2\n$1-webkit-overflow-scrolling: touch;');
  // flex gap fallback, only where gap property itself is unknown (Safari <=11)
  const gaps=[];
  const re=/^\s*\.(sm\\:)?gap-([0-9]+(?:\\.[0-9]+)?) \{\n\s*grid-gap: ([^;]+);/gm; let m;
  while((m=re.exec(css))) gaps.push({sm:!!m[1],name:m[2].replace('\\.','.'),val:m[3]});
  let fb='\n/* Flex gap fallback for Safari 10 (gap in flexbox is Safari 14.1+). */\n@supports not (gap: 1px) {\n';
  const rules=g=>{
    const sel=(g.sm?'.sm\\:':' .').replace(' ','')+'gap-'+g.name.replace('.','\\.');
    return '  .flex'+sel+'>*+*, .inline-flex'+sel+'>*+* { margin-left: '+g.val+'; }\n'
      +'  .flex.flex-col'+sel+'>*+*, .inline-flex.flex-col'+sel+'>*+* { margin-left: 0; margin-top: '+g.val+'; }\n';
  };
  gaps.filter(g=>!g.sm).forEach(g=>{fb+=rules(g);});
  const sm=gaps.filter(g=>g.sm);
  if(sm.length){ fb+='  @media (min-width: 640px) {\n'; sm.forEach(g=>{fb+=rules(g).replace(/^/gm,'  ');}); fb+='  }\n'; }
  fb+='}\n';
  return css+fb;
}

async function main() {
  const file = path.join(__dirname, '..', 'index.html');
  let html = fs.readFileSync(file, 'utf8');

  // 1. Static Tailwind CSS from all classes present in the file.
  const generated = await postcss([
    tailwindcss({ content: [{ raw: html.replace(/<!-- compat:tailwind:start[\s\S]*?<!-- compat:tailwind:end -->/, ''), extension: 'html' }], theme: { extend: {} }, plugins: [] })
  ]).process('@tailwind base;\n@tailwind components;\n@tailwind utilities;\n', { from: undefined });
  const css = sanitizeCss(generated.css);
  const block = '<!-- compat:tailwind:start - static Tailwind CSS generated by tools/build-compat.js.\n'
    + '     Do not re-add the Tailwind Play CDN: it needs a modern browser and\n'
    + '     leaves Safari 10 on iPad4,1 unstyled. Run: npm run build:compat -->\n'
    + '<style>\n' + css + '</style>\n<!-- compat:tailwind:end -->';
  if (html.indexOf('<!-- compat:tailwind:start') !== -1) {
    html = html.replace(/<!-- compat:tailwind:start[\s\S]*?<!-- compat:tailwind:end -->/, block);
  } else if (html.indexOf('<script src="https://cdn.tailwindcss.com"></script>') !== -1) {
    html = html.replace('<script src="https://cdn.tailwindcss.com"></script>', block);
  } else {
    throw new Error('Neither compat:tailwind block nor Tailwind CDN script found');
  }

  // 2. Custom-CSS / inline-style fallbacks (idempotent).
  if (html.indexOf('height: 100vh !important; height: 100dvh') === -1) {
    html = html.replace('height: 100dvh !important;', 'height: 100vh !important; height: 100dvh !important;');
  }
  if (html.indexOf('top: 0 !important; right: 0 !important;') === -1) {
    html = html.replace('inset: 0 !important;', 'top: 0 !important; right: 0 !important; bottom: 0 !important; left: 0 !important; inset: 0 !important;');
  }
  if (html.indexOf('height: 76vh; max-height: 650px; height: min(') === -1) {
    html = html.replace('style="height: min(76vh, 650px); min-height: 450px;"',
      'style="height: 76vh; max-height: 650px; height: min(76vh, 650px); min-height: 450px;"');
  }
  html = html.replace(/(?<!-webkit-user-select: none; )(?<!-webkit-)user-select:\s*none;/g,
    '-webkit-user-select: none; user-select: none;');
  html = html.replace(/(?<!-webkit-filter:[^;]*;\s*)(^|[^\w-])filter:([^;]+);/gm,
    '$1-webkit-filter:$2; filter:$2;');
  if (html.indexOf('-webkit-optimize-contrast') === -1) {
    html = html.replace('image-rendering: pixelated;',
      'image-rendering: -webkit-optimize-contrast; image-rendering: pixelated;');
  }

  // 3. Runtime guards for APIs whose old-Safari form differs.
const patches=[
 ['entering && vp.requestFullscreen','entering && (vp.requestFullscreen || vp.webkitRequestFullscreen)'],
 ['vp.requestFullscreen().catch(() => {})',"(function(){try{var _r=vp.requestFullscreen?vp.requestFullscreen():(vp.webkitRequestFullscreen&&vp.webkitRequestFullscreen());if(_r&&_r.catch)_r.catch(function(){});}catch(e){}})()"],
 ['document.fullscreenElement && document.exitFullscreen','(document.fullscreenElement || document.webkitFullscreenElement) && (document.exitFullscreen || document.webkitExitFullscreen)'],
 ['document.exitFullscreen().catch(() => {})',"(function(){try{var _r=document.exitFullscreen?document.exitFullscreen():(document.webkitExitFullscreen&&document.webkitExitFullscreen());if(_r&&_r.catch)_r.catch(function(){});}catch(e){}})()"],
 ['audioCtx.resume().catch(() => {})',
  '(function(){ try { var _p = audioCtx.resume(); if (_p && _p.catch) _p.catch(function(){}); } catch (e) {} })()'],
 ['zone.setPointerCapture(e.pointerId);',
  'try { if (zone.setPointerCapture) zone.setPointerCapture(e.pointerId); } catch (err) {}'],
];
  for (const [from, to] of patches) {
    const guard = from.indexOf('zone.setPointerCapture') === 0 ? 'if (zone.setPointerCapture)' : to;
    if (html.indexOf(guard) === -1 && html.indexOf(from) !== -1) html = html.split(from).join(to);
  }

  // 4. Transpile the game script (the last <script>) to Safari 10.1.
  const start = html.lastIndexOf('<script>');
  const end = html.lastIndexOf('</script>');
  if (start === -1 || end < start) throw new Error('main script not found');
  const js = html.slice(start + '<script>'.length, end);
  const out = babel.transformSync(js, {
    presets: [['@babel/preset-env', { targets: { safari: '10.1' }, modules: false }]],
    compact: false, comments: true, retainLines: true, configFile: false, babelrc: false
  }).code.replace(/^\s+/, "").replace(/\s+$/, "");
  html = html.slice(0, start) + '<script>\n' + out + '\n' + html.slice(end);

  // 5. Polyfill shim, immediately before the game script.
  const polyTag = '<script data-compat-polyfill>\n' + POLYFILL + '</script>';
  if (html.indexOf('<script data-compat-polyfill>') !== -1) {
    html = html.replace(/<script data-compat-polyfill>[\s\S]*?<\/script>/, polyTag);
  } else {
    const mainStart = html.lastIndexOf('<script>');
    html = html.slice(0, mainStart) + polyTag + '\n' + html.slice(mainStart);
  }

  fs.writeFileSync(file, html);
  console.log('index.html regenerated:', html.length, 'bytes (static CSS', css.length, 'bytes)');
}

main().catch(function (err) { console.error(err); process.exit(1); });
