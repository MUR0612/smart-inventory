# DCMS-B1-GOVERNANCE-CLOSEOUT-01 — Closeout Report

2026-12-22。實作者(Claude)撰寫;治理修訂與追溯對應未經獨立複審。不代表 Frank 已驗收。

## 結論

依新的三級制,**沒有發現 Class A(Hard Gate)項目,Batch 1 具備最終驗收條件**;前提是 Frank 核准下列 Class B 項目。

## 1. GOV-01 至 GOV-05

| 項目 | 狀態 |
|---|---|
| GOV-01 三級驗收 | 完成:[GOVERNANCE.md](../GOVERNANCE.md) §1、TEST_PLAN AMD-04 |
| GOV-02 授權與依賴安全 | 文件完成:GOVERNANCE §2,並修訂 ARCHITECTURE 兩句、REQUIREMENTS 一句。`verify_batch.py` 的依賴清單檢查尚未跟著改(B-6) |
| GOV-03 G-1 至 G-4 | 完成,見第 3 節 |
| GOV-04 RTM 更正 | 完成,見第 4 節 |
| GOV-05 最終核對 | 完成,見第 5 節 |

## 2. 修改文件與決策

| 檔案 | 內容 |
|---|---|
| `docs/GOVERNANCE.md`(新) | 三級制、依賴安全、關鍵分支、分層追溯 |
| `docs/TEST_PLAN.md` | 只在末尾新增 AMD-04;338 個案例、門檻、Golden Vectors 未改 |
| `docs/DECISIONS.md` | GOV-01 至 GOV-04 核准紀錄 |
| `docs/ARCHITECTURE.md`、`docs/REQUIREMENTS.md` | 移除逐項依賴核准要求;重大架構變更仍須核准 |
| `docs/contracts/BATCH1_ACCEPTANCE_SOURCES.md` | 加入 IR-02(S9)與本次授權(S10),記錄缺口處置 |
| `docs/contracts/BATCH1_TRACEABILITY.md`(新) | G-3 關鍵驗證範圍、G-4 的 143 條 ADR 分層 |
| `docs/PROGRESS.md` | 更新狀態 |
| `scripts/make_evidence.py` | 只改案例備註:TC-SEC-005 列 PARTIAL,GATE-004/005 說明更新,加一行更正註記。這是唯一改動的非文件檔 |
| `docs/TEST_EVIDENCE.md` | 用原本的 `verify-376b8cf1` 結果重新產生;舊版保留於 `test-evidence/closeout-01/TEST_EVIDENCE.before.md` |
| `docs/reviews/DCMS-B1-IR-02.md`(新) | Codex 報告原文,一字未改;原始證據複製到 `test-evidence/closeout-01/ir02-evidence/` |

IR-01、修正報告及其原始紀錄沒有改動。

## 3. G-1 至 G-4

| 缺口 | 處置 | 保留的事實 |
|---|---|---|
| G-1 | 關閉:凍結規格、Batch 1 授權、核准契約及後續修正構成完整依據 | 沒有找到 Phase 2 Development Plan |
| G-2 | 接受 IR-02 事後補審(Class B,已核准) | 沒有事前架構師審查紀錄 |
| G-3 | 改採風險導向驗證,八個範圍已列出 | TC-GATE-005 仍 PARTIAL,未驗證路徑見追溯文件 §1 |
| G-4 | 分層追溯:T1 46、T2 11(Codex 抽查 B7-01 後 ADR-130 由 T2 移至 T1)、T3 71(後續批次)、T4 15 | TC-GATE-004 仍 PARTIAL;部分 T1 連到 PARTIAL 案例 |

## 4. 結果分列

| 類別 | 內容 |
|---|---|
| 技術測試結果 | IR-02 獨立執行 `19d7b5c3`:417 + 158 pytest 全過、15 項主機檢查全過、repo protection 與 Gitleaks 通過 |
| RTM | **113 PASS、22 PARTIAL、203 NOT RUN**(共 338)。唯一狀態變動:TC-SEC-005 PASS → PARTIAL,案例範圍未縮減,沒有發現真實資料外洩 |
| 治理驗收 | G-1 關閉、G-2 接受、G-3/G-4 依 AMD-04 處理;最終驗收待 Frank |
| 尚未執行 | 203 個 NOT RUN 案例,主要屬後續批次(匯入匯出、備份、預購與合併、搜尋、前端、效能) |

## 5. 受測內容一致性

| 檢查 | 結果 |
|---|---|
| 與 IR-02 驗證的指紋比對(改動前) | 212/212 相同,`216c43e4f9f9602bfe48157e8f079a62472edb623d3789b623ed42b786f63425` |
| 改動後,程式、測試、migration、Docker 與設定檔 | 104/104 相同 |
| 改動後指紋 | `dca57568d7eca397809b21808c4b342b7a2062e802055af93132432f3784b3c0`(214 檔;差異只有 `docs/` 與證據產生器) |
| RTM 完整性 | 338 案例無重複;列出的 135 案例描述與 TEST_PLAN 一致;對照 IR-02 原始結果沒有失敗項 |
| 文件相對連結 | 無失效 |
| 改動腳本 | `ruff check`、`ruff format --check` 通過(隔離容器,已移除) |
| Secret scan | 無發現,陽性對照有偵測到 |
| Docker 資源 | 前後皆 36 volumes、31 images、0 containers |

未重跑 575 項 pytest:受測內容沒有變更。10 個以腳本步驟佐證的案例(SEC-001 至 005、ARC-006、ARC-015、GATE-003 至 005)
引用的是 `verify-376b8cf1`,其中 secret scan 與 repo protection IR-02 另行獨立執行過。

## 6. 剩餘項目

**Class A:無。** 核心功能測試全過;IR-01、IR-02 兩項阻擋 finding 已由獨立複審關閉。

**Class B:請 Frank 核准**

| # | 項目 | 風險 | 處理時點 |
|---|---|---|---|
| B-1 | 少數錯誤路徑無測試:刪除分類時的外鍵競態訊息、migration 期間連線失效、回應開始後的例外、非 4xx 框架錯誤 | 低至中。資料由資料庫約束保護,未驗證的是錯誤回報與收尾行為 | Batch 2 |
| B-2 | TC-SEC-005 只涵蓋 Git 交付的檔案 | 忽略檔與其他 static 路徑未掃描 | 真實資料匯入前 |
| B-3 | 容器映像與 OS 套件未做漏洞稽核;PyMySQL 引用的公告在 OSV 查不到 | 僅本機、localhost 使用,暴露面有限 | 對外發布前 |
| B-4 | F-3:migration 鎖等待 5 秒 | 升級可能失敗並需還原 | migration 003 前 |
| B-5 | `keep_wishlist` 預購端未寫入 API_SPEC | 規格不完整 | M2.05 |
| B-6 | `verify_batch.py` 仍以舊核准清單檢查直接依賴,與 GOV-02 不一致 | 下次新增依賴時會誤擋 | 下次新增依賴前 |
| B-7 | 本次治理修訂與追溯對應只有實作者撰寫 | ADR 對應可能有錯配 | 由 Frank 決定是否請 Codex 抽查 |

**Class C(Advisory):** README 仍保留標示為舊系統的段落;`__main__.py`、`healthcheck.py` 未計入覆蓋率;測試只在一台 Windows 機器上跑過。

## 7. Git 狀態

15 個已追蹤修改、96 個未追蹤檔、0 個暫存變更。 分支 `dcms/batch-1-core-foundation`,HEAD `24f69cc46c2a648730666c76843f04233db4f2f3`。
沒有 commit、push、merge、tag、stash 或 reset,沒有開始 M2.05。
