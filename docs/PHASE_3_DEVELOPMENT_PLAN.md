# DCMS — Phase 3 Development Plan

日期：2026-12-23　授權：Engineering Batch 01（[DECISIONS.md](DECISIONS.md) P3-10，已驗收 D28）、Batch 02（D31，已驗收 D32）、Batch 03（D36，已驗收 D37，證據見 [TEST_EVIDENCE_P3_BATCH03.md](TEST_EVIDENCE_P3_BATCH03.md)）、Batch 04（D41，已驗收 D42，證據見 [TEST_EVIDENCE_P3_BATCH04.md](TEST_EVIDENCE_P3_BATCH04.md)）。本文件只排定順序、依賴與驗收點；需求與契約以 REQUIREMENTS、API_SPEC、DATA_MODEL、DESIGN_BRIEF 及 D1–D41 為準，現況見 [PROGRESS.md](PROGRESS.md)。每一批都需要各自的授權；排入計畫不等於已授權。

## 1. 批次

| 批次 | 範圍 | 依賴 | 主要驗收 |
|---|---|---|---|
| 01 Core Query | EXT-02（AMD-07）、EXT-03（AMD-08） | CA-01 | AC-02-*、AC-03-* 的後端與效能部分；既有回歸 |
| 02 Cover Image & Data Safety | EXT-01（AMD-09）、Migration 003、Pillow、dump 上限 12 GiB、磁碟檢查與清理；前置安全工作 S1、S2 | CA-02；可與 03 獨立 | AC-01-* 的後端、整合與效能部分；S1、S2 |
| 03 Frontend Foundation | React＋TypeScript＋Vite、離線建置、Design Tokens、兩主題、三語架構、路由、API Client、共用狀態元件、前端測試工具 | 01 的 OpenAPI | 建置與離線執行；共用狀態；鍵盤與焦點基礎；前端 lockfile 與依賴掃描 |
| 04 Workspaces | 七個工作區與完整流程，依序：Collection／詳情／表單 → Wishlist、Pre-orders → Overview、Catalog → Import / Export、Settings → 封面照片介面 | 03；封面介面依賴 02 | AC-UI-*、AC-01-17、AC-01-24、TC-UI、TC-L10N |
| 05 Integration & Acceptance | 端對端、回歸、效能、安全、無障礙、三語；前置安全工作 S3；自 Batch 02 移入（D34）：大於 2 GiB 完整還原（P3-12、AC-01-16、AC-01-18）、完整 L3 驗證與未重跑的演練、TC-PERF 基準測試；Pillow 與 MySQL image 的修補追蹤（D33、AC-01-26） | 01–04 | Visual 與 Frontend Gate、仍開放的 AC／TC、Owner Acceptance |

批次 04 分量最大，授權時可依上列順序再切分。

## 2. 真實資料使用前的必要工作（ACC-05）

| ID | 工作 | 批次 | 完成條件 |
|---|---|---|---|
| S1 | 後端拒絕還原前的舊 Merge Preview，包含 tag ID 被重用的情境（Codex A1） | 02 | 真實還原與 `switch` 後，舊預覽提交被拒且資料不變 |
| S2 | 修補 MySQL image 並重新掃描 | 02（因同批重跑備份還原） | 掃描結果沒有未處置的 Critical；備份還原與回歸通過 |
| S3 | 重做 Git 交付範圍外的真實資料排除檢查（ACC-01 B-2） | 05，真實資料匯入前 | 檢查紀錄 |

三項完成前只用合成資料。完成三項也不等於授權匯入真實資料或照片。還原或切換後重新載入所有頁面的要求持續有效，且不能取代 S1。對外發布前另需 ACC-01 B-3 其餘部分。

## 3. Findings 處理時點

| 批次 | Findings |
|---|---|
| 01 | B02-F01（後端）；B01-F12 的品項數（後端） |
| 02 | B01-F02、B01-F05（後端） |
| 03 | B01-F01、B02-F03（三語架構）；B01-F07、B01-F11（素材、字型與授權）；B02-F05（焦點管理） |
| 04 | B01-F02、F03、F04、F05、F06、F12；B02-F01、F02、F04、F08、F09、F10（介面）；B01-F01、B02-F03（翻譯內容） |
| 05 | B01-F08、F09；B02-F04、F05、F06（實際環境驗證）；TC-PERF-011、TC-PERF-012 |
| 不需工程處理 | B01-F10、B02-F07（原型證據問題，保留紀錄） |

Batch 03 處理結果：B01-F01、B02-F03 完成三語架構（翻譯內容在 04）；B02-F05 完成共用對話框與抽屜的焦點管理；B01-F07、B01-F11 只完成本機素材位置與系統字型，授權素材仍待提供。

Batch 04 處理結果：表列介面 Findings 與翻譯內容已隨七個工作區實作並測試，待 Owner 驗收後才結案；三語以真實頁面測試，視覺確認留待 Batch 05。

Finding 只在有實際測試或畫面證據後才可標為 FIXED 或 VERIFIED。

## 4. 共同規則

- 驗收依 [TEST_PLAN.md](TEST_PLAN.md)，結果記於 [TEST_EVIDENCE.md](TEST_EVIDENCE.md)；流程與預算依 [Workflow V3.0](AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md)。
- 既有效能門檻不得退化。`GET /tuners` 只量測，不設門檻（P3-07）。
- 前後端一起釋出（API_SPEC Amendments）。
- 不擴大產品範圍；公開契約、Schema 或架構方向需要改變時先提出。
