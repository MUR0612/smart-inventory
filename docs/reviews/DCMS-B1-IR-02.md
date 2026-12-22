# DCMS-B1-IR-02 獨立複審

**整體結論：BLOCKED。暫不建議 Frank 驗收 Batch 1 或授權本機 Commit。**

原審查的 Docker build 缺口與標籤刪除衝突回應已修正，並通過獨立驗證。完整回歸在隔離的 MySQL 8.4 環境通過 **575 項 pytest、15 項主機檢查**，正常 Compose build canary 與 Gitleaks 也通過。剩餘阻擋為正式驗收依據、關鍵分支覆蓋定義及 ADR 到案例的追溯。

## FIX-01 至 FIX-06

| 修正 | 判定 | 獨立核對 |
|---|---|---|
| **FIX-01 API 契約** | **PASS** | Frank 的原始修正授權指定方案 A。AMD-03、程式、OpenAPI、測試及設計文件一致。四個分類清單回傳完整的 `{items,total}`，`GET /models` 保持 `{items,pagination}`。國家 API 唯讀，設計文件也已移除國家編輯。 [原始授權](D:/smart-inventory/test-evidence/remediation-01/sources/S8-remediation-authorization.md) · [AMD-03](D:/smart-inventory/docs/API_SPEC.md:62) · [設計文件](D:/smart-inventory/docs/DESIGN_BRIEF.md:16) |
| **FIX-02 Docker 建置安全** | **PASS** | `.dockerignore` 逐一列出 `001_schema.sql`、`002_seed_countries.sql`。在獨立副本的實際 Compose 工作目錄放入五個合成 SQL canary 後，執行正常 `docker compose build app`。確認未核准 SQL 未進入 build context 或映像，兩個核准 migration 均存在且可載入。 [允許規則](D:/smart-inventory/.dockerignore:15) · [正常建置檢查](D:/smart-inventory/scripts/check-repo-protection.sh:91) |
| **FIX-03 衝突回應** | **PASS** | 標籤刪除回傳 `current_updated_at` 和 `current_model_count`。時間戳來自已鎖定的 tag row，數量來自同一個交易在鎖定相關模型後的第二次讀取。其他分類 stale 路徑回傳 `current_updated_at`，收藏項目維持 `current_revision`。 [服務](D:/smart-inventory/backend/app/services/catalog.py:95) · [CP-5](D:/smart-inventory/docs/contracts/BATCH1_CONTRACT.md:267) |
| **FIX-04 回歸與變異** | **PASS** | 中斷升級測試先證明完整安裝可就緒，再驗證第二條 DDL 失敗、第一條 DDL 仍保留、未完成標記阻止就緒與重跑。相似品項測試用事件控制先後順序，透過另一條 MySQL 連線觀察 maker 鎖；標籤測試讓另一個請求在第一次讀取後完成移除，再驗證第二次讀取。兩項均獨立重跑通過。三組 Golden Vectors 與封存基準逐位元組比對並重算通過。 [Migration 測試](D:/smart-inventory/tests/backend/integration/test_migrations.py:102) · [併發測試](D:/smart-inventory/tests/backend/integration/test_concurrency.py:80) |
| **FIX-05 證據完整性** | **部分通過** | 獨立重算 `verify-376b8cf1` 的 **212 檔**指紋，與 manifest 及前後指紋一致。另兩份生成報告已明列排除，本次仍將它們納入 214 檔逐檔比對。原始乾淨安裝紀錄顯示無快取安裝成功；23 個鎖定 Python 套件均有授權資料，與稽核清單逐一相符。OSV 陽性對照有結果，但本案引用的 PyMySQL 公告查詢回 404，不能當成無漏洞證明。本次也獨立確認掃描器故障回傳 `3`。`TC-SEC-005` 的 PASS 範圍仍過廣。 [原始 manifest](D:/smart-inventory/test-evidence/verify-376b8cf1/manifest.sha256) · [乾淨安裝](D:/smart-inventory/test-evidence/verify-376b8cf1/clean-install.txt) · [依賴稽核](D:/smart-inventory/test-evidence/verify-376b8cf1/dependencies.json) · [PyMySQL 套件發布資料](https://pypi.org/project/PyMySQL/1.2.4/) |
| **FIX-06 授權與追溯** | **BLOCKED** | 已將 S4 批次授權、S5a 契約送審、S5 Frank 核准及 S8 修正授權與專案原始會話逐一比對。已補做工程契約審查，但 G-1、G-3、G-4 仍缺正式依據，G-2 的歷史事前審查也無法證明。 [驗收來源對應表](D:/smart-inventory/docs/contracts/BATCH1_ACCEPTANCE_SOURCES.md:28) |

五項變異的原始 diff 與失敗紀錄均已審查，未另行重跑變異。M1 捕捉到相似品項雙寫及 maker 鎖未阻擋第二個請求；M2 捕捉到錯誤就緒；M3 捕捉到應有的 tag 衝突回應消失；M4 捕捉到缺少時間戳；M5 在正常 build 與映像檢查中找到合成 SQL。M3 先嘗試解析空回應，失敗呈現為 `JSONDecodeError`，但失敗源於變異後預期的 409 回應消失。 [五項變異原始證據](D:/smart-inventory/test-evidence/remediation-01/mutation)

## 原始 Findings 與 G-1 至 G-4

**IR-01、IR-02 已關閉。** IR-03 的工作樹指紋、原始測試及掃描證據缺口已補，仍需更正 RTM 的資料排除判定。IR-04 已找回原始授權與 CP 核准，正式來源缺口仍部分開放。Claude **F-1、F-2、F-4、F-6 已關閉**；**F-3** 依 S8 延至 migration 003 前處理；**F-5** 的 Python 依賴證據已補，容器映像與 OS 套件未納入稽核範圍。

| 缺口 | 判定與必要處理 |
|---|---|
| **G-1 驗收依據** | **BLOCKED。** 未找到 Phase 2 Development Plan 或 Frank 核准 G-1 的紀錄。請由 Frank 確認凍結規格、S4 批次授權及後續正式決策構成本批完整依據，或提供計畫。 |
| **G-2 契約審查** | **事後獨立補審完成。** 已比對 CP-1 至 CP-8 與凍結規格、實作及測試，涵蓋七張業務表的 DDL、migration 與權限、鎖序、重複判定、DTO 及 identity。S5 證明 Frank 核准；本次補審無法證明歷史上的架構師事前審查。若該時序是硬性關卡，仍需 Frank 記錄處置。 |
| **G-3 關鍵分支覆蓋** | **BLOCKED。** 獨立重算後端 **96.3%**、services **99.8%**、identity **100%**。已直接核對 migration 中斷、maker 鎖、tag 二次讀取及提交結果不確定等分支。仍缺正式審定的計量定義與完整關鍵分支清單，`TC-GATE-005` 應維持 PARTIAL。 |
| **G-4 ADR 追溯** | **BLOCKED。** 現有 `adr-rtm.json` 展開的是候選套件範圍。能核對 `ADR-117/129 → TC-ID-001/021`、`ADR-130 → TC-DB-004` 等代表性鏈結，仍欠本批各適用驗收條件到確切案例及證據的完整對應，`TC-GATE-004` 應維持 PARTIAL。 [凍結驗收義務](D:/smart-inventory/docs/TEST_PLAN.md:662) |

**新發現：P2，`TC-SEC-005` 證據範圍過廣。** 現列 PASS，但生成依據是 Git 交付集合的副檔名及路徑規則，加上實作者對部分 SQL 的檢視。該證據支持交付集合的篩檢，未涵蓋規劃案例所稱的整個 Repo／static 路徑。建議維持 PARTIAL，直到驗證範圍與案例一致或由 Frank 核准限縮。此項沒有發現真實資料外洩。 [判定來源](D:/smart-inventory/scripts/verify_batch.py:127) · [RTM 映射](D:/smart-inventory/scripts/make_evidence.py:20) · [正式案例](D:/smart-inventory/docs/TEST_PLAN.md:400)

## 獨立執行結果

| 指令 | Exit code | 結果 |
|---|---:|---|
| `python -B -X utf8 scripts/run_tests.py` | `0` | Run `19d7b5c3`。417 isolated、158 shared，零失敗、零錯誤、零跳過。15 個主機檢查通過，含真實 MySQL、關鍵併發及 Golden Vectors。 |
| `bash scripts/check-repo-protection.sh` | `0` | 80 個 Git ignore 正反案例通過。一般 build context、正常 Compose 建置及映像內 canary 檢查通過。 |
| `bash scripts/secret-scan.sh`、`bash scripts/secret-scan.sh --history` | `0`、`0` | 工作樹與可達歷史的 5 個 commit 均無發現，兩次陽性對照均回 `42`。 |
| `DOCKER_HOST=tcp://127.0.0.1:1 bash scripts/secret-scan.sh` | `3`（預期） | Docker 啟動失敗回 `125`，腳本正確將它判為掃描器故障。 |
| `python -B -X utf8 -`，從 stdin 執行唯讀核對 | `0` | 三組 Golden Vectors、212 檔指紋、七張表 DDL、原始與本次 JUnit／coverage 核對通過。 |

[獨立複審原始證據](C:/Users/user/.codex/visualizations/2026/12/22/01a29ccd-c65d-7d93-a8d9-bd3fb8309a53/DCMS-B1-IR-02) · [執行與資源摘要](C:/Users/user/.codex/visualizations/2026/12/22/01a29ccd-c65d-7d93-a8d9-bd3fb8309a53/DCMS-B1-IR-02/summary.json)

## Git、資源與驗收建議

分支仍為 `dcms/batch-1-core-foundation`，HEAD 仍為 `24f69cc46c2a648730666c76843f04233db4f2f3`。最終有 **12 個已追蹤修改、92 個未追蹤檔、0 個暫存變更**。原工作樹交付內容前後一致。Docker 前後均為 **0 個容器、3 個網路、36 個 volumes、31 個映像標籤**，比對集合無增減。本次隔離副本已清理，原始證據已保留。未使用真實收藏資料或私人備份，亦未執行 Git 寫入或開始 M2.05。

**建議 Frank 暫緩驗收和 Commit 授權。** 技術修正已通過獨立回歸。請先確認 G-1 與 G-2 的正式處置，補齊 G-3、G-4，並修正 `TC-SEC-005` 的狀態。複審到此停止，等待團隊驗收決定。
