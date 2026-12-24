# DCMS V1.0 — Claude Design brief
Status: Phase 3 product design baseline recorded 2026-12-23 (DF-01, DECISIONS P3-01/P3-02; D14–D17: P3-03/P3-04); CA-01 query contracts approved and documented 2026-12-23 (P3-05, P3-06), server side implemented in Phase 3 Batch 01, frontend not; cover image contract (CA-02, EXT-01) approved and documented 2026-12-23 (P3-08, P3-09), server side implemented in Phase 3 Batch 02, frontend not; frontend foundation implemented in Phase 3 Batch 03 (2026-12-24, D36, accepted D37), workspaces authorized (D41). Original V1.0 brief (freeze FREEZE-01, ADR-065–107) is kept below.

## Phase 3 產品設計基線（2026-12-23，DF-01）

本節是 Product Owner 核准的產品設計基線（[DECISIONS.md](DECISIONS.md) P3-01 至 P3-04；結案紀錄：[PHASE_3_DESIGN_CLOSEOUT.md](PHASE_3_DESIGN_CLOSEOUT.md)）。

**效力與限制**
- 產品設計方向以本節為準；與下方「原 V1.0 Design brief」衝突時，依「取代關係」表處理。
- 本節不是工程契約。CA-01 與 CA-02（封面照片）範圍已對齊 REQUIREMENTS 與 API_SPEC；CA-01 與 CA-02 後端已實作（Phase 3 Batch 01、02）；前端已於 Batch 03、04 實作，Batch 04 待驗收；驗收前不得當作已支援。
- 核准的是設計原型，不是實作。Frontend Foundation 已實作並驗收（D36、D37，Batch 03）；七個工作區的完整流程已實作，待驗收（D41，Batch 04）。

### 取代關係

| 原文或原決策 | 現行基線 | 關係 |
|---|---|---|
| Premium editorial automotive / luxury-site 方向、Automotive Archive（ADR-066、ADR-098 的設計語言部分） | Automotive Workspace — Motorsport | Superseded |
| 獨立 DCMS 品牌、原創版面、合法本機素材（ADR-098 的品牌部分、ADR-106） | 不變 | Retained |
| ADR-068「首頁採品牌展示風格」：原首頁品牌展示風格，及與核准 Motorsport Overview 不一致的視覺呈現方式（D15） | 收藏概況工作介面 | Partially Superseded |
| ADR-068 其餘部分：資料頁專業工作介面、仍有效的收藏資訊呈現需求與品牌相關資訊需求、其他未被新裁定取代的內容（D15） | 不變；品牌快速篩選依核准原型配置於 Collection 與 Wishlist | Retained |
| 下方術語表的 Catalog「分類管理」、Data Exchange「資料交換」（產品介面名稱，D14） | Catalog「基礎資料」、Import / Export「匯入與匯出」；日文「マスタデータ」「インポート／エクスポート」（D22，取代「分類管理」「データ交換」） | Superseded |
| 「no model photo feature V1.0」 | 單張封面照片（D4） | Superseded；工程契約已核准，後端已實作、前端只能顯示（EXT-01，API_SPEC AMD-09） |
| 先提 2–3 個視覺概念（ADR-099） | 依 Product Owner 指定的 Motorsport 方向完成；本紀錄不宣稱曾提出 2–3 個概念 | 歷史紀錄保留 |

### 產品定位

Local-first, database-centric collection management application：本機優先、以資料庫為核心的個人模型車收藏管理應用程式。不是電子商務網站、汽車品牌展示網站、多租戶 SaaS、商業 ERP 或遊戲化收藏平台。

設計優先順序：資料正確性 → 操作效率 → 資訊可讀性 → 長期使用舒適度 → 汽車收藏文化與視覺識別。

### 視覺識別：Automotive Workspace — Motorsport

- Night Motorsport（黑紅深色，預設）、Factory Racing（白紅淺色）。
- 石墨灰與碳纖維元素、紅色賽車識別線、適度斜切圖形；標題、按鈕、資料表、卡片設計一致。
- 隱藏式導覽；Standard（預設）／Compact 資料密度。
- 視覺參考為封存原型。原型未確認的精確 Design Tokens、字型與元件尺寸不得自行發明。
- 不新增裝飾性速度表、轉速表、遊戲化功能或大量動畫。

### 語言

繁體中文（預設）、English、日本語。品牌、車款、模型製造商與使用者輸入資料保留適當原文。原型只有部分翻譯，不代表三語工程已完成。

**產品介面術語（D14、D22）**

| English | 繁體中文 | 日本語 |
|---|---|---|
| Catalog | 基礎資料 | マスタデータ |
| Import / Export | 匯入與匯出 | インポート／エクスポート |

取代下方術語表的「分類管理」「資料交換」及其日文。只涉及產品介面術語，不要求重新命名後端模組、API、資料表、類別或檔案。

### 各工作區

**Overview**：收藏實體持有總數、不重複持有品項數、待到貨模型數量、願望品項數、收藏分布（以實體持有數量為基礎）、近期新增、快速新增、搜尋與匯入入口。不顯示支出、價格趨勢、市場估值。分布為真車品牌、模型製造商、比例、品牌來源國（EXT-02：後端已實作、前端未實作，API_SPEC AMD-07）。API 回傳完整分布，前端控制收合與展開，比例以完整分布的總量計算。四項主要統計依序取 owned_quantity_total、owned_item_count、preorder_quantity_total、wishlist_item_count。近期新增依 created_at（紀錄建立時間，不是購入日期）。

**Collection**：Table／Garage View；搜尋、篩選、排序、分頁；可調整顯示欄位；Standard／Compact；側邊快速預覽與完整詳情頁；單一表單、三層漸進展開；Save 與 Save & Add Another；Product Code 在詳細表單選填、日常操作隱藏；單張封面照片，無照片或載入失敗時顯示替代銘牌。隱藏 Product Code 不代表刪除欄位或修改 Identity Key；編輯時未操作的 Product Code 不得被清除。

**Visual Brand Filter**：真車品牌與改裝品牌快速篩選，位於搜尋及精確篩選列下方；常用品牌快速入口、全部品牌展開與搜尋、區域可收合；Logo 加名稱，無 Logo 時用文字或縮寫；與既有篩選器共用狀態；Table／Garage 切換保留條件；兩維度交叉篩選。改裝品牌篩選（EXT-03：後端已實作、前端未實作，API_SPEC AMD-08）由伺服器執行，不得把目前分頁的前端過濾當成伺服器端篩選。名稱比對忽略大小寫，全形與半形、平假名與片假名視為同組，保留重音與清濁音差異（D18）；候選分組與篩選採同一規則，已在 MySQL 8.4 驗證。新增與編輯表單提示既有改裝品牌名稱，保留自由輸入（D19）。改裝品牌釘選僅當次 Session 有效（D20）。不提供「未填改裝品牌」篩選（D21）。Logo 採合法本機靜態素材，缺少或載入失敗時用文字；素材來源與授權待確認。不新增 Logo 上傳管理。

**Pre-orders**：僅 Table View、僅 Active；新增、部分到貨、全部到貨、取消預購、待到貨數量管理；收藏轉換依正式契約。V1.0 無 History、訂單日期、預計到貨日期、店家資料、累計交易歷史，不得假設後端保存這些資訊。

**Wishlist**：Garage 預設、可切 Table；重用 Visual Brand Filter；新增、編輯、移除、購買加入收藏、建立預購；轉換後的願望狀態依既有契約。願望、收藏、預購是不同業務狀態；不得為同一模型重複建立識別資料。

**Catalog（基礎資料）**：單一頁面與分頁：Vehicle Makes、Manufacturers、Tags、Countries。前三者依既有契約管理，Countries 唯讀；保留引用限制、標籤刪除影響與版本衝突處理。不新增分類合併、批次管理或改裝品牌獨立 CRUD。

**Import / Export（匯入與匯出）**：Excel 匯入依現行 [DATA_EXCHANGE.md](DATA_EXCHANGE.md)；原型的匯入步驟配置與契約不同處，以契約為準（D12），不為原型修改後端。匯出 XLSX、CSV，保留 JSON；全部資料或符合篩選條件的全部資料，清楚區分目前分頁與完整篩選結果；依契約處理重新匯入限制。匯出不等於完整系統備份。

**Settings**：深淺主題、三語切換、資料密度、介面偏好、系統資訊、CLI 備份與還原說明。不新增網頁備份還原 API、備份排程、虛構備份歷史或上次備份時間。

### CA-01 前端整合契約（P3-06；Batch 03、04 已實作，Batch 04 待驗收）

**查詢狀態與篩選**
- Collection 與 Wishlist 的查詢狀態各自獨立；Collection 明確送 status=owned，Wishlist 明確送 status=wishlist。
- 真車品牌與改裝品牌快速篩選各自單選；API 支援多值不代表 V1.0 提供多選介面。
- 快速按鈕、下拉選單、條件標籤與「全部品牌」面板共用查詢狀態。
- Table／Garage 切換保留篩選、頁碼與總數。
- 搜尋、篩選、排序或每頁筆數改變時回到第一頁；每頁預設 50 筆，可調整。
- 較舊請求的結果不得覆蓋最新結果。
- 已選候選消失時保留可清除的條件；候選端點失敗不阻斷主要列表。
- Pre-orders 不增加改裝品牌快速篩選。

**素材與偏好**
- 不依賴外部 CDN 或線上素材服務。
- 輸入候選依 D19，偏好儲存依 D20；資料庫切換後重新載入資料與候選。

**畫面狀態**
- Loading、空資料庫、有紀錄但未持有、Error 明確區分；API 失敗不得顯示為 0 或空收藏。

**匯出**
- Collection 與 Wishlist 均可匯出目前篩選的全部結果（API_SPEC「Export with filters」）。

**匯入流程**（依 [DATA_EXCHANGE.md](DATA_EXCHANGE.md)，原型步驟配置不取代契約）
1. 上傳、工作表與標題列。
2. 欄位對應。
3. 分類名稱處理與重複辨識。
4. 策略、預覽及逐列處理。
5. 確認提交及結果。

策略改變後重新預覽。保留既有工作階段限制、逾時、apply_changes、交易及錯誤契約。

### CA-02 封面照片契約（EXT-01，P3-09；後端已實作，前端只能顯示）

視覺設計沿用既有基線。原型的照片行為是模擬，不是 API 證據；與本節不同處以本節為準。

**顯示**
- Collection Garage、Wishlist Garage、側邊預覽、完整詳情頁與 Overview 近期新增共用同一封面元件與同一來源。
- 使用既有 4:3 封面區域，完整顯示照片，不裁切車身。Garage 延遲載入。
- 圖片位址帶內容摘要；伺服器回應的 `cover` 是唯一依據。

| 狀態 | 呈現 |
|---|---|
| 沒有封面 | 既有收藏銘牌 |
| 載入中 | 版面保持穩定 |
| 損毀或載入失敗 | 收藏銘牌與失敗提示；提供更換及移除。單張失敗不阻斷列表 |
| 上傳中 | 顯示進行中，不可重複送出 |
| 格式不支援、超過大小、內容無效 | 各自說明原因；原封面不變。HEIC／HEIF 提示先轉成 JPEG、PNG 或 WebP |

**上傳、更換與移除**
- 說明照片會縮小並重新壓縮，系統不保存原始檔（D23）。
- 建立品項與上傳封面是兩步。品項已建立但照片上傳失敗時，明確告知品項已儲存，提供重試照片，不重送建立品項請求。
- 移除須確認，並說明只移除照片，不刪除品項。刪除品項的確認須提示封面一併刪除。
- 版本衝突：重新讀取目前資料，保留必要操作內容，等待使用者再次確認。
- 寫入結果未知：先讀取目前狀態，不自動重送。

**合併（D24）**
- 預覽並列雙方封面。兩者都有時預設保留目標封面，可改選來源封面；明確提示未選的照片將永久移除。
- 改變選擇後重新預覽，才能提交。

**自行改裝轉移（D25）**：既有目標保留原封面；新品項沒有封面，不複製來源封面。

**匯出頁**顯示：「一般資料匯出不包含封面照片；如需完整保存收藏資料與照片，請使用系統備份。」

不提供多照片 Gallery、圖片編輯器、雲端服務或 AI 圖片功能。

### 互動與安全原則

共用狀態：Loading、Empty、No Results、Error、Offline、Validation、Duplicate Detection、Revision Conflict、Unsaved Changes、Unknown Write Outcome。

後端是資料驗證與交易結果的權威來源。完全重複不得強制新增；疑似重複依契約確認；版本衝突不得強制覆蓋；未知寫入結果不得自動重送。

---

# 原 V1.0 Design brief（2026-12-22 凍結版，保留供追溯）

原狀態行：「DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. Requirements approved, ADR-065/075 explicitly confirmed in 1F.5.3 A; actual visual design not yet created or approved. ADR-065–107.」以下原文未改寫；無障礙、Gate 與驗收要求（ADR-072、ADR-104 等）仍然有效。

## Product and creative direction
Diecast Collection Management System: a private automotive archive for a serious collector, not ecommerce. Premium editorial automotive feeling inspired by luxury car sites such as Porsche, but independent DCMS brand, original layout, typography, photography/illustration and components. Do not reproduce Porsche marks, proprietary assets, exact pages or copy. Restrained color, precise type, intentional whitespace on home, efficient dense data tables on work pages. No generic AI gradient/dashboard filler or decorative noise. Use legal local assets only, synthetic examples; no real collection upload, no model photo feature V1.0. 
Start with 2–3 distinct visual concepts for Frank; after selected concept, design all seven pages and shared states. Visual creative freedom (palette, type, spacing, layout within spec) not authority to change fields/action flows or add features. Claude Design delivers visuals/spec/prototype; Claude Code reviews any code before reuse, owns engineering. Extract final design tokens only from approved design; use CSS Custom Properties. React + TS + Vite, React Router, custom CSS; no new library or external links/assets without approval.
 
## Information architecture and interaction
Top brand/header with clearly labeled menu trigger and language switch, hidden navigation panel (current destination, close/Esc, focus return); preserve route, filter, drawer and form state when switching language. Desktop-first; accessible on smaller viewports. 
| Page | Required content and interactions |
|---|---|
| Home | editorial presentation, accurate aggregate owned/preorder/wishlist overview, quick new item/search/import and data-page entry; no fictional counts or empty decorative charts |
| Collection | searchable filterable sortable paginated data table; adjustable shown columns; All includes zero rows; new/edit/detail, quantity correction, merge, customize, delete |
| Preorders | preorder>0; partial arrival and cancel with before/after quantities, confirmation, updated result; shared detail |
| Wishlist | wishlist flag even if owned/preorder; convert to one state with qty, keep-wish option; shared detail |
| Catalog | separate countries, vehicle brands, model makers, tags subareas; countries are a read-only list (AMD-02); edits and reference-in-use feedback for brands, makers and tags |
| Data Exchange | five-step import wizard, field mapping, duplicate/row error resolution, preview/confirmation; export format/scope full or filtered; CLI backup info |
| Settings | non-sensitive language/table preferences/reset, version/status info; no role/security settings and no web restore |
 
Common detail panel: view fields grouped required/common/advanced; same item across pages, original values untouched; close confirmation for unsaved edits; preserve table/filter/scroll; server validation alongside field and summary; action preview, focused confirm and visible result.
Common states: initial, loading (no invented data), empty archive, no filter matches, network unavailable, validation, duplicate exact/potential, stale revision, uncertain mutation, successful operation, import progress/errors, disabled submit during request, safe high-risk confirmation. Do not rely on color alone. Provide selected column preferences and nonsensitive locale in localStorage, not collection/cache/import data.
 
## Localization and accessibility
Default Traditional Chinese zh-TW; switch English and Japanese. Lightweight React context/translation dictionary, stable enum/field IDs; no translation of user names/notes/codes. Glossary: 收藏 Collection コレクション; 預購 Preorders 予約; 願望清單 Wishlist ウィッシュリスト; 分類管理 Catalog 分類管理; 資料交換 Data Exchange データ交換; 設定 Settings 設定 (terminology candidate, owner review). Locale-aware display labels/dates, invariant exchange keys/counts and UTC transport. All strings localized incl validation/status/ARIA labels; lang changes; long English/Japanese/CJK truncation/overflow tests.
WCAG 2.2 AA target: semantic controls/tables, named inputs, visible focus, keyboard menu/panel/wizard/actions, modal focus containment and restore, no keyboard trap, error association/status announcement, sufficient contrast (4.5:1 normal, 3:1 large, 3:1 relevant control contrast), 200% zoom and reflow where applicable, desktop table horizontal scroll usable; reduced motion; no autoplay/flash. Use legal local CJK font stack/woff2 assets approved with licenses, offline.
 
## Design deliverables and acceptance
Concept board, selected visual system (color/type/spacing/shape/icon/focus/motion), all seven pages at representative desktop and compact sizes, shared component state library, field layouts, interactions/keyboard notes, design token reference and legal-asset manifest, synthetic sample data and prototype if useful. Proposed viewports 1920×1080, 1440×900, 1280×720, 768×1024, 390×844 plus 320 CSS px reflow case. No production tokens until Frank chooses design.
Visual Design Gate: coherent original brand, requirements and seven pages/states, three-language layouts, accessibility annotations, owner approves concept and final mockups. Frontend Implementation Gate: match approved tokens/layout, functional API, cross-browser real CSS checks, keyboard/contrast/manual + automated a11y, no runtime CDN, no regressions. P0 data loss/security/blocker, P1 core flow unusable, P2 significant behavior/accessibility/spec violation, P3 minor, P4 polish (definitions review). No P0/P1 or release-blocking P2; Frank accepts documented remaining low severity. Evidence screenshots with synthetic data only; compare against approved design, not Porsche website. 

## Final reconciliation
E-04 confirms separate Visual Design Gate (Frank approval) and Frontend Implementation Gate (actual API, browser, localization and accessibility evidence). Preserve user state across language changes, show high-risk impact preview and explicit confirmation; stale revision requires refresh/re-preview. Unknown brand origin can be left unknown, never fabricated. Exact tokens/assets and visual concepts remain design deliverables; no approval inferred.
