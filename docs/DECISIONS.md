# DCMS — Architecture Decision and traceability register
Date: 2026-12-22. DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. Decision-level freeze through 143; original wording of owner approvals is primary. ADR-065 and ADR-075 explicitly confirmed by Frank in Phase 1F.5.3, group A. All other rows are approved decision summary, not implementation evidence. Requirement codes refer to REQUIREMENTS.md; suite codes resolve to TEST_PLAN.md. Exact test link crosswalk generated in TEST_PLAN.md.

| Decision | Owner-approved summary | Requirements | Test suites |
|---|---|---|---|
| ADR-001 | 移除商業訂單模組，重新設計預購功能 | REQ-01 REQ-07 | PRE ARC |
| ADR-002 | 採用單一 FastAPI Modular Monolith | NFR-01 | ARC |
| ADR-003 | 沿用 MySQL 8.4 與 Docker Compose | NFR-01 | DB ARC |
| ADR-004 | Redis、Nginx、Kubernetes 移出主要執行架構 | NFR-01 | ARC |
| ADR-005 | MVP 不提供登入及角色管理，限制本機存取 | REQ-20 SEC-01 | SEC ARC |
| ADR-006 | 國家、真車品牌、模型製造商獨立資料表 | REQ-04 | DB CAT |
| ADR-007 | 模型品項與收藏狀態分離 | REQ-05 | DB CRUD |
| ADR-008 | 採用標準化唯一性識別與重複警告 | REQ-06 | ID |
| ADR-009 | Excel 匯入預覽及人工確認 | REQ-14 | IMP |
| ADR-010 | 先完成 Phase 1A 基線驗證，再進行重構 | NFR-05 | GATE |
| ADR-011 | 品牌來源國與車型市場分離 | REQ-03 | CAT CRUD |
| ADR-012 | 改裝品牌獨立選填欄位 | REQ-03 | CRUD ID |
| ADR-013 | 模型自行改裝狀態獨立記錄 | REQ-03 REQ-09 | CRUD MUT |
| ADR-014 | 模型品牌與產品系列分離 | REQ-03 | CRUD |
| ADR-015 | 比例使用整數分母，允許未知比例 | REQ-03 | DB CRUD |
| ADR-016 | 真車年份與模型發售年份分離 | REQ-03 | CRUD |
| ADR-017 | 獨立賽車車號欄位 | REQ-03 | CRUD ID |
| ADR-018 | MVP 支援自訂收藏標籤 | REQ-13 | CAT |
| ADR-019 | 以品項數量管理收藏，不追蹤個別實體序號 | REQ-05 | CRUD |
| ADR-020 | 採用資料完整性與索引設計原則 | NFR-02 | DB PERF |
| ADR-021 | 真車版本與模型產品版本分離 | REQ-03 | CRUD ID |
| ADR-022 | 新增車輛用途分類 | REQ-03 | CRUD QRY |
| ADR-023 | 確認標籤資料表及多對多關聯設計 | REQ-13 | CAT DB |
| ADR-024 | 採用三層級資料輸入設計 | REQ-02 UI-01 | UI |
| ADR-025 | 確認七張業務表與一張系統遷移表 | NFR-02 | DB |
| ADR-026 | 收藏位置管理延後至 V1.1 評估 | REQ-01 | GATE |
| ADR-027 | 收藏、預購與願望狀態獨立管理 | REQ-05 | PRE CRUD |
| ADR-028 | 三層重複品項比對機制 | REQ-06 | ID |
| ADR-029 | 標準化 Identity Key 與 SHA-256 唯一性約束 | NFR-02 REQ-06 | ID DB |
| ADR-030 | 預購及數量操作採用原子交易 | REQ-07 NFR-03 | PRE CON |
| ADR-031 | 允許已收藏或預購品項加入願望清單 | REQ-05 REQ-08 | PRE |
| ADR-032 | MVP 支援自行改裝品項轉移 | REQ-09 | MUT |
| ADR-033 | 零數量品項保留，手動刪除需確認 | REQ-05 REQ-02 | CRUD UI |
| ADR-034 | 納入並行操作及交易回滾測試 | NFR-03 NFR-05 | CON |
| ADR-035 | 預設移除願望標記，但允許保留 | REQ-08 | PRE |
| ADR-036 | 採用分層 Modular Monolith 後端設計 | NFR-01 NFR-02 | ARC |
| ADR-037 | 採用版本化 REST API 與明確操作端點 | NFR-02 | API |
| ADR-038 | 伺服器端搜尋、篩選、排序與分頁 | REQ-11 | QRY |
| ADR-039 | MVP 支援人工確認的品項合併 | REQ-10 | MUT CON |
| ADR-040 | 支援獨立的收藏數量修正操作 | REQ-09 | MUT |
| ADR-041 | 採用版本檢查與並行操作防護 | NFR-03 | CON API |
| ADR-042 | 統一 API 錯誤格式與業務錯誤代碼 | NFR-02 | API |
| ADR-043 | 使用真實 MySQL 環境驗證資料庫行為 | NFR-05 | DB |
| ADR-044 | MVP 採版本檢查與原子交易，完整 Idempotency Key 延後評估 | NFR-03 | CON API |
| ADR-045 | 支援 Excel、CSV 匯入及 Excel、CSV、JSON 匯出 | REQ-14 REQ-16 | IMP EXP |
| ADR-046 | 提供官方 Excel 範本及自訂欄位映射 | REQ-14 | IMP |
| ADR-047 | 採用兩階段匯入與人工確認 | REQ-14 | IMP |
| ADR-048 | 支援 Snapshot、Incremental、Skip 三種數量策略 | REQ-15 | IMP |
| ADR-049 | 允許略過錯誤列，正式提交採整批交易 | REQ-15 | IMP CON |
| ADR-050 | 支援完整及篩選後的收藏資料匯出 | REQ-16 | EXP |
| ADR-051 | 採用具版本資訊及完整性驗證的備份套件 | REQ-17 | BAK |
| ADR-052 | 還原前備份並於隔離資料庫驗證 | REQ-17 | BAK |
| ADR-053 | 採用新的 DCMS 資料庫初始化策略 | NFR-04 | DB |
| ADR-054 | 採用檔案匯入、匯出及備份安全規則 | SEC-04 REQ-17 | SEC IMP EXP BAK |
| ADR-055 | V1.0 提供 CLI 備份與還原工具 | REQ-17 | BAK |
| ADR-056 | 核准 openpyxl 作為 Excel 處理依賴 | REQ-14 | IMP ARC |
| ADR-057 | 採用標準匯入欄位及明確資料轉換規則 | REQ-14 REQ-15 | IMP |
| ADR-058 | 品牌映射採人工確認，不新增永久別名表 | REQ-14 | IMP CAT |
| ADR-059 | 採用具有效期限的暫存 Import Session | REQ-15 SEC-04 | IMP CON |
| ADR-060 | 空白欄位不覆蓋既有資料 | REQ-15 | IMP |
| ADR-061 | 採用版本化且可重新匯入的資料交換格式 | REQ-16 | EXP |
| ADR-062 | 採用跨平台 Python 備份還原 CLI | REQ-17 | BAK |
| ADR-063 | 正式資料匯入前必須通過 Release Gate | SEC-06 | GATE |
| ADR-064 | 單批匯入限制 20 MiB / 10,000 列 | SEC-04 | IMP SEC |
| ADR-065 | React + TypeScript + Vite + 自訂 CSS（Frank 於 1F.5.3 A 正式確認） | NFR-01 | ARC UI |
| ADR-066 | 採用 Porsche-inspired Automotive Archive 設計方向 | NFR-08 | UI |
| ADR-067 | 保留七個功能區域，採用隱藏式導覽選單 | UI-01 REQ-12 | UI |
| ADR-068 | 首頁採品牌展示風格，資料頁採專業工作介面 | UI-01 | UI |
| ADR-069 | Design Tokens 由核准後的 Claude Design 設計稿提取 | NFR-08 | UI GATE |
| ADR-070 | 採用側邊詳情面板與分層表單 | REQ-19 UI-01 | UI |
| ADR-071 | 本機保存非敏感介面偏好 | REQ-19 | UI SEC |
| ADR-072 | 採用 WCAG 2.2 AA 無障礙驗收目標 | NFR-07 | L10N |
| ADR-073 | Claude Design 負責視覺設計，Claude Code 負責實作與驗收 | NFR-08 | GATE |
| ADR-074 | 正式前端由 FastAPI 提供本機靜態資源 | NFR-01 | ARC SEC |
| ADR-075 | 介面繁中優先、可切換英日（Frank 於 1F.5.3 A 正式確認） | REQ-18 | L10N |
| ADR-076 | 首頁採收藏概況及快速入口設計 | REQ-12 | UI |
| ADR-077 | 收藏管理採可自訂欄位的資料表 | REQ-19 | UI |
| ADR-078 | 各功能頁共用模型品項詳情面板 | REQ-12 REQ-19 | UI |
| ADR-079 | 預購到貨及取消採數量預覽確認 | REQ-07 UI-02 | UI PRE |
| ADR-080 | 願望清單支援直接轉換收藏或預購 | REQ-08 | PRE UI |
| ADR-081 | Catalog 採四個分類管理子區域 | REQ-04 | CAT UI |
| ADR-082 | 採五階段資料匯入精靈 | REQ-14 UI-01 | IMP UI |
| ADR-083 | 匯出支援格式及資料範圍選擇 | REQ-16 | EXP UI |
| ADR-084 | Settings 僅管理非敏感偏好及系統資訊 | REQ-20 | UI SEC |
| ADR-085 | 採用全站統一的操作回饋與錯誤處理 | UI-02 | UI API |
| ADR-086 | 高風險操作提供影響預覽與人工確認 | UI-02 | UI MUT |
| ADR-087 | 採用輕量化 React i18n 模組 | REQ-18 | L10N |
| ADR-088 | 語言切換保留當前操作狀態 | REQ-18 | L10N UI |
| ADR-089 | 系統翻譯與收藏原始資料分離 | REQ-18 | L10N |
| ADR-090 | 採用固定術語字典與穩定分類識別值 | REQ-18 NFR-02 | L10N CAT |
| ADR-091 | 顯示格式與資料交換格式分離 | REQ-18 REQ-16 | L10N EXP |
| ADR-092 | 採 Desktop First 響應式介面 | NFR-07 | UI L10N |
| ADR-093 | 落實鍵盤操作及焦點管理 | NFR-07 | L10N |
| ADR-094 | 落實對比度、語意元素及非顏色狀態識別 | NFR-07 | L10N |
| ADR-095 | 採用合法本機部署的三語字體方案 | UI-03 | L10N SEC |
| ADR-096 | 尊重 Reduced Motion 並限制裝飾性動畫 | NFR-07 | L10N |
| ADR-097 | 建立多語系及無障礙專項驗收測試 | NFR-07 UI-03 | L10N |
| ADR-098 | 採用獨立 DCMS 品牌識別與 Automotive Archive 設計語言 | NFR-08 | UI |
| ADR-099 | 採先視覺概念、後完整頁面的設計流程 | NFR-08 | GATE |
| ADR-100 | 明確區分視覺創作權限與已核准產品規格 | NFR-08 | GATE |
| ADR-101 | 設計交付涵蓋七個頁面及共用元件狀態 | UI-01 UI-02 | UI |
| ADR-102 | 採 CSS Custom Properties 管理正式 Design Tokens | NFR-08 | UI |
| ADR-103 | Claude Design 原型程式碼須經工程審查後重用 | NFR-08 | GATE |
| ADR-104 | 採 Visual Design 與 Frontend Implementation 雙重驗收 Gate | NFR-08 | GATE |
| ADR-105 | 採 P0～P4 設計及前端缺陷分級 | NFR-05 UI-02 | GATE |
| ADR-106 | 設計及測試使用合成資料與合法視覺資產 | SEC-03 UI-03 | SEC UI |
| ADR-107 | Phase 1F 統一交付 Design Brief 與正式開發規格 | NFR-05 | GATE |
| ADR-108 | 確認 V1.0 MVP 功能範圍 | REQ-01 | GATE |
| ADR-109 | 品牌來源國採歷史發源國定義 | REQ-04 | CAT |
| ADR-110 | Identity Key 使用穩定分類 ID | NFR-02 | ID |
| ADR-111 | 採用獨立 revision 欄位進行並行版本檢查 | NFR-03 | CON DB |
| ADR-112 | 正式匯入重新驗證預覽版本及分類映射 | REQ-15 | IMP CON |
| ADR-113 | 正式資料庫只初始化系統必要資料 | NFR-04 | DB |
| ADR-114 | 建立需求與測試案例追溯機制 | NFR-05 | GATE |
| ADR-115 | 採用規格封存及正式變更控制流程 | NFR-05 | GATE |
| ADR-116 | 確認 MySQL Schema 型別及資料完整性約束 | NFR-02 | DB |
| ADR-117 | 採用固定順序 JSON Array 作為 Identity Key 序列化格式 | NFR-02 | ID |
| ADR-118 | BIGINT ID 與 revision 採 API 字串表示 | NFR-02 | API |
| ADR-119 | 確認版本化 REST API 及統一錯誤契約 | NFR-02 | API |
| ADR-120 | 採 Row-level Locking 與固定鎖定順序 | NFR-03 | CON |
| ADR-121 | 採分層 Backend 與 Feature-oriented Frontend 目錄 | NFR-02 | ARC |
| ADR-122 | 核准 React Router 作為前端路由依賴 | NFR-01 | ARC UI |
| ADR-123 | 核准正式開發與測試工具組合 | NFR-05 | ARC GATE |
| ADR-124 | 採雙服務 Docker Compose 執行架構 | NFR-01 | ARC |
| ADR-125 | 採獨立資料庫權限與本機安全防護 | SEC-01 SEC-02 | SEC DB |
| ADR-126 | 採版本化 Migration 與失敗停止策略 | NFR-04 | DB |
| ADR-127 | 建立可量化的效能與容量驗收目標 | NFR-06 | PERF |
| ADR-128 | 採用分層測試與十六個驗證領域 | NFR-05 | GATE |
| ADR-129 | 建立 Identity Golden Test Vectors | NFR-02 NFR-05 | ID |
| ADR-130 | 核心資料完整性測試必須使用真實 MySQL | NFR-05 | DB |
| ADR-131 | 採受控並行測試與故障注入 | NFR-03 NFR-05 | CON |
| ADR-132 | 建立資料交換 Round-trip 驗證 | REQ-16 | EXP |
| ADR-133 | 正式資料匯入前完成備份還原演練 | REQ-17 SEC-06 | BAK |
| ADR-134 | 採 Playwright 真實瀏覽器與跨瀏覽器驗收 | NFR-05 UI-01 | UI |
| ADR-135 | 採自動化與人工混合的多語及無障礙驗收 | NFR-07 | L10N |
| ADR-136 | 建立 Repository、Runtime 及 Data Exchange 安全測試 | SEC-01 SEC-02 SEC-03 SEC-04 | SEC |
| ADR-137 | 採隔離測試環境與資源歸屬檢查 | SEC-05 | ARC SEC |
| ADR-138 | 採可重現的效能 Benchmark Protocol | NFR-06 | PERF |
| ADR-139 | 採分模組 Code Coverage 門檻 | NFR-06 | GATE |
| ADR-140 | 建立完整 Requirements Traceability Matrix | NFR-05 | GATE |
| ADR-141 | 各開發階段採獨立 Verification Gate | NFR-05 | GATE |
| ADR-142 | 採統一測試報告與測試證據管理 | NFR-05 | GATE |
| ADR-143 | 正式 V1.0 Release 採十二項最終驗收條件 | NFR-05 SEC-06 | GATE |

## Phase 1A closeout decisions (separate namespace)
| ID | Decision/outcome |
|---|---|
| A-CLOSE-01 | Legacy D1/D2 not repaired; new UI replaces |
| A-CLOSE-02 | Protect real collection data |
| A-CLOSE-03 | Inspect and clean legacy refs containing secrets |
| A-CLOSE-04 | Default localhost binding |
| A-CLOSE-05 | Future local assets |
| A-CLOSE-06 | Real browser acceptance |
| A-CLOSE-07 | Defer acquisition date/preorder batch |
| A-FINAL-01 | Remove legacy history without bundle |
| A-FINAL-02 | Remove specified MySQL volume |
| A-FINAL-03 | Clean confirmed Smart Inventory images |
| A-FINAL-04 | GCP owner verified deletion |
| A-FINAL-05 | Repository protection hardening approved |
| A-FINAL-06 | Verified commit/push authorized for Phase 1A |
| A-FINAL-07 | Namespace-only cleanup authorized; actual entire old cluster reset beyond authority, recorded A11 deviation |
| A-FINAL-08 | Owner confirmed password not reused elsewhere |
| A-FINAL-09 | Remaining project cleanup/report/VCS verification; completed per final report |

See PROGRESS.md for evidence limitations. No extension of destructive authorization. ADR-111 refines ADR-041/044: independent revision, not timestamps. No persistent idempotency. ADR-063 and 143 govern gate before real data; no blanket approval to import.

## Phase 1F.5.3 — owner-approved reconciliation (2026-12-22)
Frank approved groups A–E in full. These supplements clarify ADR-001–143; no new ADR number is assigned. Earlier contradictory candidate wording is superseded only within the approved scope.
- A-01–04: confirm ADR-065/075; nine reviewed documents are the development specification after synchronization/freeze; preserve Phase 1A evidence and deviations; escalate conflicts.
- B-01–03: fixed 15-field identity order and exclusions in DATA_MODEL; normalization rules; seven business tables plus migration registry; unknown brand origin nullable (explicit change to earlier mandatory-origin rule); no fabricated country. Detailed DDL reviewed before implementation.
- C-01–08: shared revision, fixed lock order and ascending model IDs; customization conserves owned total; merge default sums/union and confirmed notes; high-risk previews; stale writes rejected; no blind retry; detailed DTO/OpenAPI subject to implementation review.
- D-01–04: 30-minute ephemeral import, one successful commit, restart invalidation, 20 MiB/10k; versioned XLSX/CSV, JSON export only, blank preserves, explicit zero/false, manual incomplete identity resolution; restore maintenance/write exclusion, isolated verification and owner-confirmed switch; localhost and private DB, Host/Origin, local assets, private data excluded.
- E-01–04: quantitative targets and coverage in TEST_PLAN; 338 planning cases as starting basis, exact traceability and evidence completed incrementally; separate visual and frontend gates.
No approval of exact new dependency versions, archive guardrail numbers, detailed global lock graph, CSV encoding envelope, or unreviewed DTO details is inferred. See PROGRESS for pre-implementation review obligations.

## Phase 1F.5.5 — specification freeze (2026-12-22)
Specification version: **DCMS V1.0 Specification**. These are owner approval records, not ADRs; no new ADR number is assigned.
- ADR-001–143: approved register above.
- Supplementary approvals A–E (A-01–04, B-01–03, C-01–08, D-01–04, E-01–04): approved in full in Phase 1F.5.3, above.
- Phase 1F.5.4 final synchronization report approved. Confirmed there: new import rows without quantity default to 0; missing scale stays NULL; purchase/preorder clears wishlist by default with optional retain; POST /models/{id}/purchase applies to any existing item.
- FREEZE-01: the nine latest repository documents are the authoritative source.
- FREEZE-02: update outdated synchronization and review statuses.
- FREEZE-03: original and Reconciled ZIP packages kept as historical records only.
- FREEZE-04: accept the DATA_MODEL, API_SPEC and TEST_PLAN consistency corrections.
- FREEZE-05: keep pre-implementation engineering reviews and hand them to Phase 2.
- FREEZE-06: keep Phase 1A security reports and the recorded deviation.
- FREEZE-07: defer the old document path comment in products.py to Phase 2.

## Phase 2 Batch 1 — contract approval and first amendments (2026-12-22)
Frank approved CP-1 to CP-8 of [contracts/BATCH1_CONTRACT.md](archive/contracts/BATCH1_CONTRACT.md) in full. These are owner approval records that supplement the ADRs; no new ADR number is assigned.
- CP-1 exact DDL and migration behavior; CP-2 table-level application rights granted by the migration account; CP-3 global lock order (refines ADR-041/044, C-02); CP-4 potential-duplicate rules with stateless confirmation; CP-5 DTOs and routes; CP-8 identity details not spelled out before (golden vectors unchanged).
- AMD-01 (CP-7) and AMD-02 (CP-6) amend API_SPEC.md. Schema impact: none. UI impact: country management screens offer no editing (DESIGN_BRIEF.md updated). Test impact: supplemental cases in TEST_EVIDENCE.md; the 338 planned cases are unchanged. Migration impact: none, no release exists.
- Correction by the implementer, to be confirmed in review: the contract draft showed `GET /models` as `{items, total, page, page_size}`. API_SPEC prescribes `{items, pagination: {page, page_size, total_items, total_pages}}`. The frozen form is implemented and the contract corrected. The same note said catalog lists return `{items, total}` "as approved"; CP-5 listed that shape without saying that it departs from API_SPEC and without an amendment. Review DCMS-B1-IR-01 reported this, and AMD-03 below settles it.
The approval does not include commit, push, tag or M2.05.

## Phase 2 Batch 1 — AMD-03, catalog list format (2026-12-22)
Frank chose option A in remediation batch DCMS-B1-REMEDIATION-01, after review DCMS-B1-IR-01. This approval dates from that batch; it does not restate CP-5 as an earlier approval of the deviation.
- AMD-03 amends API_SPEC.md: GET /countries, /car-brands, /manufacturers and /tags return the complete list as `{items, total}`; GET /models and every other list keep `{items, pagination}`.
- Reason: catalogs feed selection controls, and the 249 countries already exceed the largest page size of 100.
- Schema impact: none. API impact: none on behavior, the implementation already does this. UI impact: catalog screens receive whole lists. Test impact: TC-API cases for list shape unchanged. Migration impact: none.

## Phase 2 Batch 1 — governance closeout (2026-12-22)
Frank approved DCMS-B1-GOVERNANCE-CLOSEOUT-01. These are owner approval records; no new ADR number is assigned. Current rules: [Workflow V3.0](AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md) §§5, 7–8 and [TEST_PLAN.md](TEST_PLAN.md) AMD-04. [Original approval text](archive/GOVERNANCE.md).
- GOV-01: three acceptance classes: Hard Gate, Conditional Gate, Advisory.
- GOV-02: dependencies and tools that fit the approved architecture, license, security and compatibility requirements need no per-item approval. This amends ARCHITECTURE.md and REQUIREMENTS.md, and ADR-123 where it implied a fixed tool list. Major architecture changes, real data, destructive operations, paid services, external deployment and Git writes still need authorization.
- GOV-03 / G-1: the nine frozen V1.0 documents, the Batch 1 authorization, the approved engineering contract and later recorded amendments are the complete acceptance basis of Batch 1. The missing "Phase 2 Development Plan" no longer blocks; nothing is reconstructed in its place.
- GOV-03 / G-2: the independent contract review done afterwards in DCMS-B1-IR-02 is accepted as the disposition for this batch. No written architect review before implementation exists, and the later review is not a prior approval.
- GOV-03 / G-3: risk-based critical behavior verification (AMD-04).
- GOV-03 / G-4: layered traceability (AMD-04).
- GOV-04: TC-SEC-005 changes from PASS to PARTIAL as DCMS-B1-IR-02 found. Its planned scope is unchanged. No real data exposure was found.
- ACC-01: Frank accepted Batch 1 (M2.01 to M2.04) and the governance closeout on 2026-12-22, accepted the remaining Class B risks B-1 to B-7 to be handled at the times in the closeout report, and authorized one commit and a normal push of dcms/batch-1-core-foundation. Merge to main, tag, force push, reset and M2.05 were not authorized.

## Phase 2 Batch 2 (2026-12-22)
- B2-01: Frank authorized Batch 2 (M2.05 to M2.07) from the Batch 1 checkpoint `daf898b`, on a new branch, with detailed engineering design delegated to Claude and independent review by Codex. Not authorized: commit, push, merge, tag, reset, real data, M2.08.
- B2-02 (implementer, under B2-01): contract [contracts/BATCH2_CONTRACT.md](archive/contracts/BATCH2_CONTRACT.md). No schema change. AMD-05 records `keep_wishlist` for preorder; AMD-06 adds `CONFIRMATION_MISMATCH` (after review DCMS-B2-IR-01, finding B2-IR-01).
- B2-03 (implementer, GOV-02): new test-only dependencies hypothesis 6.170.33 (MPL-2.0, property tests) and its dependency sortedcontainers 2.4.0 (Apache-2.0). Neither is in the runtime image. The evidence script now checks that dependencies are exact and hash-locked instead of comparing them with the Batch 1 list (ACC-01 B-6).
- ACC-02: Frank accepted Batch 2 (M2.05 to M2.07) on 2026-12-22, with the disclosed remaining risks and verification limits (PROGRESS.md, Batch 2), and approved AMD-05, AMD-06 and the batch engineering design. He authorized a separate commit of the model routing change in CLAUDE.md, the Batch 2 commit, and a normal push of dcms/batch-2-state-mutations-query. Merge, tag, force push, reset and M2.08 were not authorized.

## Phase 2 Batch 3 (2026-12-22)
- B3-01: Frank authorized Batch 3 (M2.08 data exchange and recovery) from the Batch 2 checkpoint `b470c7c`, on a new branch, with detailed engineering design delegated to Claude and independent review by Codex. Not authorized: commit, push, merge, tag, reset, real data, destroying existing resources, M2.09.
- B3-02 (implementer, under B3-01): contract [contracts/BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md). No schema change, no API amendment: the routes and error codes are those of API_SPEC. Choices for Frank to confirm at acceptance: restore is a two-step program (`restore`, then `switch --confirm`) instead of the proposed `restore --confirm`; `compose.yaml` takes the database volume name from `DCMS_DB_VOLUME`, with the old name as default.
- B3-03 (implementer, GOV-02): new runtime dependencies openpyxl 3.1.5 (MIT, XLSX), its dependency et-xmlfile 2.0.0 (MIT) and python-multipart 0.0.34 (Apache-2.0, upload parsing), exact and hash-locked.

## M2-ARCHITECTURE-REFACTOR-01 (2026-12-23)
- B3-04: Frank authorized the joint refactor of M2 with bounded budgets, recovery first. Not authorized: commit, push, merge, tag, reset, real data, M2.09. Major schema, persistence, public API or requirement changes need his approval first; none was made.
- B3-05 (implementer, under B3-04; replaces the restore part of B3-02): recovery keeps two facts instead of a journal: the selected volume in the settings file and `read_only` persisted in each volume. `switch` serves both directions; `resume` replaces `abort`; `rollback` and `finish` are gone; no volume that could have been used is removed by the program. Codex took part in the diagnosis. For Frank to confirm at acceptance: these commands, the two-step restore, `DCMS_DB_VOLUME`, and that a failed start after `switch` stops for the owner instead of going back by itself.
- B3-06 (implementer, under B3-04 §4): `scripts/budget.py` counts full verifications and Codex calls per authorization and refuses beyond the limit; the hook is in `.claude/settings.json`. It is a counter, not a sandbox: other commands with the same effect, running steps and tokens are not covered.
- ACC-03: on 2026-12-23 Frank accepted the recovery architecture of this refactor and all its proposed trade-offs: `restore`, `switch`, `resume` and `status`; the two-step restore; `DCMS_DB_VOLUME`; no journal; a failed start after `switch` stops for the owner; replaced volumes are kept for the owner to remove. This confirms the open points of B3-02 and B3-05. He accepted the explanation of the first full run's failure and the evidence of the second (`verify-3029bdd9`) without a re-run. Final acceptance of M2.08, commit and M2.09 are separate and still open.
- B3-07: Frank set risk-based review and fit-for-purpose acceptance (2026-12-23): hard gates stay; a blocking finding must name the violated requirement, a concrete failure with evidence, the product impact and why it blocks; other findings are class B or C and start no further fix cycle; PASS WITH FINDINGS is a valid result.
- B3-08: the diagnosis limit in `scripts/budget.py` state was opened as 3 by the implementer; the authorization allowed 1. Corrected to 1 on 2026-12-23. The recorded history is unchanged: 1 diagnosis, 1 post-check, 2 full runs.
- ACC-04: on 2026-12-23 Frank accepted Batch 3 (M2.08) as PASS WITH FINDINGS, with the disclosed risks and verification limits (PROGRESS.md), including that the last fixes have no independent review. He authorized two commits (document reorganization, then M2.08 with the refactor) and a push of dcms/batch-3-data-exchange-recovery. Merge, tag, force push, reset, real data and M2.09 were not authorized.

## Phase 2 Batch 4 (2026-12-23)
- B4-01: Frank authorized M2.09 Integration & Acceptance from `f405377` on `dcms/batch-4-integration-acceptance`: 60 minutes, 2 full verifications, 2 independent reviews, 1 joint diagnosis, 1 fix round, 1 post-check. Not authorized: schema, public API or requirement changes, real data, commit, push, merge, tag, reset, Phase 3.
- B4-02 (implementer, under B4-01): the item queries fix their join order (`STRAIGHT_JOIN`), items first. The benchmark showed that MySQL could keep the table statistics "no rows" when it restarts soon after a large import, and then took 2 s for a list of 10,000 items. The result of a query does not change.
- B4-03 (implementer): the benchmark of TEST_PLAN is `scripts/benchmark.py`, over HTTP with 2 CPUs and 2 GiB for each container, together the 4 vCPU and 4 GiB named there. It is not part of `verify_batch.py`, because other load would falsify the times; `make_evidence.py` accepts its result only if the measured files are those of the verified tree.
- B4-04 (implementer, after the Codex review): the confirmation of a merge or customize preview also binds the last change time of both items, because after a restore the same revision can come again with other content. The confirmation stays opaque to clients. Other writes check only the revision, so open pages must be reloaded after a `switch`; the program and README say so.
- ACC-05: on 2026-12-23 Frank accepted Batch 4 (M2.09) as PASS WITH FINDINGS and closed Phase 2 Backend Engineering: all nine milestones, M2.01 to M2.09, are accepted. He accepted `verify-0d14230d`, `benchmark-9aa20ade` and the earlier valid evidence. The last Codex verdict, FAIL, stays on record; his rulings under the proportional review rule (B3-07) are:
  - Codex A1 (a merge preview from before a restore can attach a tag that got the same ID later): class B. A real defect, not fixed. Phase 3 may be developed with synthetic data, but before any real data the backend itself must refuse such a preview; a reminder to reload the page is not enough.
  - Codex A2 (no comparison of query plans): class B. TC-PERF-012 stays PARTIAL.
  - The known vulnerabilities of the MySQL image must be patched and the image scanned again before any real data. This brings that part of ACC-01 B-3 forward; the other open security risks and the limits on external release stay.
  - Phase 3 may use synthetic data only. Real data and external release each need a separate authorization.
  - Authorized: one commit and a normal push of `dcms/batch-4-integration-acceptance`. Not authorized: merge, tag, force push, reset, history changes, starting Phase 3.

## Phase 3 — 產品設計基線（2026-12-23，DF-01）

These are owner approval records that supplement the ADRs; no new ADR number is assigned.

- P3-01: Frank closed Product Design and the frontend compatibility assessment; Batch 01 (prototype version `1798021748-39a8`) and Batch 02 (`1798025341-2972`, the combined prototype) are CLOSED / PASS WITH FINDINGS. PASS WITH FINDINGS applies to the design prototype only. Record: [PHASE_3_DESIGN_CLOSEOUT.md](PHASE_3_DESIGN_CLOSEOUT.md).
- P3-02: Frank approved D1–D13 below. Order DF-01 authorizes documentation and design archive only. Not authorized: code, API, schema, other engineering contracts, migration, Git writes, Engineering Contract Alignment, Frontend Implementation, real data.

狀態欄：**A** Product Decision Approved、**B** Design Baseline Recorded、**C** Engineering Contract Pending。除另行註明，所有項目的前端實作皆為 Implementation Not Started、Verification Not Performed。

| ID | 項目 | 裁定 | 與既有決策的關係 | 狀態 |
|---|---|---|---|---|
| D1 | Localization | 三語切換，繁中預設 | ADR-075、087–091 Retained | A B |
| D2 | Product Code | 詳細表單選填，日常隱藏；欄位與 Identity Key 不變 | ADR-077 Retained | A B |
| D3 | Pre-order History | V1.0 僅 Active | A-CLOSE-07、REQUIREMENTS Excluded Retained | A B |
| D4 | Cover Image | 本期納入單張封面照片 | REQUIREMENTS「Excluded: Photo management」、ADR-108 範圍：Pending Engineering Alignment（EXT-01） | A B C |
| D5 | Visual Identity | 正式採用 Motorsport | ADR-066 Superseded；ADR-098 設計語言部分 Superseded、獨立品牌部分 Retained；ADR-068 首頁展示風格 Superseded、資料頁部分 Retained | A B |
| D6 | Collection Statistics | 擴充後端，統計實體持有數 | ADR-076 Extended；Pending Engineering Alignment（EXT-02） | A B C |
| D7 | Backup & Restore | 維持 CLI，網頁提供說明 | ADR-055、062、084、ACC-03 Retained（CLI 已於 Phase 2 驗收；網頁說明未實作） | A B |
| D8 | Navigation | 隱藏式導覽 | ADR-067 Retained | A B |
| D9 | Detail Experience | 側邊預覽＋完整詳情頁 | ADR-070、078 Extended | A B |
| D10 | Git Finding | 保留現況，尚未追認 | ACC-05 的授權範圍不變（見下） | A（治理裁定，非設計項目） |
| D11 | Tuning Brand Filter | 保留功能，擴充 API | ADR-038 Extended；Pending Engineering Alignment（EXT-03） | A B C |
| D12 | Import Workflow | 遵循正式 DATA_EXCHANGE 契約 | ADR-047、082 與 DATA_EXCHANGE.md Retained | A B |
| D13 | Cancel Pre-order | 保留既有功能 | ADR-079、REQ-07 Retained（後端已於 M2.05 驗收） | A B |

D4、D6、D11 的產品核准不代表 Schema、API、架構或 Migration 已核准。

**D10 事實紀錄**：ACC-05 寫明未授權 merge。2026-12-23 唯讀檢查時，本機 `main` 與 `origin/main` 均指向 `2fb61f1500a225ca8b4b302d64fd7f5e9e266674`，未找到後續授權紀錄。Frank 裁定保留現況、尚未追認；本紀錄不是追認，也不授權任何 ref 變更。

- P3-03: Frank accepted Order DF-01: CLOSED / PASS WITH FINDINGS. Findings and evidence limits stay as recorded in [PHASE_3_DESIGN_CLOSEOUT.md](PHASE_3_DESIGN_CLOSEOUT.md).
- P3-04: Frank approved D14–D17 below (Order DF-01-CLOSEOUT). Authorized: alignment of DESIGN_BRIEF.md, DECISIONS.md, PHASE_3_DESIGN_CLOSEOUT.md and PROGRESS.md, and one local commit of these four files on `dcms/batch-4-integration-acceptance`. Not authorized: push, merge, rebase, reset, amend, tag, branch or ref changes, engineering contracts, code, CA-01, CA-02, implementation, real data. This commit authorization does not ratify the earlier `main` and `origin/main` ref change (D10 unchanged).

| ID | 項目 | 裁定 |
|---|---|---|
| D14 | Navigation Terminology | 產品介面採 Catalog＝基礎資料、Import / Export＝匯入與匯出，取代「分類管理」「資料交換」。不重新命名後端模組、API、資料表、類別或檔案；正式術語表與工程規格更新留待 CA-01 |
| D15 | ADR-068 | 部分取代（原文「首頁採品牌展示風格，資料頁採專業工作介面」）。被取代：原首頁品牌展示風格，及與核准 Motorsport Overview 不一致的視覺呈現方式。保留：仍有效的收藏資訊呈現需求與品牌相關資訊需求、資料頁專業工作介面、其他未被新裁定取代的內容。品牌快速篩選依核准原型配置於 Collection 與 Wishlist。本列補充上表 D5 對 ADR-068 的記載 |
| D16 | Contract Alignment 分批 | CA-01 Core Query & Contract Alignment：EXT-02、EXT-03、查詢／篩選／分頁／總數／匯出一致性、Motorsport 正式需求與介面術語對齊、保留 DATA_EXCHANGE 匯入契約。CA-02 Cover Image Architecture：EXT-01（儲存架構、圖片 API、驗證與安全限制、品項刪除／合併與照片生命週期、備份還原一致性、相容性與 Migration 評估）。兩批完成後再制定 Phase 3 Development Plan。僅核准劃分與方向；CA-01、CA-02 均 PLANNED / NOT AUTHORIZED |
| D17 | Design Baseline Commit | 授權本次文件對齊、更新 PROGRESS.md、一次本機 Commit。不授權 Push、Merge 或其他 Git 歷史修改 |

## Phase 3 — CA-01 契約核准（2026-12-23）

Owner approval records that supplement the ADRs; no new ADR number is assigned. 歷史 ADR 與 D1–D17 原文不改。

- P3-05: Frank approved the integrated CA-01 proposal (CA-01-A, CA-01-B, CA-01-C) and D18–D22 below. Order CA-01-D authorizes changes to seven documents only: API_SPEC.md, REQUIREMENTS.md, DECISIONS.md, DESIGN_BRIEF.md, TEST_PLAN.md, PHASE_3_DESIGN_CLOSEOUT.md and PROGRESS.md. Not authorized: code, tests, OpenAPI snapshot, schema, migration, database or Docker operations, Git writes, CA-02, the Phase 3 Development Plan, implementation, real data. Sequence: CA-01 and CA-02 contract design first, then the Phase 3 Development Plan, then engineering implementation.
- P3-06: The contracts of EXT-02 ([API_SPEC.md](API_SPEC.md) AMD-07), EXT-03 (AMD-08) and the frontend behaviour ([DESIGN_BRIEF.md](DESIGN_BRIEF.md)「CA-01 前端整合契約」) are approved. **Nothing is implemented or verified.** No schema, migration or backfill is planned; if measurements show that an index or another structure change is needed, it needs a separate engineering authorization.
- P3-07: Frank accepted Order CA-01-D as PASS WITH FINDINGS and closed CA-01 Contract Alignment (2026-12-23). (1) D18 supplement: hiragana and katakana forms are the same group. (2) Deferred: no separate performance threshold for `GET /tuners`; AC-03-18 keeps the measurement and query plan check, and optimization is decided from measured results; the missing threshold does not block CA-01. (3) Deferred: the candidate sort key is chosen and recorded at implementation; the list order must stay stable; no further product ruling or ADR. Authorized: one local commit of the seven CA-01 documents, then CA-02 read-only architecture analysis. Not authorized: push, merge, tag, CA-02 implementation, CA-01 implementation, the Phase 3 Development Plan.

| ID | 項目 | 裁定 |
|---|---|---|
| D18 | Tuning Brand Comparison | 忽略大小寫；全形與半形等價寫法同組；平假名與片假名等價寫法同組（P3-07 補充）；保留重音差異與日文清音、濁音差異。不自動合併品牌別名；不修改原始資料、Identity v1 或 SHA-256。候選分組與查詢篩選採同一相等規則。建議查詢層使用 utf8mb4_0900_as_ci，不改資料表或欄位定序。假名與其他 Unicode 邊界列入真實 MySQL 驗證；定序行為目前是未實測的推論。實測若不符本列語意，實作批次提出最小修正，不得自行放寬規則 |
| D19 | Tuning Brand Aliases | V1.0 不做自動別名管理，LBWK 與 Liberty Walk 是不同候選。新增及編輯介面提示既有改裝品牌名稱，保留自由輸入；不自動修改或合併既有資料。Logo 素材對應不構成資料庫別名 |
| D20 | Tuning Brand Pinning | 改裝品牌釘選僅當次操作 Session 有效；改裝品牌文字或其他收藏欄位不寫入 localStorage。收合狀態等非敏感偏好可持久化；真車品牌 ID 釘選依既有介面偏好規則。資料庫切換後重新載入資料，處理失效的候選與偏好 |
| D21 | Unspecified Tuning Brand | V1.0 不提供「未填改裝品牌」篩選；NULL 與空白不列入候選 |
| D22 | Japanese Terminology | 基礎資料＝Catalog＝マスタデータ；匯入與匯出＝Import / Export＝インポート／エクスポート。只對齊介面術語，不重新命名 API、模組、資料表或 DATA_EXCHANGE.md |

**與既有決策的關係**

| 既有決策 | 關係 |
|---|---|
| ADR-038（伺服器端搜尋、篩選、排序與分頁）、ADR-050（完整及篩選後匯出） | Extended：加入改裝品牌條件（D11、D18） |
| ADR-076（首頁收藏概況及快速入口） | Extended：四種持有分布（D6） |
| ADR-068 | Partially Superseded，範圍同 D15 |
| ADR-066；ADR-098 | 同 D5：066 Superseded；098 設計語言部分 Superseded、獨立品牌部分 Retained |
| ADR-071（本機保存非敏感介面偏好） | Retained；D20 限定改裝品牌文字不持久化 |
| ADR-081、ADR-082、ADR-090 | Retained；081、090 的介面術語依 D14、D22 |
| ADR-012、ADR-013、ADR-110、ADR-117 | Retained：改裝品牌與自行改裝獨立；Identity v1 不變 |

## Phase 3 — CA-02 契約核准（2026-12-23）

Owner approval records that supplement the ADRs; no new ADR number is assigned. 歷史 ADR 與 D1–D22 原文不改。

- P3-08: Frank accepted the CA-02-A architecture analysis and approved D23–D27 below. Order CA-02-B authorizes changes to eleven documents only: REQUIREMENTS.md, DATA_MODEL.md, API_SPEC.md, ARCHITECTURE.md, DATA_EXCHANGE.md, contracts/BATCH3_CONTRACT.md, DESIGN_BRIEF.md, TEST_PLAN.md, DECISIONS.md, PHASE_3_DESIGN_CLOSEOUT.md and PROGRESS.md. Not authorized: code, tests, OpenAPI snapshot, SQL or migration files, dependency files, Dockerfile, Compose, README, Docker or database operations, Git writes, the Phase 3 Development Plan, implementation, real data.
- P3-09: The contract of EXT-01 is approved ([API_SPEC.md](API_SPEC.md) AMD-09, [DATA_MODEL.md](DATA_MODEL.md), [ARCHITECTURE.md](ARCHITECTURE.md), [BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md) §7), with three supplementary requirements by Yeji: (1) backup capacity: 12 GiB for the uncompressed SQL dump in every affected step, with disk space checks and safe clean-up; (2) image cache: digest as ETag with `private, no-cache` and revalidation, instead of the one-year immutable cache of CA-02-A; (3) decoding resources: bounded body, pixels, parallel decoding and waiting uploads. Pillow is approved as the engineering direction. **Nothing is implemented or verified.** Migration 003, schema version 3, the account rights and the compatibility with older data are APPROVED / NOT IMPLEMENTED; creating or running a migration needs its own authorization.

| ID | 項目 | 裁定 |
|---|---|---|
| D23 | Cover Image Quality | 每個品項最多一張選用封面。只保存重新編碼的圖片，不保存原始照片：sRGB JPEG，長邊最多 1280 px，維持比例、不放大，最多 512 KiB；套用 EXIF 方向後移除原始 Metadata（含 GPS）。不另建縮圖系統，除非量測證明需要。JPEG 品質與壓縮方式於實作決定 |
| D24 | Merge Cover Selection | 皆無：無封面。只有目標有：保留。只有來源有：移至目標。皆有：預設保留目標，可改選來源；未選照片隨合併交易永久移除，確認畫面須明確提示。選擇納入預覽與確認碼，改變選擇後不得沿用舊確認碼 |
| D25 | Customization Transfer | 轉移至既有品項：雙方各自保留。轉移至新品項：無封面，不複製來源封面。來源數量降至零不刪除其封面 |
| D26 | Supported Image Formats | JPEG、PNG、WebP，僅靜態。HEIC／HEIF 延後，不為其引入解碼依賴；SVG、其他主動內容及未核准格式不支援 |
| D27 | Cover Image Storage | MySQL 獨立業務資料表 model_covers（第八張），預定 Migration 003，Schema Version 2 → 3。不新增 Docker Volume、圖片服務或 Object Storage；不改變 Identity v1、Duplicate Detection 或 Portable v1 |

**與既有決策的關係**

| 既有決策 | 關係 |
|---|---|
| ADR-025（七張業務表與一張系統遷移表）、1F.5.3 B-01–03 的表數 | Partially Superseded：業務資料表由七張增為八張（D27）；其餘 Retained |
| ADR-108（V1.0 MVP 功能範圍）、REQUIREMENTS「Excluded: Photo management」 | Partially Superseded：納入單張封面（D4、D23）；其他照片管理仍排除 |
| D4 的「Pending Engineering Alignment（EXT-01）」 | 契約已對齊（P3-09）；未實作 |
| ADR-116（Schema 型別及約束）、ADR-120（固定鎖定順序）、ADR-126（版本化 Migration） | Extended：新表、鎖順序最後一項、Migration 003 |
| ADR-037、ADR-042、ADR-119（REST API 與錯誤契約） | Extended：AMD-09 |
| ADR-039（人工確認的品項合併）、ADR-086（影響預覽與人工確認） | Extended：封面選擇（D24） |
| ADR-032（自行改裝品項轉移）、ADR-033（零數量保留） | Retained；封面規則依 D25 |
| ADR-051、ADR-052、ACC-03（備份套件、隔離還原、Volume 切換） | Retained；內容加入封面，dump 上限由 2 GiB 改為 12 GiB |
| ADR-055、ADR-062（CLI 備份與還原） | Retained |
| ADR-045、ADR-050、ADR-061（匯入、匯出、交換格式） | Retained：不含封面 |
| ADR-008、ADR-028、ADR-029、ADR-110、ADR-117（識別與重複比對） | Retained：封面不參與 |
| ADR-005、ADR-124、ADR-125（本機存取、雙服務架構、安全防護） | Retained |
| D10、ACC-05 及其 Findings | 不變；本次沒有修復任何安全 Finding |

## Phase 3 — Engineering Batch 01 (2026-12-23)

- P3-10: Frank authorized Engineering Batch 01: the [Phase 3 Development Plan](PHASE_3_DEVELOPMENT_PLAN.md) and the implementation of EXT-02 (AMD-07) and EXT-03 (AMD-08) with tests, OpenAPI snapshot and engineering documents. Not authorized: EXT-01, migration 003, schema changes, frontend features, real data, Git writes, deployment, changes of the collaboration rules.
- Implementer decisions within that order, no change of a contract: (1) `utf8mb4_0900_as_ci` meets D18 on MySQL 8.4.13 and is used in the query for both the names and the filter; the Unicode edges that D18 does not name are recorded in API_SPEC and fixed by a test. (2) `GET /tuners` is sorted by that collation (settles the deferral of P3-07). (3) The four distributions are summed up from one grouped read of items and states, without joining names, so that no join can multiply units. (4) The benchmark data set has tuning brands now; its numbers are not comparable one to one with the run of Phase 2. (5) `scripts/make_evidence.py` lists the AC cases of the Phase 3 amendments.
- Result of Batch 01: 833 pytest cases, 0 failed; 27 AC cases PASS, 2 PARTIAL (AC-02-4 and AC-02-6 need the frontend), 45 NOT RUN; times and query plans in [TEST_EVIDENCE.md](TEST_EVIDENCE.md).

| Codex finding (one read-only review) | Class by Codex | Disposition |
|---|---|---|
| A stored tuning brand with a space at an end is listed but not found by the filter | A | OPEN as **B03-R01**; the implementer rated it C (see D29) |
| Missing measurements could give PASS for AC-02-9 and AC-03-18 | A | FIXED: every measurement is named; a missing one stops the generator |
| No query plans with lost table statistics | A | FIXED: plans are kept for both states |
| AC-02-3 did not check the origin group | B | FIXED |
| AC-03-4 accepted a wrong page count | B | FIXED |
| AC-03-15 could pass without the golden vectors | B | FIXED |
| TEST_PLAN contradicted the implementation status | C | FIXED |

The fixes were tested by the implementer; Codex did not review them again.

## Phase 3 — Batch 01 accepted, Batch 02 authorized (2026-12-23)

Owner approval records that supplement the ADRs; no new ADR number is assigned.

| ID | Item | Ruling |
|---|---|---|
| D28 | Engineering Batch 01 | Accepted: PASS WITH FINDINGS |
| D29 | B03-R01 | Class C for now, stays OPEN. Codex's original class A and the reason for the change are kept: the API and the import trim names before they store them, so only direct SQL or an altered backup package can bring such a name in. Batch 02 checks the supported restore path |
| D30 | Git | Two separate local commits, one for CA-02-B and one for Batch 01. No push, merge, rebase or force push; `main` and `origin/main` stay |
| D31 | Engineering Batch 02 — Cover Image & Data Safety | Authorized: EXT-01 on the server, Migration 003 (development and isolated tests only), needed dependencies, update of the MySQL image, S1, S2 and the follow-up of B03-R01, with synthetic data. Not authorized: staging or committing Batch 02, a migration on a real database, real data or photos, deleting volumes or backups, the frontend, Batch 03, release |

D10 and the safety limits of ACC-05 are unchanged. S3 stays required before real data; finishing S1 and S2 authorizes neither real data nor release.

## Phase 3 — Engineering Batch 02 (2026-12-23 and 24)

- P3-11: implementation of D31. Owner rulings on 2026-12-24: the two critical findings that remain in the MySQL image 8.4.13.1 (certifi in MySQL Shell, the Go library in gosu) are accepted as low risk, because the database server uses neither, until the next upstream image; large temporary files and test backups go to drive D:; Batch 02 had 120 working minutes instead of 90, extended once by 75.
- Implementer decisions, no change of a contract: (1) a merge preview is bound to `@@server_uuid` and to a random value of each application start, so every restart invalidates open previews. (2) Backup and restore unpack only into a folder `dcms-work-…` inside `--output`, never into the temporary folder of the system. Its path is noted while it is still empty; the next command removes exactly the noted folders and keeps the note of one that it cannot remove. (3) Pillow's own pixel limit stays active at 50 million, because its WebP decoder reserves memory before the size can be read. (4) A PNG must contain its final chunk.
- Deviations: the budget was opened with 480 minutes and 2 diagnoses instead of the defaults 90 and 1. The refusal above 12 GiB was tested with a lowered limit only. The complete capacity measurement failed once and was not repeated after the fix (see P3-12).
- P3-12: with 6,500 covers (a dump of 2.3 GB) the backup worked and the restore loaded every row, but then failed: the check of the cover digests ran into the 10 seconds that every database session allowed for a SELECT. The data in use stayed as it was. Fixed: a maintenance connection with a longer network timeout now has a longer limit for a SELECT too; requests keep 10 seconds. A complete restore of this size after the fix has NOT been run, so AC-01-16 and AC-01-18 stay open.
- P3-13: the dependency audit of 2026-12-24 reports GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940, moderate, published 2026-12-22) for Pillow 13.0.0, the latest release; no fixed version is listed. It needs an ImageMath division of a 32-bit picture, for example from a TIFF. DCMS does not use ImageMath and opens only JPEG, PNG and WebP. The audit step of the verification fails until there is a fixed release or Frank rules on it; AC-01-26 stays open.
- The one full verification of the final tree was stopped by the computer, which was short of memory, during the recovery drills. Up to there everything had passed: clean installation, lint and all 916 pytest cases. Run one by one afterwards: repository protection, secret scans, coverage thresholds, the audit, and the drills for a killed restore and for restore and switch (all but the audit passed). Not repeated after the review fixes: the drills for refused packages, for packages from before the covers and for a second database, and the checks of the containers; they passed earlier the same day. TEST_EVIDENCE.md is therefore not generated anew and still shows Batch 01.

| Codex finding (one read-only review and one re-review) | Class by Codex | Disposition |
|---|---|---|
| B02-01 Cleanup can delete a folder that the command did not create | A | FIXED; the implementer rates it C: it needs a collision of a 64-bit random name |
| B02-02 A failed cleanup can hide a finished backup or restore | A | FIXED |
| B02-03 WebP reserves memory before the pixel limit is checked | A | FIXED, with a test that the decoder never starts |
| B02-04 A folder that could not be removed can be forgotten | B | FIXED |
| B02-05 The space that the safety backup takes is not counted | B | PARTLY FIXED: checked again before the new volume is created, but after the application was stopped; OPEN on Linux when the output folder and the data of Docker share one disk. A restore that fails there opens the current data again |
| B02-06 Allocated but empty table space can cause a false refusal | B | OPEN, rated C: it needs more than 12 GiB allocated outside of the covers |
| B02-07 Two projects can overwrite each other's package | B | OPEN, rated C: it needs the same second and the same 24-bit random name in one folder |
| B02-08 A PNG cut off after its pixels is accepted | B | FIXED for files that were cut off; checksums of PNG chunks are not verified (OPEN, rated C: the pixels are encoded anew) |
| B02-09 The restore drill does not cover B03-R01 | B | FIXED: the drill asks the filter for every listed brand, before and after |
| B02-10 API_SPEC gives two states for AMD-09 | C | FIXED |
| B02-R01 An interruption can truncate the list of folders to remove (found by the re-review) | B | FIXED: replaced in one step |

The re-review closed 03, 09 and 10. The last fixes of 01, 02, 04 and R01 followed it and were tested by the implementer; Codex did not see them.

## Phase 3 — Batch 02 accepted, Batch 03 authorized (2026-12-24)

| ID | Item | Ruling |
|---|---|---|
| D32 | Engineering Batch 02 | Accepted: PASS WITH FINDINGS, for engineering development of this stage only |
| D33 | Security risk | The disclosed remaining risks of Pillow 13.0.0 (P3-13) and of the MySQL image 8.4.13.1 (P3-11) are accepted. The advisories and the open patches stay on record; the audit step keeps failing until there is a fixed release |
| D34 | Deferred checks | The complete restore above 2 GiB (P3-12), the rest of the full verification and the performance benchmark move to Batch 05 |
| D35 | Batch 02 closeout | Evidence closeout and one local commit |
| D36 | Engineering Batch 03 — Frontend Foundation | Authorized: React, TypeScript and Vite project, needed dependencies and test tools, Dockerfile and static files, synthetic data, real browser tests. Not authorized: staging or committing Batch 03, push, merge, rebase, changes of `main` or `origin/main`, real data or photos, a migration on a real database, changes of API, schema or product contracts, deleting volumes, backups or the design archive, the workspaces of Batch 04, release |

The acceptance authorizes neither real data nor release. AC-01-16, AC-01-18 and AC-01-26 stay open, and so do S3, the open findings of P3-11 and B03-R01.
Evidence: [TEST_EVIDENCE_P3_BATCH02.md](TEST_EVIDENCE_P3_BATCH02.md).

### P3-14 Batch 03 — implementer decisions (2026-12-24, D36; accepted with D37)

- **Runtime packages:** react and react-dom 19.3.1, react-router 8.5.5, all MIT. No state, query, i18n, component or icon library: small modules of its own for each. Why: fewer packages to patch, and no inline styles that the CSP would block.
- **Development packages** (not in the image): Vite 8.4.5, Vitest, jsdom, Testing Library, ESLint 10 with typescript-eslint and react-hooks, openapi-typescript (all MIT), TypeScript 5.9.3 and Playwright (Apache-2.0), @axe-core/playwright (MPL-2.0, used unchanged). TypeScript stays on 5.9 because openapi-typescript needs 5. Exact versions, one lock file with hashes. Playwright drives the Chrome and Edge of the computer; no browser is downloaded.
- **API types** are generated from `tests/backend/openapi.json`; `npm run api:check` fails when they differ.
- **Writes** are sent once. A network failure, a timeout, a 5xx without `outcome` or an unreadable answer counts as `unknown`. After `unknown` or a revision conflict the shared write state refuses to send until the current data has been read.
- **List state** (search, filters, sorting, page, view, preview) is in the address, so that reload, back and language change keep it. The browser stores only theme, density and language.
- **Development server:** `127.0.0.1:5173` with a proxy for `/api`. It replaces the Origin only when that is its own; a foreign or missing Origin still reaches the server and is refused. No setting of the server was changed.
- **Image:** a Node.js stage, fixed by digest, builds the page; the runtime image receives only the compiled files and has no Node.js.
- **Fonts and logos:** system fonts, no brand logos. `BrandMark` takes a local file later and shows letters until then (B01-F07, B01-F11 stay open for assets with a licence).
- **Differences from the prototype:** a long name on a card without a photo ends after two or three lines and stays clear of the stripe (it covered it in the prototype); the actions of Batch 04 are not shown instead of being shown without function. Pre-orders, Wishlist and Import / Export say that they are not available yet.
- **Removed:** `frontend/app.js` and `frontend/styles.css` of the old Smart Inventory page and the content of its `index.html`; they are in the Git history. `tests/frontend/`, which tested that old page, was removed with D40; its two lasting conditions (stored HTML is shown as text, a failure is not shown as zero) are tested in `frontend/src/app/app.test.tsx`.

| Codex finding (one read-only review and one re-review) | Severity by Codex | Disposition |
|---|---|---|
| B03-01 An unreadable refusal of a write counts as "nothing changed" | High | FIXED in two steps: only a refusal with a valid error code of the server does. The second step followed the re-review |
| B03-02 Closing and reopening a form forgets an unknown outcome | Medium | FIXED, CLOSED |
| B03-03 The answer of an earlier query can be taken for the current one; "empty" can show while the list loads | Medium | FIXED, CLOSED |
| B03-04 The router stores scroll positions in the session storage | Low | FIXED, CLOSED. Back and forward now rely on the browser; whether a long list returns to its position was not tested |
| B03-05 The development server prints the search text when the backend is down | Medium | FIXED, CLOSED |
| B03-06 Inline styles set by React | Low | FIXED after the re-review: none in the rendered page, checked by ESLint and in the browser. The CSP had not been violated |
| B03-07 The typed client accepts file routes and export pages | Medium | FIXED, CLOSED |
| B03-08 Brand IDs with ten digits are dropped from the address | Low | FIXED, CLOSED |
| B03-09 "Clear filters" keeps a search that was typed but not sent | Medium | FIXED, CLOSED |
| B03-10 The language cannot be changed while the preview is open | Medium | FIXED, CLOSED |
| B03-11 The bars show the ratio to the largest group, not the share of the total | Medium | FIXED, CLOSED. The prototype used the largest group; the Design Brief decides |
| B03-12 Buttons have 2 px corners instead of 4 px | Low | REJECTED, reason accepted: the prototype has 2 px (`.app .btn`) |
| B03-13 The clean-up of the browser tests looks for restore volumes by name | Medium | FIXED after the re-review: this runner no longer does |

## Phase 3 — Batch 03 accepted, Batch 04 authorized (2026-12-24)

| ID | Item | Ruling |
|---|---|---|
| D37 | Engineering Batch 03 | Accepted: PASS WITH FINDINGS. Codex's two verdicts stay on record as FAIL. Accepted because every reported defect was fixed or its rejection was agreed, the fixes passed the implementer's tests, and no page writes yet, so the open question of B03-01 cannot reach data before Batch 04 |
| D38 | Batch 03 closeout | Evidence closeout and one local commit |
| D39 | Fixes that Codex has not seen (B03-01 second step, B03-06, B03-13) | Verified and reviewed with Batch 04, B03-01 also against the real server |
| D40 | `tests/frontend/` of the old page | Removed; conditions that still apply are kept or carried over |
| D41 | Engineering Batch 04 — Frontend Workspaces | Authorized in full: all seven workspaces, cover images, shared write safety, needed tests and documents, synthetic data. Not authorized: staging or committing Batch 04, push, merge, rebase, changes of `main` or `origin/main`, real data or photos, a migration on a production database, deleting volumes or backups, changes of API, schema or product contracts, features that are not approved, the restore test of D34, Batch 05 acceptance, release |

The acceptance authorizes neither real data nor release. S3, the Pillow advisory, the restore above 2 GiB and the other open findings stay open.

## Phase 3 — Batch 04 accepted, Batch 05 authorized (2026-12-24)

| ID | Item | Ruling |
|---|---|---|
| D42 | Engineering Batch 04 and 04-C | Accepted: PASS WITH FINDINGS. All of Codex's verdicts stay on record as FAIL. The fixes of the five class A findings rest on the implementer's tests; the corrections after the cross-review of Batch 04-C were not reviewed again, and the remaining class C test gap (a row that was not selected) stays open. Passing tests are not a passed independent review |
| D43 | Batch 04 closeout | Evidence closeout and one local commit. No push |
| D44 | Engineering Batch 05 — Final Integration & Acceptance | Authorized: 05-A to 05-F within 120 minutes, 2 full verification starts, 1 independent cross-review, 1 joint diagnosis, 1 fix round, 1 targeted check. Synthetic data only. Not authorized: the final commit of Batch 05 (needs the owner's acceptance first), push, merge, tag, release, real data, photos or backups, unapproved work on existing Docker volumes, global prune, new product features |
| D45 | Engineering Batch 05-CLOSEOUT | Authorized on 2026-12-25: A1 stays class A; one more fix of A1, targeted regression tests, one write latency run, one large restore run, one targeted Codex review and one full verification within 60 minutes. The FAIL of Batch 05 stays on record. Not authorized: commit, push, merge, tag, release, real data, a change of API or schema |
| D46 | After the closeout report | On 2026-12-25: fix R1 and R2; the final full verification is put on hold; DCMS is a personal program on one computer and is not to be verified without end; problems found in use are fixed then. Every FAIL, open check and remaining risk stays on record. An interrupted Codex call is recorded as BLOCKED, neither a product defect nor a passed review. The owner starts the manual acceptance with synthetic data. Still not authorized: real data, commit, push, merge, tag, release |
| D47 | B1, B4, B5 of Batch 05; Git | Accepted on 2026-12-25 as known remaining risks: B1 catalog IDs of a package from another installation; B4 no live drill of customize after a restore; B5 frontend coverage not measured. One local commit of Batch 05 with its closeout, and its push, are authorized. This is not the final acceptance (FA-10), and not a merge, tag, release or use of real data |
| D48 | Owner acceptance; `main`; real installation | On 2026-12-25 the owner accepted DCMS after his own test (FA-10), knowing that the fixes of A1, R1 and R2 have no independent confirmation and that the final full verification was not run. Authorized: merge into `main` and an installation for the owner's own collection on his computer. The engineering verdicts FAIL of Batch 05 stay on record; the acceptance does not turn them into passed reviews. Not authorized: tag, release, access of the engineers to the real collection |
| D49 | V1.1 acceptance; vehicle years; commit and upgrade | On 2026-12-25 the owner accepted DCMS V1.1 after trying the candidate, authorized the commit and the update of the real installation, and no merge or push. Vehicle year is the production period ("1984-1989", still made "2025-"); release year is that of the diecast model and never taken from the real car; no trim data is collected; the market follows the brand's country unless chosen. Logos without a confirmed free licence stay empty until one is found | Owner message of 2026-12-25; [V1_1_REPORT.md](V1_1_REPORT.md) |

### P3-15 Batch 04 — implementer decisions (2026-12-24, D41; not accepted yet)

- **No new package,** no change of the API, the schema or the backend.
- **An answer is believed only when it fits the contract:** status, every field of the answer, and for a refusal a code that this route sends with this status (`frontend/src/api/answers.ts`, compared with the OpenAPI document by a test). Everything else is `unknown` for a write.
- **After every successful write** all data on the screen is read again; nothing is changed in the browser first.
- **After a conflict** the newer item is taken over and only what the user typed is kept. Sending again is a decision of the user.
- **A confirmation** of a merge or a customization belongs to one preview and is dropped after any refusal. A merge preview starts from a fresh proposal every time.
- **An import without an answer** blocks further imports until every row that it would have changed has been read and the user confirms the check. Kept in memory only.
- **Tuning brands:** a quick button chooses one; the panel of all brands, the address, the query and the export take several.
- **Collection** shows owned items first; "all records" is a choice in the filters.
- **Browser storage** holds theme, density, language, columns, pinned car brands and whether the quick filter is open. Pinned tuning brands last for the session (D20).

| Codex finding (one read-only review and one re-review) | Severity | Disposition |
|---|---|---|
| B04-01 (with B03-01) A malformed refusal or success of a write is believed | A | OPEN after the third review; **FIXED in Batch 04-C** (below) |
| B04-02 A correction after a conflict writes back the old untouched count | A | FIXED, CLOSED |
| B04-03 The approval of a similar item survives a new preview | A | FIXED, CLOSED |
| B04-04 A merge after a conflict sends old proposed values | A | FIXED, CLOSED |
| B04-05 After a lost import answer the file can be imported again | A | OPEN after the third review; **FIXED in Batch 04-C**, corrections after the cross-review not reviewed again |
| B04-06 Typing during the read after a conflict is lost | B | FIXED, CLOSED |
| B04-07 A refused confirmation can be sent again | B | FIXED, CLOSED |
| B04-08 A late answer moves the user away from another page | B | FIXED, CLOSED |
| B04-09 Tuning brands with rare characters are cut in the address | B | FIXED, CLOSED |
| B04-10 Two browser tests end too early | C | FIXED, CLOSED |
| B04-11 A database switch between the two requests of a merge preview can mix old and new values | A | FIXED after the re-review, CLOSED in the third review |
| B04-12 The warning before a reload exists only on the import page | B | FIXED after the re-review, CLOSED in the third review |
| B04-13 The check of an import without an answer reads the collection page by page; a deletion elsewhere during the read can hide a new item, which is then shown as "apparently not imported" | A | Found in the third review; **FIXED in Batch 04-C**, corrections after the cross-review not reviewed again |
| B03-06, B03-13 (D39) | Low, Medium | CLOSED in this review |

The owner approved a third read-only review of the four last fixes on 2026-12-24. Its verdict is FAIL as well: two closed, two open, one new.

#### Batch 04-C — joint repair of the two root causes (authorized by the owner, 2026-12-24)

Codex repaired the answer checks, Claude the check of an import; each reviewed the other's part once. This is joint work, not an independent review. All earlier verdicts stay on record.

- **Answers (B03-01, B04-01).** Cause: status and code were checked, the content only loosely. Now a time must have the exact UTC form and be a real date, numbers must keep the limits of the contract, and
  each refusal must carry the details that the server sends with it. Anything else of a write is `unknown`.
- **Import without an answer (B04-05, B04-13).** Cause: the result was concluded from a list read page by page and from model names. Now every row is read by its ID, or for a new item by its complete identity through
  `duplicate-check`. **Only one finding ends the check:** every row is there exactly as the import would have written it, the user confirms, and a last reading finds the same items unchanged. Everything else keeps importing blocked.
- **"Nothing seen" is no proof** that an import was not stored, so it does not lift the block. The price: after an import that really was not stored, only a reload (with its warning, B04-12) allows a new one.
- **Other tabs** of the same browser are blocked as well. They tell each other only that a question is open.

| Cross-review of Claude's part by Codex: **FAIL**, corrected afterwards | Severity | Correction |
|---|---|---|
| B04-05a An unsettled transaction passes both readings as "as before" | A | This finding no longer lifts the block |
| B04-05b A replaced item passes the last reading | A | All written values are compared, and the last reading must find the same item and revision |
| B04-05c A second tab gets around the block | A | Blocked through a `BroadcastChannel` |
| B04-13a Imported items that were deleted look "not imported" | A | As B04-05a |
| B04-13b A catalog name can mean another entry | A | Existing entries by ID; new ones only with the exact name and created since the import; otherwise unclear |
| B04-13c Gaps in the tests | C | Added: catalog IDs, replaced item, late commit, failing last reading. Not added: a row that was not selected |

Claude's review of Codex's part found nothing to correct.

### P3-16 Batch 05 — implementer decisions (2026-12-24, D44; not accepted yet)

- **Pages left open across a restore** (Phase 2 risk, Codex A1 of Batch 05): `restore` raises the revision of every item of
  the new volume by a random step. No change of API, schema or backend. It covers the items that the package holds, not an
  item ID or a catalog ID that is given out again. Proposed for the items, not implemented: move the item ID counter of the new
  volume forward by a random step as well. A revision near the column limit (only possible by altering data) makes the
  restore fail with the data unchanged (C).
- **Page of an item:** the detail-page layout that the owner chose for Batch 05 on 2026-12-24: the three figures first, empty
  fields behind a button, editing and buying first, the rest behind "more". The preview is unchanged; the collection page is unchanged.
- **Default JSON export names** are ignored by Git (`dcms-export-*.json`).

| Codex cross-review of Batch 05 (one, read-only): **FAIL** | Severity | Disposition |
|---|---|---|
| A1 A form left open across `switch` can overwrite or delete | A | **OPEN** after the targeted check: fixed for items that the package holds; an ID given out again for an item created after the backup is not covered. Not fixed further: the one fix round is used |
| A2 The two new browser tests open a route that does not exist | A | FIXED |
| A3 The evidence did not yet close the Batch 05 gates | A | Answered by TEST_EVIDENCE_P3_BATCH05.md, with what stays open |
| B1 Reused tag and catalog IDs can change what a stale selection means | B | OPEN, owner's ruling |
| B2 The default JSON export name is not ignored by Git | B | FIXED |
| B3 The "more" list can leave a narrow window | B | FIXED |
| B4 The Batch 02 supplement says "tested against real restores" also for customize; the live drill confirms merges only | B | Corrected here: customize after a restore is covered by integration tests with a simulated change, not by a live drill. OPEN |
| C1 A stored "—" counts as an empty field | C | FIXED |

### P3-17 Batch 05-CLOSEOUT — implementer decisions (2026-12-25, D45; not accepted yet)

- **Root cause of the A1 remainder:** each volume counted its IDs on its own. That concerned a restored volume and also the
  original one after switching back, so a change in `restore` alone, as proposed in P3-16, would not have been enough.
- **Fix:** `switch`, in both directions, carries the ID counters of the closed current volume over to the other one before the
  settings name it, so that an ID is given out once in an installation. No change of API, schema, package format or backend; no
  new stored state. The same step covers B1 for volumes of one installation (tag, brand and manufacturer IDs).
  Two gaps after an interruption, R1 and R2, were fixed afterwards (D46).
- **The number that MySQL shows is not always the next ID:** after a restart it is the last one, and `information_schema`
  can be a day old. The program asks for a fresh number and adds one. `AUTO_INCREMENT` can also be set lower; the
  program only raises it.
- **Cost:** a `switch` starts the other database once more (about ten seconds). A volume whose database does not start is
  refused before the settings change.
- **Limits:** [BATCH3_CONTRACT §5](contracts/BATCH3_CONTRACT.md#5-backup-and-restore). The random revision step of P3-16 is unchanged; with it,
  two restores give the same revisions with a probability of 1 in 2^31.

| Codex review of the closeout (2026-12-25, read-only): **FAIL, A1 OPEN** | Severity | Disposition |
|---|---|---|
| First call | - | **BLOCKED**, no verdict: stopped by a content filter of the provider. The owner authorized one more, short review and chose to stop after it |
| R1 A killed `switch` can leave a Docker command running; a retry to a **different** volume can then raise the counters of the wrong one, because the volume of the helper database is not checked | A | FIXED after the review (D46), not reviewed again: a helper project for each volume |
| R2 The settings file is replaced in one step but the replacement is not forced to the disk; after a power loss the old volume can be named again without the newer counters | A | FIXED after the review (D46), not reviewed again: the replacement is written through to the disk. A real power loss was not tested |
