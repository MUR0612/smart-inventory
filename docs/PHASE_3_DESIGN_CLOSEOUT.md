# DCMS — Phase 3 Design Closeout

日期：2026-12-23　授權：Engineering Order DF-01（文件與設計封存）、DF-01-CLOSEOUT（文件對齊與本機 Commit）。決策紀錄：[DECISIONS.md](DECISIONS.md) P3-01 至 P3-04。設計基線：[DESIGN_BRIEF.md](DESIGN_BRIEF.md)「Phase 3 產品設計基線」。

## 1. 狀態

| 項目 | 狀態 |
|---|---|
| Product Design | CLOSED |
| Compatibility Assessment | CLOSED |
| Batch 01 | CLOSED / PASS WITH FINDINGS |
| Batch 02 | CLOSED / PASS WITH FINDINGS |
| D1–D17 | APPROVED |
| DF-01 Design Baseline Freeze | CLOSED / PASS WITH FINDINGS（Product Owner 已接受） |
| Design Baseline | Frozen；依 D17 以本機 Commit 保存（含本文件的 Commit），未 Push、未 Merge |
| CA-01 | Contract Alignment CLOSED — PASS WITH FINDINGS（2026-12-23，P3-07）；後端由 Phase 3 Batch 01 實作（P3-10），前端 NOT STARTED |
| CA-02 | 架構分析 ACCEPTED（P3-08）；Contract Alignment APPROVED / DOCUMENTED（P3-09）；實作 NOT STARTED / NOT AUTHORIZED |
| Phase 3 Development Plan | [PHASE_3_DEVELOPMENT_PLAN.md](PHASE_3_DEVELOPMENT_PLAN.md) |
| Frontend Implementation | NOT STARTED / NOT AUTHORIZED |

PASS WITH FINDINGS 僅適用於設計原型。結案不代表 DESIGN_BRIEF 原訂 Visual Design Gate 的全部證據已齊備：三語版面、無障礙註記與指定視窗尺寸沒有完整證據（B01-F01、B01-F09、B02-F03、B02-F05）。

## 2. 原型基線

| Batch | 版本 | 本機副本 |
|---|---|---|
| 01 | `1798021748-39a8` | `D:\DCMS-Design\Batch01\` |
| 02（含 Batch 01 的合併版） | `1798025341-2972` | `D:\DCMS-Design\Batch02\` |

原型：<https://claude.ai/artifact/UwyJiibQPfEM9xx6FzgqwW>（僅擁有者可開啟）。封存清單：`D:\DCMS-Design\Phase3-Design-Baseline\ARCHIVE_MANIFEST.md`。原型與截圖不放入 Repository。

2026-12-23 封存檢查時線上版本號為 `1798025662-8a59`；21 個原型檔案與 `1798025341-2972` 的本機副本雜湊相同，版本號遞增原因未查明。內容雜湊一致不代表原型在各執行環境的呈現與互動已驗證。本機原始檔需要 Claude Design 執行環境才能呈現。

**證據限制**
- Batch 01 線上舊版本 `1798021748-39a8` 未重新驗證。
- Yeji 審查用的 8 張與 18 張 PNG 未能逐一指認。
- Visual Design Gate 的三語版面與無障礙證據不完整。
- 原型不是正式產品功能驗收。

## 3. 證據（既有回報，DF-01 未重新執行）

| 來源 | 回報內容 | 證據種類 |
|---|---|---|
| Batch 01 | 品牌交叉篩選與同步通過 | 元件邏輯檢查 |
| Batch 01 | Standard／Compact 有原型支援 | 原型、靜態截圖 |
| Batch 01 | 完全重複與疑似重複流程通過；Revision Conflict 僅模擬 | 模擬檢查 |
| Batch 01 | 三語不完整；實際封面圖片未實作；線上原型實際點擊未驗證 | 缺口 |
| Batch 02 | 邏輯檢查 99 項通過 | 元件邏輯檢查（Node） |
| Batch 02 | 滑鼠點擊 31 項通過 | 自製替身執行環境，非 Artifact 環境 |
| Batch 02 | Artifact 環境可呈現 19 個版面 | Artifact 渲染（唯讀） |
| Batch 02 | Batch 01 回歸仍有 1 個已知誤報 | 元件邏輯檢查 |
| Batch 02 | Artifact 實際互動、Compact 新頁面、鍵盤焦點、讀屏未驗證；新頁面僅繁中 | 缺口 |
| Yeji 審查 | Batch 01：8 張靜態 PNG；合併版：18 張靜態 PNG | 靜態截圖審查 |

以上都不是正式產品測試。

## 4. Findings Register

「#n」為 `D:\DCMS-Design\Batch01\CLOSEOUT.md` 的原編號。

| ID | Finding | 後續處理 | 原編號 |
|---|---|---|---|
| B01-F01 | 英日文翻譯不完整 | Localization | #1 |
| B01-F02 | 尚無實際封面圖片 | Cover Image Engineering（EXT-01） | #2 |
| B01-F03 | 淺色 Garage 長車名與裝飾重疊 | Frontend Layout | #5 |
| B01-F04 | 改裝品牌與改裝狀態示範資料語意待確認 | Domain Semantics／Test Fixtures | #6 |
| B01-F05 | 圖片載入失敗時缺少移除入口 | Cover Image Engineering | #3 |
| B01-F06 | Revision Conflict 最新資料處理不足 | Conflict Handling | #4 |
| B01-F07 | 正式品牌 Logo 素材未導入（含授權、部署） | Asset Management | #12 |
| B01-F08 | 實際 Artifact 互動未獨立驗證 | Integration Testing | #7 |
| B01-F09 | 無障礙（焦點、讀屏、200% 縮放）、窄螢幕與行動版面未驗證 | Accessibility／Frontend Testing | #8 |
| B01-F10 | 一張匯出的 Overview PNG 顯示表格畫面，原因未查明 | Evidence Review | #9 |
| B01-F11 | 字型使用 Windows 內建 Bahnschrift，其他平台替代字型未定 | Asset Management | #19 |
| B01-F12 | 品牌釘選與收合是否保存、「全部品牌」品項數統計待確認 | Engineering Contract Alignment | #13、#14 |
| B02-F01 | 改裝品牌 API 篩選缺口 | Engineering Contract Alignment（EXT-03） | — |
| B02-F02 | 原型匯入步驟配置與正式契約不同（契約把策略放在預覽步驟） | Frontend Contract Alignment（D12） | — |
| B02-F03 | 新工作區尚未完整三語化 | Localization | — |
| B02-F04 | 新工作區 Compact 未驗證 | Frontend Testing | — |
| B02-F05 | 鍵盤焦點及讀屏未驗證；原型未做對話框焦點限制與歸還 | Accessibility | — |
| B02-F06 | 替身環境與 Artifact 環境的證據差異 | Integration Testing | — |
| B02-F07 | Batch 01 回歸檢查已知誤報（`{{ true }}`／`{{ false }}` 字面值） | Evidence Review | — |
| B02-F08 | 原型每頁預設 25 筆，API 預設 50 | Frontend Contract Alignment | — |
| B02-F09 | 匯入工作階段逾時與上限、逐列套用欄位變更未在原型呈現 | Frontend Contract Alignment | — |
| B02-F10 | 原型導覽名稱（基礎資料、匯入與匯出）與 DESIGN_BRIEF 術語表（分類管理、資料交換）不同 | D14 已裁定產品介面名稱；正式術語表與規格更新：CA-01 | — |

原 CLOSEOUT 其他項目的去向：#10→B02-F01；#11（改裝品牌清單維護來源）→EXT-03；#15→EXT-02；#16→EXT-01；#17（購入資訊無欄位）→V1.0 排除，不處理；#18（視覺方向決策紀錄）→已由 D5 處理。

未驗證項目不等於已確認的功能缺陷。

### CA-01 契約處理方向（2026-12-23）

上表原文與證據保留。CONTRACT ADDRESSED 只表示契約已有方向，不代表已修復或驗收通過。

| Finding | 狀態 | 契約處理與尚缺 |
|---|---|---|
| B01-F04 | CONTRACT ADDRESSED（部分） | 改裝品牌與自行改裝獨立；示範資料與 Test Fixtures 未處理 |
| B01-F07 | CONTRACT ADDRESSED（部分） | 本機靜態素材與文字替代；素材與授權仍缺 |
| B01-F12 | CONTRACT ADDRESSED | 品項數由分類清單與 GET /tuners 的 model_count 提供；釘選依 D20 |
| B02-F01 | CONTRACT ADDRESSED | AMD-08；後端已實作並驗收（Phase 3 Batch 01，D28），介面未實作 |
| B02-F02 | CONTRACT ADDRESSED | 依 DATA_EXCHANGE 五步驟；前端未實作 |
| B02-F08 | CONTRACT ADDRESSED | 每頁預設 50；原型未改 |
| B02-F09 | CONTRACT ADDRESSED | 逾時、上限與 apply_changes 列為前端要求及 AC-UI-15；未實作 |
| B02-F10 | CONTRACT ADDRESSED | 正式文件術語依 D14、D22；介面未實作 |

其餘 Findings 去向不變。

### CA-02 契約處理方向（2026-12-23）

| Finding | 狀態 | 契約處理與尚缺 |
|---|---|---|
| B01-F02 | CONTRACT ADDRESSED | EXT-01：API_SPEC AMD-09、DATA_MODEL「Cover images」；後端已於 Batch 02 實作（未驗收），前端未實作 |
| B01-F05 | CONTRACT ADDRESSED | 載入失敗時提供更換及移除（DESIGN_BRIEF「CA-02 封面照片契約」、AC-01-17）；原型未改，前端未實作 |

兩項都沒有修復或驗證。其餘 Findings 去向不變。

## 5. 已核准、待工程契約的產品需求

只記錄需求與缺口；不決定儲存架構、資料表、API 路徑、參數格式或 Migration。

**EXT-01 — Cover Image Management（D4）**：單張封面照片；上傳、讀取、更換、移除；安全驗證與持久化；備份還原一致性；圖片失敗替代呈現。缺口：REQUIREMENTS 排除照片管理；後端沒有圖片功能。CA-02：Contract Approved / Not Implemented（API_SPEC AMD-09；D23–D27）。

**EXT-02 — Collection Statistics（D6）**：以實體持有數量統計已核准的收藏分布（原型示範：真車品牌、模型製造商、比例、品牌來源國），排除非持有數量，語意與 Overview 一致。缺口：`GET /overview` 只有總量，沒有分布。CA-01：Contract Approved（API_SPEC AMD-07）；後端已實作，前端未實作。

**EXT-03 — Tuning Brand Filtering（D11）**：改裝品牌篩選、與真車品牌交叉篩選；列表、Garage、分頁、總數與篩選匯出一致。缺口：`GET /models` 與匯出沒有改裝品牌參數；改裝品牌清單來源未定。CA-01：Contract Approved，後端已實作，前端未實作（API_SPEC AMD-08；清單來源為資料庫現有 tuner 值）。

**其他待對齊文字**（CA-01）：REQUIREMENTS 的 UI-01（presentation home）與 NFR-08（automotive archive）仍是舊設計方向，與 D5、D15 及 DESIGN_BRIEF 的 Phase 3 基線不一致；正式術語表與工程規格尚未採用 D14 名稱。

CA-01 已於 2026-12-23 對齊上述 UI-01、NFR-08 與介面術語；封面照片仍屬 CA-02（同日已對齊，P3-09）。

### 後續分批（D16；下表範圍照原裁定，CA-01、CA-02 現況見第 1 節）

| 批次 | 範圍 | 對應 Findings |
|---|---|---|
| CA-01 — Core Query & Contract Alignment | EXT-02、EXT-03；查詢、篩選、分頁、總數、匯出一致性；Motorsport 需求與介面術語對齊；保留 DATA_EXCHANGE 匯入契約 | B01-F12、B02-F01、F02、F08、F09、F10 |
| CA-02 — Cover Image Architecture | EXT-01：儲存架構、圖片 API、驗證與安全限制、品項刪除／合併與照片生命週期、備份還原一致性、相容性與 Migration 評估 | B01-F02、F05 |
| Phase 3 Development Plan（CA-01、CA-02 之後） | 在地化、版面、無障礙、前端與整合測試、素材、版本衝突處理 | 其餘 Findings |

D15 對 ADR-068 僅部分取代，範圍見 DECISIONS。

## 6. 仍然有效的安全限制

以 [PROGRESS.md](PROGRESS.md) 與 [DECISIONS.md](DECISIONS.md) ACC-01、ACC-05 為準。設計結案沒有修復任何安全 Finding。

- 真實資料前：後端必須拒絕還原前的舊 Merge Preview，包含 tag ID 被重用的情境（Codex A1，未修復）。
- 真實資料前：修補 MySQL image 並重新掃描。
- 真實資料前：重做 Git 交付範圍外的真實資料排除檢查（ACC-01 B-2）。
- 還原或切換資料庫後，重新載入所有 DCMS 頁面。前端清除狀態或重新載入提示不構成 A1 的後端修復。
- 對外發布前：ACC-01 B-3 其餘部分（application image、作業系統套件）。
- 封面照片也是真實收藏資料，適用上述全部限制。
- Phase 3 只用合成資料。真實資料導入未授權；對外發布未授權。

## 7. 停止點

D17 授權一次本機 Commit（僅 DESIGN_BRIEF、DECISIONS、本文件、PROGRESS 四檔）；不含 Push、Merge，也不構成對先前 `main`／`origin/main` 變動的追認。Commit 後停止，等待 Frank 與 Yeji 確認；CA-01、CA-02 與任何實作需另行授權。
