# PixelMon Craft — 無限地圖 Chunk Streaming

Base: `pixelmon-craft-dynamic.html` / dynamic procedural world version. This revision is still a single-file game. No new runtime dependencies, save schema or capture probability changes.

## Architecture

- Coordinates are signed, with no artificial world-edge clamp. Each chunk is 640 × 640 world units (10 × 10 tiles). A random session seed and integer chunk coordinates determine its initial terrain, biome, river, bridge, obstacles and chest positions. Negative coordinates use floor division. Adjacent river chunks share the same water elevation/width; one river row every three chunk rows, randomly selected phase and local height. Each river chunk has its own protected bridge. The camp at (800, 840) is always dry. Grass, sand and ruin tile patterns are seeded; 72-unit boundary corridors and protected paths/bridge approaches prevent obstacle overlap at chunk seams.
- Chunk metadata streams according to the logical viewport, with at least a 1024-unit radius in each axis and at least 320 units beyond the visible half-extent. Chunk metadata is generated only when these bounds change, not on every frame. Typically 16–25 chunks fit the 2048 × 2048 prefetch square on an iPad-size viewport. A very large screen uses a larger viewport-dependent bound, independent of total distance explored. Unloaded chunks release metadata and cached texture backing stores. Collision queries look up one chunk and at most five local solid obstacles (36-unit maximum collision radius, protected seams). No global-world collision scan.
- Terrain textures are generated only for visible chunks, with at most one additional speculative build per rendered frame. Speculative prewarming favors the movement direction and runs again when the camera moves sufficiently. Cache evicts non-visible entries and explicitly sets released canvas dimensions to 1 × 1. Normal budget: 10 terrain canvases in lite mode, 12 high, increased only for exceptional viewport sizes if needed to cover visible chunks. Lite terrain textures are 320 × 320 (50% resolution; pixel-art nearest-neighbor), high 640 × 640. Ten lite texture backing stores total about 3.91 MiB of raw RGBA pixels vs 5.49 MiB for the previous 1200 × 1200 lite terrain canvas (not total WebKit/GPU memory). Cached local radar background is at most 160 × 160 pixels. Live canvas adaptive render scale remains 75% → 60% → 50%, with 30 FPS lite / 60 FPS high targets. High retains animated water and fireflies.
- Up to 5 trees/rocks and 2 chests per active chunk. One safe off-screen obstacle relocation every 3–5 seconds where feasible. Initial obstacle layouts regenerate from seed after a chunk has been unloaded; off-screen relocations are intentionally transient. Wild letter monsters remain a bounded local population, target 20 plus one emergency quest slot. Far-away monsters and drops are transient, retired on unload; current required letters are replenished near the hero, preferentially on the same riverbank. Ordinary periodic monster refresh remains 1.5–2.5 s, accelerated when the active chunk window changes. No frame-by-frame population generation. Capture and hidden-tab behavior retain previous pause rules.
- Chest positions use deterministic slot IDs (chunk x, y, slot). A fixed 64 KiB, four-hash Bloom ledger records opened slots for the adventure, so an opened chest does not return after unloading. It cannot forget marked slots; collisions can suppress an unopened chest after extremely long sessions, rather than growing memory without limit. New adventures reset the seed and ledger. No persistent across-session world save was added. Existing coin, card and learning progress save rules are unchanged. Exiting an adventure disposes the session; delayed capture/respawn callbacks ignore abandoned sessions.
- Local radar follows the player, shows the surrounding 1600 × 1600 units, loaded terrain/river/bridge, chests and monsters, with current signed chunk coordinates below it. No attempt to draw the entire world. Distant fainting returns the player and pet to camp and immediately streams its surroundings.

## Verification

`tools/chunk-streaming-smoke.py` and `tools/chunk-streaming-results.json` reproduce the Chromium 144 test (1024 × 768 viewport, iPad user-agent, 2× device scale). External web requests blocked during smoke test. All assertions passed and no page errors were observed.

| Test | Observed result |
|---|---|
| 50 seeds × 49 chunks | 2,450 distinct initial obstacle layouts; deterministic same-seed reconstruction; all 3 biomes |
| Cross-chunk water seams | 875 river seams consistent |
| Bridge walkability | 46,375 sampled points pass; actual physics crossed a negative-coordinate bridge; blocked at adjacent water |
| Collision checks | 24,500 seeded points agree with local brute force |
| Simulated normal movement | 180 seconds / 5,400 physics steps; X 800 → -20,620 → 800 |
| Additional streaming sweep | 300 far-separated repositionings across four quadrants; test repositionings are not normal movement |
| Streaming totals | 5,140 generated; 5,124 evicted; 16 remaining |
| Peak during sweep/walk | 20 active chunks, 10 lite textures, 20 monsters, 86 obstacles, 40 chests |
| Dynamic refresh | 45 obstacles and 156 monsters refreshed, off-screen ordinary spawns checked |
| Quest availability | 482 local target checks; 52-letter synthetic quest progressed through every letter |
| Chest revisit | Actual attack marks the chest; unload/reload does not respawn opened slot |
| Cache lifecycle | Stable camera stops generating textures; quality change releases old backing stores; leaving adventure releases terrain and screen canvas |
| Other game regression | Correct/wrong attack, touch joystick, keyboard, ball throw, capture pause, next quest, remote faint/camp return, quality switch, 243-card paginated dex |

### Illustrative performance comparison

| Metric | Prior dynamic world | Chunk streaming |
|---|---:|---:|
| Initial active monsters | 20 | 20 |
| Initial active obstacles | 27 | 57 |
| Instrumented Canvas calls/frame | 154 | 121 |
| drawImage calls/frame | 62 | 44 |
| Screen Canvas resolution | 744 × 437 | 744 × 437 |
| Median render microbenchmark (ms/frame, five batches) | 0.368 | 0.158 |

The scenes differ (seeded geometry and viewport positioning), and the microbenchmark is noisy, measures JS/Chromium workload, and is not complete frame time or an iPad GPU benchmark. The live cadence indicator showed 29 FPS at 75% in the final run. Previous iteration's median was higher, so do not interpret this single microbenchmark as proof of a device-level speedup. The bounded cache and metadata results are stronger evidence of controlled resource use. `tools/chunk-preview.png` is the Chromium screenshot.

## Deployment and limitations

Replace the previous `index.html` or apply the accompanying patch **against the dynamic-world version**. No GitHub changes were made. Use a supported Node version, install dependencies and run `npm run build:compat` before deploying to the oldest Safari versions. The JavaScript syntax was checked with Node; the npm compatibility build and physical iPad Safari/WebKit tests were not performed (existing package requirements and unavailable dependencies). Do not treat the desktop results as real-device FPS measurements. No mathematical guarantee of infinite numeric precision is made; there is no fixed gameplay map boundary. The world/loot ledger is session-only; initial geography is stable on revisit, but dynamic obstacles and monsters may change. Extremely large coordinates are constrained by JavaScript numeric precision and 32-bit hashing, far beyond normal play. For iPad acceptance, test 10–15 minutes including repeated bridge crossings, screen orientation/fullscreen changes, capture, returning to camp, and navigating back to previously visited chests; check sustained FPS and memory in Safari Web Inspector.

`DYNAMIC-WORLD.md`, `PERFORMANCE.md`, and their test scripts/results describe earlier versions; they are historical and are not current chunk-streaming tests.

Reproduce the current test:

```sh
pip install playwright
playwright install chromium
python tools/chunk-streaming-smoke.py index.html --baseline /path/to/dynamic-world/index.html
```

Optional `--chromium /path/to/chromium`; omit `--baseline` to run current regression alone.
