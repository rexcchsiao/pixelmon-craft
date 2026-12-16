# PixelMon Craft — 舊款 iPad 效能優化與驗證報告

## 1. 審查範圍

基準：使用者提供的 `pixelmon-craft-main.zip`，Git archive commit
`a95c3a0c5b54292dcb6b873acf41466f884fd38a`。
已檢查 `index.html`（UI、資料、Canvas 2D、冒險、收服、圖鑑、存檔）以及
`tools/build-compat.js`、`package.json`、`package-lock.json`、`README.md`。
此專案是單一 HTML 的 Canvas 2D 英文單字遊戲，不是 WebGL/Three.js。
此次不改資料表、戰鬥機率、裝備數值、存檔格式或字庫；未新增執行期依賴。

## 2. 原始熱點與修改

| 優先級 | 原始碼位置 | 原版問題 | 本次修改 |
|---|---|---|---|
| P0 | `renderOpenWorldCanvas` | 每幀依視野畫數百塊地磚、重畫河流橋樑邊界 | `getAdventureTerrain`：以單張離屏快取預繪 1600×1600 世界靜態地形，每幀只 blit 可見矩形；流暢模式快取為 1200×1200 |
| P0 | `renderOpenWorldCanvas` | 所有樹、怪獸、寶箱、掉落物、浮字、粒子、螢火蟲進入繪圖迴圈 | 可視矩形與邊緣緩衝裁切；小地圖與物理仍包含全世界物件 |
| P0 | `adventureGameLoop`、`resizeAdventureCanvas` | 每次 rAF 重畫；收服時也重畫背景 | 30/60 FPS 目標，畫布解析度和邏輯世界尺寸分離；收服時只繪一次背景；頁面隱藏時不繪圖或推進物理；恢復時間基準 |
| P0 | `.ps-hud-glass`、Canvas vignette | 動態背景 blur、全畫面漸層混合 | 流暢模式關閉即時 backdrop blur、暗角、螢火蟲與動畫水紋（保留靜態水紋），高畫質保留 |
| P1 | `ensureAdvVisualAssets` | 84 個小型野生怪物/寵物 sprite canvas | 合併 240×140 sprite atlas，釋放暫存畫布 |
| P1 | `renderOpenWorldCanvas` | 逐怪物重建文字、圓角標籤與陰影 | 52 個字母/鎖定狀態的 lazy label atlas，字母增為 15px、陰影快取；低效能模式的受傷提示使用透明度而非 filter |
| P1 | `isWalkablePoint`、`findTargetMonsterInAttackCone`、`updateOpenWorldPhysics` | 距離比較大量使用 `Math.hypot`，每幀重建裝備 stats；搖桿反覆寫 DOM | 等價平方距離比較，必要時才開根號；裝備 ID cache、搖桿矩形與位移變更快取、小步長物理更新 |
| P1 | `spawnBurstParticles` | 裝飾粒子無上限 | 流暢模式粒子數量減半、上限 96；高畫質上限 240。不影響掉落物或技能 |
| P1 | `renderDexGrid`、`monsterSpriteCache` | 243 個或更多卡片畫布一次建立、sprite cache 無上限 | 每頁 48 張、上下方翻頁、離開時釋放畫布；128 個 sprite LRU cache |
| P2 | `getAllUniqueWords` | HUD/圖鑑/戰鬥重複掃描、複製字庫 | 字庫去重結果快取；匯入、新增、替換卡匣及還原時重新計算；學習進度不快取 |
| P2 | `startCaptureRingLoop` | 投球後仍持續空轉 rAF | 投球判定開始或結束即停止光圈迴圈 |

額外記憶體取捨：地圖快取流暢模式的 RGBA 像素約 5.49 MiB，高畫質約
9.77 MiB（不含瀏覽器內部複本）；離開冒險明確將畫布尺寸重設為 1×1。
圖集和字母快取的記憶體有固定上限。無法將這些數字等同於實體 iOS RSS 或 GPU 記憶體。

## 3. 實測數據（非實體 iPad）

Chromium 144.0.7559.96 / Playwright，1024×768 viewport，DPR 2，iPad UA、
touch enabled；固定亂數種子 12345、相同 17 怪獸、23 樹、16 寶箱和字庫。
停用外部網路字型、模擬 localStorage，不碰觸使用者存檔。快取預熱 10 次；
對主遊戲 Canvas 的 19 種 API 進行一次逐幀計數；每組 60 次連續 render，
執行 5 組並取中位數，每組末尾讀取 1 pixel。計數不是 GPU driver draw calls；
時間包含 JS、Canvas 指令提交和部分讀回，非實際顯示 frame time。

| 指標 | 原版 | 優化流暢模式 | 差異 |
|---|---:|---:|---:|
| 每幀受測 Canvas 方法呼叫 | 874 | 152 | -82.6% |
| `drawImage` 呼叫 | 255 | 67 | -73.7% |
| `fillRect` 呼叫 | 157 | 36 | -77.1% |
| `beginPath` 呼叫 | 123 | 4 | -96.7% |
| `fillText` 呼叫 | 17 | 0 | 快取後為 0 |
| 主 Canvas backing store | 992×583 | 744×437 | 像素 -43.8% |
| 模擬場景 render 微基準中位數 | 0.907 ms | 0.238 ms | 約 3.8 倍（不可外推實機） |
| 一次存在於圖鑑 DOM 的卡片 Canvas | 243 | 最多 48 | -80.2% |
| 測試收服階段背景繪圖 | 原版每 rAF 執行 | 全程 1 次 | 背景凍結 |
| 流暢模式實際 rAF render cadence | 未測 | 約 30 FPS | 目標達成於 Chromium |

`tools/perf-results.json` 保存最後一次測試的原始數據，
`tools/perf-smoke.py` 可重現比較及回歸測試。

## 4. 驗證結果

- Node JS syntax check：通過。
- Chromium 頁面初始化、冒險實際 rAF、鍵盤移動、觸控 Pointer Event 模擬、
  正確字母攻擊、錯誤字母扣血、收服光圈、投球判定、背景凍結、下一任務恢復：通過。
- 高畫質切換：100% backing scale，世界邏輯寬度不變。
- 圖鑑所有分頁：48+48+48+48+48+3=243 張，無遺失；切換篩選重設第一頁；
  sprite cache 最大 128；離開釋放畫布。
- 兩版本未觀察到 JavaScript pageerror。
- 環境只提供 Chromium，沒有實體 iPad Air、iOS Safari 或 WebKit；未驗證實機的 GPU、
  長時間過熱、記憶體回收、旋轉與瀏覽器全螢幕行為。觸控測試是事件模擬。
- 原有 `npm ci --offline` 失敗（缺少未快取的 `verkit` 等依賴，且目前 Node 22.16.0
  低於既有 Babel 8 要求的 22.18.0）；未執行完整 `npm run build:compat`。
  本次直接修改已內嵌 CSS 和相容 shim 的 HTML，沒有新增 Tailwind utility 或現代語法依賴。
  Safari 10 相容性仍需實機驗證。

## 5. 實機驗收與部署

1. 保留原本的 `index.html`（或從基準 commit 建立分支），備份遊戲存檔。
2. 使用優化版 `index.html` 替換原版並部署到相同的網域與路徑，重新整理 Safari。
   存檔 key 和格式未變；若改網域，需使用遊戲內建存檔轉移。
3. 在 iPad 進入開放世界，預設應顯示「流暢模式」。等待約 2 秒即可看到渲染 FPS 和解析度比例。
   持續低於 26 FPS（兩個 2 秒量測窗）時會降至 60%，再降至 50%；避免在上下門檻間震盪。
   可手動切到高畫質，再切回流暢模式重設 75%。設定獨立保存在 localStorage。
4. 比較同一裝置、同一方向、相同遊戲場景：移動、連續攻擊、寶箱、雷達、收服、
   橫直向切換、全螢幕與圖鑑；至少連續遊玩 10–15 分鐘。首要目標是穩定接近 30 FPS，
   並維持字母可讀性、輸入反應和存檔完整。顯示 FPS 為 render cadence，不代表 GPU 完成時間。
5. 若舊裝置仍低於 26 FPS 或有持續卡頓，請記錄機型、iOS 版本、模式、解析度、FPS、場景。
   使用 Mac Safari Web Inspector 的 Timelines/Rendering/JavaScript CPU profile 進一步定位。

## 6. 剩餘風險與後續優化（未擅自變更）

- `saveState` 每次拾取道具仍同步 `JSON.stringify` 全部存檔並寫 localStorage；巨大自訂字庫
  可能造成停頓。此次保留立即存檔語意，避免意外關頁遺失獎勵。若實機 profile 指向此處，
  下一階段可獨立儲存字庫與進度、或加入具有 pagehide flush 的安全批次寫入。
- 題庫排序和 `updateHud` 的進度掃描在超大型題庫仍為 O(n)；字庫去重已快取，若需要可增加
  明確失效機制的 incremental progress counters。
- 高畫質仍保留 `ctx.filter`、水紋、暗角及模糊效果；舊 iPad 建議使用流暢模式。
- 物理時間步進在極低 FPS 時最多補償 100ms；仍可能出現嚴重掉幀時的時間放慢，避免長暫停後穿越障礙。
- 遊戲採用單檔 inline script 架構，後續若持續擴張，建議拆分 render/simulation/storage 模組並加入
  真正 WebKit 測試矩陣；此次未大規模重構，以降低部署風險。

GitHub 原始專案未寫入任何 branch/commit/PR；交付內容為本地可套用的版本與 patch。
